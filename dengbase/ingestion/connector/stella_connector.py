import jwt
import os
import tempfile
import time
from typing import Any, Dict

from dengbase.ingestion.connector.base_connector import BaseConnector
from dengbase.util import Util


class StellaConnector(BaseConnector):
    def __init__(self):

        self.temp_dir = tempfile.mkdtemp()
        self.stella_api_key = os.environ["STELLA_API_KEY"]
        self.stella_secret = os.environ["STELLA_SECRET"]

        self.jwt_encoded = jwt.encode(
            {"iat": int(time.time())}, self.stella_secret, algorithm="HS256"
        )
        self.logger = Util.get_logger("StellaConnector")

        self.decoded = jwt.decode(self.jwt_encoded, self.stella_secret, algorithms=["HS256"])
        self.logger.info(f"Encoded the following: {self.decoded}")

        super().__init__()

    def authenticate(self):
        self.headers = {
            # "Authorization": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpYXQ
            # iOjE2MTI4MTI2NTl9.GnrMwhLzcFmEyVJjNXUGEiUA6Tny97MMxHOMUZzk07k",
            "Authorization": self.jwt_encoded,
            "x-api-key": self.stella_api_key,
        }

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
