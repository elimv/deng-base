"""
This module implements Webapi endpoint.
"""
import json
import networkx as nx
import tenacity
from collections import defaultdict
from functools import lru_cache, partial
from itertools import product
from jinja2 import Template
from typing import Any, Dict, Generator, List

from dengbase.ingestion.connector.base_connector import BaseConnector, read_json
from dengbase.ingestion.connector.otainsight_connector import OtaInsightConnector
from dengbase.ingestion.connector.procore_connector import ProcoreConnector
from dengbase.ingestion.connector.stella_connector import StellaConnector
from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.ingestion.format.web import WebApiConfig
from dengbase.util import Util


def expand_params(raw_params) -> Generator:
    """
    Create an iterator of all combinations of list values in a map. For example, for a map of
    {"a": [1,2], "b": [3,4]}, caller of the function can expect to iterate {"a": 1, "b": 3},
    {"a": 1, "b": 4}, {"a": 2: "b": 3}, {"a": 2, "b": 4}
    :param raw_params: parameters specified as in maps config file.
    :return:
    """

    keys = raw_params.keys()
    for val in product(*raw_params.values()):
        yield dict(zip(keys, val))


connectors = {
    "procore": ProcoreConnector,
    "stella": StellaConnector,
    "otainsight": OtaInsightConnector,
}


class WebApiEndPoint(EndPoint):

    """
    Implementation of end point to make api calls to Procore. Only supports collectData.
    Procore requires a client id, client secret and company id to be assigned a secret token.
    The client_id, client_secret and company_id is stored
    in the AWS secret "prod/ally/procore" associated with the sonder-prod-data (078794231609)
    account.

    This class implements Procore specific webapi logic for authentication and data retrieval.
    API endpoints are specified in the config file. Refer to the documentation for config file
    format.
    """

    ENDPOINT_NAME = "WebApi"

    def __init__(
        self,
        pipeline_config: Dict[str, Dict],
        pipeline_attr: PipelineExecutionAttribute,
        endpoint_type: str,
    ):

        self.logger = Util.get_logger(self.ENDPOINT_NAME)
        self.config: Dict[str, WebApiConfig] = {}

        if pipeline_config["target"]["name"] == self.ENDPOINT_NAME:
            raise ValueError("WebApiEndpoint is not supported as target in data pipeline")

        # Key is the data_item_name. e.g. project_list in Procore. Each endpoint contains a list of
        # 1 or more config objects. For WebApi endpoint, it contains a list of WebApiConfig
        # objects which has the connection uri, parameters, etc. At the moment WebApi endpoint is
        # only used as a source endpoint.
        for key, each_config in pipeline_config["data_items"].items():
            self.config[key] = WebApiConfig(key, each_config, endpoint_type)

        try:
            connector_type = connectors[pipeline_config["source"]["connector"]]
            self.connector: BaseConnector = connector_type()
        except KeyError as k:
            raise ValueError(
                f'{pipeline_config["data_items"]["connector"]} not supported yet'
            ) from k

        self.dependency = self._build_dependency()
        self.launch_time = pipeline_attr.utc_now
        self.logger.info(
            f"Created a WebApi end point with {self.connector.__class__.__name__} connector"
        )
        self.temp_saved_data: Dict[str, str] = {}

        defaultlist = partial(defaultdict, list)
        self.data_cache: defaultdict = defaultdict(defaultlist)

    @lru_cache()
    def prepare_connector(self) -> None:
        """
        Authenticate with the remote host. Make sure we only need to authenticate once.
        :return: None
        """
        self.connector.authenticate()

    def set_up(self):
        """
        Perform set up work for this endpoint. For webapi, it calls the prepare_connector.
        """
        self.prepare_connector()

    def _build_dependency(self) -> nx.DiGraph:
        """
        Builds a dependency map. The key is parent data item name and the value is a list
        of data items. Currently multi dependency is not supported for this source. If a data_item
        has no dependents, the value is empty list
        :return: a DAG of data item dependencies
        """

        dg = nx.DiGraph()

        for key, config in self.config.items():
            item_name = key

            if config.dependency is None:
                dg.add_node(item_name)
                continue

            for parent in config.dependency:
                dg.add_edge(parent, item_name)

        return dg

    def _build_dependent_api_endpoint(
        self, field_data: List[Dict[str, Any]], dependent_config: WebApiConfig
    ) -> Generator:

        """
        This method builds dependent APIs based on the parent data. Assuming two APIs, a and b, if
        b's api url requires a parameter or contains data from the API a, then b is the dependent
        API and a is the parent API. Parent data is extracted from the "data" parameter, and for
        each dependent api, the data is inserted into the specified location in the api via jinja
        template.

        :param data:  The data that from parent API that's needed by the dependent
        :param dependent_config: Config dict of mapping of parent : [dependent children]
        :return: a list of dependent APIs
        """

        uri_template = Template(dependent_config.url)
        params = expand_params(dependent_config.params)
        params_templates = map(lambda x: Template(json.dumps(x)), params)

        for pt in params_templates:
            if field_data is None:
                yield ({"field": {}}, dependent_config.url, json.loads(pt.render({})))
            else:
                for e in field_data:
                    yield (e, uri_template.render(e), json.loads(pt.render(e)))

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:

        """
         Collect data from Procore webapi based on the configuration. Some API depends on the
        results from other API. For example, the project_dates api requires a project_id that's
        retrieved from a separate api call. The parent of the dependent API is called first to
        construct the dependent APIs.
        :param target: target end point implementation
        :return: None
        """

        for generation in nx.topological_generations(self.dependency):
            self.logger.info(f"Current generation in dag: {generation}")

            for node in generation:

                parents = self.dependency.predecessors(node)
                parent_list = list(parents)

                self.logger.info(
                    f"Parents of current node {node} is {parent_list}, data_cache "
                    f"= {self.data_cache}"
                )

                parent_data, parent_data_key = self.connector.resolve_dependent_data(
                    parent_list,
                    self.data_cache,
                    self.config[node].dependency,
                    node,
                    self.config[node],
                )

                self.logger.info(f"{parent_data}, {parent_data_key}")
                api_endpoint = self._build_dependent_api_endpoint(parent_data, self.config[node])
                self.logger.info(f"{api_endpoint}")

                for field_data, uri, each_param in api_endpoint:
                    self.logger.info(
                        f"Each api = {uri}, field_data = {field_data}, each_param = "
                        f"{each_param}"
                    )

                    try:
                        temp_file_child = self.connector.retrieve_data(
                            node, uri, each_param, field_data["field"]
                        )

                        data = read_json(temp_file_child)
                        if data:
                            target.dump_data(node, temp_file_child)
                        else:
                            self.logger.info(
                                f"File [{temp_file_child}] appears to have empty json. "
                                f"Skipping transfer to target. "
                            )

                        if field_data["field"]:
                            self.logger.info(
                                f"Caching file loc[{temp_file_child}] for {node} at "
                                f"{field_data['field'][parent_data_key[0]]}"
                            )

                            self.data_cache[node][field_data["field"][parent_data_key[0]]].append(
                                temp_file_child
                            )
                        else:
                            self.data_cache[node]["root"].append(temp_file_child)

                    except tenacity.RetryError as err:
                        self.logger.error(err)

    def dump_data(self, data_item_name, uri) -> None:
        raise ValueError("Function not applicable and not implemented")

    def clean_up(self) -> None:
        pass
