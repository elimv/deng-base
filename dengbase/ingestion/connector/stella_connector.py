import jwt
import os
import tempfile
import time
from collections import defaultdict
from snowflake.connector.errors import ProgrammingError
from typing import Any, Dict, List

from dengbase.ingestion.connector.base_connector import BaseConnector
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util


class StellaConnector(BaseConnector):
    def __init__(self):
        """
        initialize internal vars to use, as well as get the stella secret and api keys. Stella
        requires jwt encoded payload using stella secret to pass to the subsequent http requests
        to retrieve survey and qa data.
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
        self, parent: List[str], parent_data_file: defaultdict, dependency: Dict[str, Any]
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
        @return: None, None
        @rtype:
        """
        return None, None

    def retrieve_data(
        self,
        data_item_name: str,
        remote_uri: str,
        params: Dict[str, str],
        path_params: Dict[str, Any],
    ) -> str:

        response = self.get_response_from_remote_server(remote_uri, params, self.headers)

        data = response.json()

        for item in data:
            if "questions" in item:
                del item["questions"]

        return self.write_data_to_file(data_item_name, data, params, path_params, self.temp_dir)
