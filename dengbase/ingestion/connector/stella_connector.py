import jwt
import os
import tempfile
import time
from collections import defaultdict
from requests import Response
from snowflake.connector.errors import ProgrammingError
from typing import Any, Dict, List, Optional

from dengbase.ingestion.connector.base_connector import BaseConnector
from dengbase.ingestion.format.web import WebApiConfig
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util


def convert_map_to_array(field_name: str, data_item: Dict[str, Any]) -> None:
    """
    helper function to convert the values of a map to a list and store in the passed data
    item. If the map doesn't exist, just store an empty array

    @param field_name: name of the field
    @type field_name: str
    @param data_item: the data item to modify
    @type data_item: Dict[str, Any]
    @return: None
    @rtype:
    """

    if field_name not in data_item:
        data_item[field_name] = {}

    if "selected_options" in data_item[field_name]:
        data_item[field_name]["dif_selected_options_list"] = list(
            data_item[field_name]["selected_options"].values()
        )
    else:
        data_item[field_name]["dif_selected_options_list"] = []


def fix_qa_data(data_item: Dict[str, Any]) -> None:
    """
    "Fix" the qa data to turn values of a map into an array, since the key of the map appears to
    be arbitrary and not useful to the user. An array is much easier to flatten, especially when
    the key of the map can change between records. The key of the map is preserved with the
    value in the array

    @param data_item: the data item to change
    @type data_item: Dict[str, Any]
    @return: None
    @rtype:
    """

    if "questions" not in data_item:
        return

    for _, each_question in data_item["questions"].items():
        selected_option = each_question["selected_options"]

        # Stella uses a unique key per json record for selected options, which makes
        # it impossible for users to query. Here we manually change the key to
        # "option_detail_#", where # is 1, 2, 3 etc.
        for key, value in selected_option.items():
            value["selected_option_key"] = key

        each_question["dif_selected_options_list"] = list(selected_option.values())

    data_item["dif_questions_list"] = list(data_item["questions"].values())


class StellaConnector(BaseConnector):
    """
    Connector class for stella API. Contains custom logic to convert some of the returned data
    from map to list for predictable transformation into tables.
    """

    def __init__(self):
        """
        initialize internal vars to use, as well as get the stella secret and api keys. Stella
        requires jwt encoded payload using stella secret to pass to the subsequent http requests
        to retrieve survey and qa data.

        @return: None
        @rtype:
        """

        self.temp_dir = tempfile.mkdtemp()
        self.stella_api_key = os.environ["STELLA_API_KEY"]
        self.stella_secret = os.environ["STELLA_SECRET"]

        self.jwt_encoded = jwt.encode(
            {"iat": int(time.time())}, self.stella_secret, algorithm="HS256"
        )
        self.logger = Util.get_logger("StellaConnector")

        self.decoded = jwt.decode(self.jwt_encoded, self.stella_secret, algorithms=["HS256"])
        self.logger.info(f"Encoded the following timestamp: {self.decoded}")

        super().__init__()

    def authenticate(self):
        """
        Create auth headers to use for subsequent http requests.

        @return: None
        @rtype:
        """
        self.headers = {
            # "Authorization": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpYXQ
            # iOjE2MTI4MTI2NTl9.GnrMwhLzcFmEyVJjNXUGEiUA6Tny97MMxHOMUZzk07k",
            "Authorization": self.jwt_encoded,
            "x-api-key": self.stella_api_key,
        }

    def resolve_dependent_data(
        self,
        parent: List[str],
        parent_data_file: defaultdict,
        dependency: Dict[str, Any],
        current_node: str,
        node_config: WebApiConfig,
    ):
        """
        Given a list of parent and parent data file location, the function returns a dataset that's
        required to build api url that depends on the list of parents. This function is called
        by WebApiEndPoint object. For Stella connector, at the moment there is no dependencies.
        Therefore the function returns None, None

        @param parent: a list of parent data items (as defined in the yaml file)
        @type parent: List[str]
        @param parent_data_file: A dict of local file paths for the parent data item
        @type parent_data_file: defaultdict
        @param dependency: A dict containing information about the data field to extract from the
        parent data
        @type dependency: Dict[str, Any]
        @param current_node: Current api that depends on the data from parent
        @type current_node: str
        @return: None, None
        @rtype:
        """
        return None, None

    def get_response_from_remote_server(
        self, remote_uri: str, params: Dict[str, str], headers: Dict[str, str]
    ) -> Optional[Response]:
        try:
            response = super().get_response_from_remote_server(remote_uri, params, headers)
        except Exception as e:
            self.logger.error(f"Remote server reported error: {str(e)}")
            response = None

        return response

    def retrieve_data(
        self,
        data_item_name: str,
        remote_uri: str,
        params: Dict[str, str],
        path_params: Dict[str, Any],
    ) -> Optional[str]:

        """
        Retrieve data from the remote_uri, using parameters in the params and path_params, if any.
        For StellaConnect data, an optional "after" parameter can be specified in the config
        file. That parameter is used as an (in) filter for the data with sequence id
        greater than the specified parameter. If "after" is not specified in the configuration file,
        it's retrieved from the database tables. Having the "after" specified in the
        configuration file helps with testing + debugging. For more info, refer to
        https://apidocs.stellaconnect.net/#68885dd2-0a6b-45aa-b1e3-a90eef8c7b1c


        @param data_item_name: name of the data item
        @type data_item_name: string
        @param remote_uri: Remote api endpoint to retrieve data from. For StellaConnect data,
        it's https://api.stellaconnect.net/v2/qa or https://api.stellaconnect.net/v2/response
        @type remote_uri: string
        @param params: Any parameters to pass to the remote api in the http request.
        @type params:  Dict[str, Any]
        @param path_params: Any parameters used to construct the remote api.
        @type path_params: Dict[str, Any]
        @return:local file name containing the retrieved data
        @rtype: string
        """

        all_data = []

        # If "after" is not configured, we get the max_sequence_id from dwh.stella.response or
        # dwh.stella.qa tables sequence_id column. If "after" is configured, we use the configured
        # value. We keep the option of configuring "after" in the config file for debug purpose
        if "after" not in params:
            max_sequence_id = self._get_max_sequence_id(data_item_name)
            self.logger.info(
                f"parameter <after> not configured, using the max_sequence_id from "
                f"{data_item_name} table: {max_sequence_id}"
            )
            params["after"] = str(max_sequence_id)
        else:
            self.logger.info(f"Using configured <after> param: {params['after']}")
            max_sequence_id = int(params["after"])

        response = self.get_response_from_remote_server(remote_uri, params, self.headers)

        if response is None:
            return None

        data = response.json()
        self.logger.info(f"Number of records retrieved: {len(data)}")

        while len(data) > 0:
            for item in data:

                if data_item_name == "qa":
                    fix_qa_data(item)

                if data_item_name == "response":
                    if "answers" not in item or item["answers"] is None:
                        item["answers"] = {}
                    convert_map_to_array("agent_star_rating", item["answers"])
                    convert_map_to_array("scalar", item["answers"])

                sequence_id = item["sequence_id"]
                max_sequence_id = max(max_sequence_id, sequence_id)
                all_data.append(item)

            params["after"] = str(max_sequence_id)
            self.logger.info(f"Using max sequence id = {max_sequence_id} for next retrieval ... ")

            response = self.get_response_from_remote_server(remote_uri, params, self.headers)
            if response is None:
                break
            data = response.json()
            self.logger.info(f"Number of records retrieved: {len(data)}")

        return self.write_data_to_file(data_item_name, all_data, params, {}, self.temp_dir)

    def _get_max_sequence_id(self, table_name: str) -> int:
        """
        @param table_name: Name of the table to get the max sequence id from. Typically should be
        the same name as the data item name
        @type table_name: str
        @return: max sequence id. If the table doesn't exist or no data exists, it returns 0
        @rtype: int
        """

        max_sequence_id = 0

        sf_connector = SonderSnowflake(
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            account="yq44389.us-east-1",
            warehouse="DATA",
            role="DATA",
            database=os.environ["DESTINATION_DATABASE"],
        )

        try:
            r = sf_connector.ret_query(
                f"select max (sequence_id) as max_sequence_id from stella.{table_name}"
            )

            max_sequence_id = r[0]["MAX_SEQUENCE_ID"]
            self.logger.info(f"max_sequence_id of latest ingestion = {max_sequence_id}")
        except ProgrammingError as e:
            self.logger.warn(f"SQL Error: {e.msg}")
        except Exception as e:
            self.logger.warn(e)

        return max_sequence_id
