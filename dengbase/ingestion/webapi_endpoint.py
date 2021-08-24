import jmespath
import json
import os
from collections import defaultdict
from functools import lru_cache
from jinja2 import Template
from typing import Any, Dict, List, Union

from dengbase.ingestion.connector.procore_connector import ProcoreConnector
from dengbase.ingestion.connector.stella_connector import StellaConnector
from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.ingestion.format.web import WebApiConfig
from dengbase.util import Util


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

    def __init__(self, pipeline_config: Dict[str, Dict], pipeline_attr: PipelineExecutionAttribute):

        self.logger = Util.get_logger(self.ENDPOINT_NAME)
        self.config: Dict[str, WebApiConfig] = {}

        if pipeline_config["target"]["name"] == self.ENDPOINT_NAME:
            raise ValueError("WebApiEndpoint is not supported as target in data pipeline")

        # Key is the data_item_name. e.g. project_list in Procore. Each endpoint contains a list of
        # 1 or more config objects. For WebApi endpoint, it contains a list of WebApiConfig
        # objects which has the connection uri, parameters, etc. At the moment WebApi endpoint is
        # only used as a source endpoint.
        for key, each_config in pipeline_config["data_items"].items():
            self.config[key] = WebApiConfig(key, each_config, "source")

        if pipeline_config["source"]["connector"] == "procore":
            self.connector: Union[ProcoreConnector, StellaConnector] = ProcoreConnector()
        elif pipeline_config["source"]["connector"] == "stella":
            self.connector = StellaConnector()
        else:
            raise ValueError(f'{pipeline_config["data_items"]["connector"] } not supported yet')

        self.dependency = self._build_dependency()
        self.launch_time = pipeline_attr.utc_now
        self.logger.info(
            f"Created a WebApi end point with {self.connector.__class__.__name__} connector"
        )
        self.temp_saved_data: Dict[str, str] = {}

    @lru_cache()
    def prepare_connector(self):
        self.connector.authenticate()

    def set_up(self):
        self.prepare_connector()

    def _build_dependency(self) -> Dict[str, List[WebApiConfig]]:
        """
        Builds a dependency map. The key is parent data item name and the value is a list
        of data items. Currently multi dependency is not supported for this source. If a data_item
        has no dependents, the value is empty list
        :return: {parent_data_item: [dependent_item1, dependent_item2]}
        """
        ret_dict = defaultdict(list)

        for key, config in self.config.items():
            item_name = key

            if config.dependency:
                ret_dict[config.dependency].append(self.config[item_name])
            else:
                if item_name not in ret_dict:
                    ret_dict[item_name] = []

        return ret_dict

    def _extract_data(self, data: Dict[str, Any], field_name):
        return jmespath.search(field_name, data)

    def _populate_field_data(
        self,
        field_data: List[Dict[str, Union[str, int]]],
        field_name: str,
        extracted_data: List[Union[int, str]],
    ):

        for ind, each_data in enumerate(extracted_data):
            field_data[ind].update({field_name: each_data})

    def _build_dependent_api_endpoint(
        self, data: List[Dict[str, Any]], dependent_config: WebApiConfig
    ) -> list:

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

        field_names = [] if not dependent_config.field_name else dependent_config.field_name

        uri_template = Template(dependent_config.url)
        params = dependent_config.params
        params_template = Template(json.dumps(params))
        field_data: List[Dict[str, Union[str, int]]] = [{} for i in data]

        for field_name in field_names:
            # for each data item in data, extract the data according to the field_name
            extracted_parent_data = [
                self._extract_data(each_item, field_name) for each_item in data
            ]

            self._populate_field_data(field_data, field_name, extracted_parent_data)

        ret = [
            (
                uri_template.render(field_name=e),
                json.loads(params_template.render(field_name=e)),
            )
            for e in field_data
        ]
        return ret

    def _read_json(self, file_path) -> List[Dict[str, Any]]:

        with open(file_path, "r") as f:
            ret = json.load(f)

        if not isinstance(ret, list):
            ret = [ret]

        return ret

    def _read_saved_data(self, file_path: str) -> List[Dict[str, Any]]:
        if os.path.exists(file_path):
            if file_path.endswith(".json"):
                return self._read_json(file_path)
            else:
                raise ValueError("{file_path} has unsupported file type")

        raise ValueError(f"File does not exist {file_path}")

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        """
        Collect data from Procore webapi based on the configuration. Some API depends on the
        results from other API. For example, the project_dates api requires a project_id that's
        retrieved from a separate api call. The parent of the dependent API is called first to
        construct the dependent APIs.
        :param target: target end point implementation
        :return:
        """
        for parent_data_item_name, children in self.dependency.items():
            # loop through each key, val pair in the dependency list:
            uri, params = (
                self.config[parent_data_item_name].url,
                self.config[parent_data_item_name].params,
            )

            temp_file = self.connector.retrieve_data(parent_data_item_name, uri, params)
            target.dump_data(parent_data_item_name, temp_file)

            if children:
                parent_data = self._read_saved_data(temp_file)

            for child_config in children:

                item_name = child_config.name

                if child_config.dependency != parent_data_item_name:
                    raise ValueError(
                        f"Data item {item_name} does not depend on {parent_data_item_name}"
                    )

                if not child_config.field_name:
                    raise ValueError("Dependent child data must specify field name")

                api_endpoint = self._build_dependent_api_endpoint(parent_data, child_config)

                for each_api in api_endpoint:
                    temp_file_child = self.connector.retrieve_data(
                        item_name, each_api[0], each_api[1]
                    )
                    target.dump_data(item_name, temp_file_child)

    def dump_data(self, data_item_name, uri) -> None:
        raise ValueError("Function not applicable and not implemented")

    def tear_down(self) -> None:
        pass
