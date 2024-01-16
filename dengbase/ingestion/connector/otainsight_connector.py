"""
This module implements the otainsight data connection and retrieval and its related logic
"""
import itertools
import os
import tempfile
from collections import defaultdict
from requests import Response
from typing import Any, Dict, List, Optional

from dengbase.ingestion.connector.base_connector import BaseConnector, extract_data, read_saved_data
from dengbase.ingestion.format.web import WebApiConfig
from dengbase.util import Util


class OtaInsightConnector(BaseConnector):
    """
    Connector class that extends the BaseConnector and provides OTAInsight specific connection
    logic and data retrieval logic. OTAInsight requires every REST api to contain a token sent as
    a param. We store the token in the secret 'prod/ally/env' in AWS secrets manager of prod data
    account. When this class is used Ally, the token is automatically extracted into an environment
    variable in the container. When using this class locally, please make sure the token is stored
    in the environment variable called OTAInsight_token
    """

    def __init__(self):
        self.token = os.environ["OTAINSIGHT_TOKEN"]
        self.temp_dir = tempfile.mkdtemp()
        self.headers = {"X-Oi-Authorization": self.token}

        super().__init__()
        self.logger = Util.get_logger("OTAInsightConnector")

    def retrieve_data(
        self,
        data_item_name: str,
        remote_uri: str,
        params: Dict[str, str],
        path_params: Dict[str, Any],
    ) -> Optional[str]:

        """
        Retrieve the data from remote server via REST api.

        :param data_item_name: name of the data item. This value is defined in the config file
        and usually not required in the REST api. It's used for book-keeping purposes.
        :param remote_uri: the remote uri used to retrieve data.
        :param params: parameters to send with the api
        :param path_params: parameters resolved in the uri path.
        :return:
        """

        response = self.get_response_from_remote_server(remote_uri, params, self.headers)
        if response is None:
            return None

        data_retrieved = response.json()

        if data_item_name == "hotels":
            total_page_num = data_retrieved["meta"]["total_pages"]
            data_retrieved = data_retrieved["hotels"]

            for iteration in range(total_page_num - 1):
                params["page"] = str(iteration + 1)
                response = self.get_response_from_remote_server(remote_uri, params, self.headers)
                if response is not None:
                    data_retrieved.extend(response.json()["hotels"])

        temp_dir_for_data = os.path.join(self.temp_dir, data_item_name)
        os.makedirs(temp_dir_for_data, exist_ok=True)

        return self.write_data_to_file(
            data_item_name, data_retrieved, params, path_params, temp_dir_for_data
        )

    def get_response_from_remote_server(
        self, remote_uri: str, params: Dict[str, str], headers: Dict[str, str]
    ) -> Optional[Response]:
        try:
            response = super().get_response_from_remote_server(remote_uri, params, headers)
        except Exception as e:
            self.logger.error(f"Remote server reported error: {str(e)}")
            response = None

        return response

    def _resolve_hotels(
        self,
        parent_data_files: List[str],
        field_name: str,
        current_node: str,
        node_config: WebApiConfig,
    ):

        """
        This function reads the "hotels" data file and extract the field name from the data file.

        For OTAInsight data, we may receive "pages" of hotel data files that are cached in the list
        of parent_data_files. This function extracts a field in the field_name from the list of
        files. For example, caller of the function may want to extract all the "subscription_id"
        field from the hotels file and later use that data to expand subsequent REST api urls.

        :param parent_data_file: path to the parent file. There can be more than 1 parent data files
        containing hotels info.
        :param field_name: the field name to extract from the data file. This field name is
        specified in the dependency section of the config file
        :return: a Tuple where the first item is a list of dict containing resolved data, and the
                    second item is a list of resolved keys
        """
        parent_data_list = [
            read_saved_data(parent_data_file) for parent_data_file in parent_data_files
        ]
        self.logger.info(f"parent data list = {parent_data_list}")

        parent_data = itertools.chain(*parent_data_list)

        key = f"hotels_{field_name}"

        # Whether the subscription_id field should be included based on the subscribed features
        resolved_data = []
        for each_hotel in parent_data:
            feature = node_config.url.rsplit("/")[-1]
            if feature in extract_data(each_hotel, "subscribed_features[*].id"):
                resolved_data.append({"field": {key: extract_data(each_hotel, field_name)}})
            else:
                self.logger.info(
                    f"For {current_node}, {feature} is not in the subscribed_features list for "
                    f"subscription id {extract_data(each_hotel, 'subscription_id')}"
                )

        return (resolved_data, [key])

    def resolve_dependent_data(
        self,
        parent: List[str],
        parent_data_cache: defaultdict,
        dependency: Dict[str, Any],
        current_node: str,
        node_config: WebApiConfig,
    ):
        """
        Given a list of parent and parent data file location, the function returns a dataset that's
        required to build api url that depends on the list of parents.

        :param parent: a list of parent data items (as defined in the yaml file)
        :param parent_data_cache: A dict of local file paths for the parent data itme
        :param dependency: A dict containing information about the data field to extract from the
                            parent data
        :return: a Tuple where the first item is a list of dict containing resolved data, and the
                    second item is a list of resolved keys
        """

        if not parent:
            return None, None

        if parent != ["hotels"]:
            raise ValueError(f"Parent combination {parent} not supported")

        self.logger.info(f"data cache = {parent_data_cache['hotels']}")

        # parent_data_cache is a defaultdict(dict). For "hotels" data
        # the key of the "dict" is "root" since it's at the root.
        resolved_data, keys = self._resolve_hotels(
            parent_data_cache["hotels"]["root"], dependency["hotels"], current_node, node_config
        )

        self.logger.info(f"{resolved_data}, {keys}")
        return resolved_data, keys
