import os
import requests
import tempfile
from datetime import datetime
from requests import codes
from typing import Dict

from dengbase.ingestion.connector.base_connector import BaseConnector
from dengbase.util import Util


class ProcoreConnector(BaseConnector):
    def __init__(self):

        self.temp_dir = tempfile.mkdtemp()
        self.client_id = os.environ["PROCORE_CLIENT_ID"]
        self.client_secret = os.environ["PROCORE_CLIENT_SECRET"]
        self.company_id = os.environ["COMPANY_ID"]

        self.token_id = None
        self.token_expiration = 0
        self.token_acquisition_time = None
        self.grant_type = "client_credentials"
        self.token_type = None
        self.access_token = None

        self.logger = Util.get_logger("ProcoreConnector")

        super().__init__()

    def _get_token(self) -> None:

        post_data = {
            "grant_type": self.grant_type,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }

        post_request = requests.post("https://login.procore.com/oauth/token", post_data)

        if post_request.status_code != codes.ok:
            raise ValueError(
                f"Unable to get token: response status code = {post_request.status_code}"
            )

        response = post_request.json()
        self.token_acquisition_time = response["created_at"]
        self.token_expiration = self.token_acquisition_time + response["expires_in"]
        self.token_type = response["token_type"]
        self.access_token = response["access_token"]
        self.logger.info(
            f"Token will expire on "
            f"{datetime.fromtimestamp(self.token_expiration).strftime('%Y-%m-%d %H:%M:%S')}"
        )

    def authenticate(self) -> None:

        self._get_token()
        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Procore-Company-Id": f"{self.company_id}",
        }

    def retrieve_data(self, data_item_name: str, remote_uri: str, params: Dict[str, str]) -> str:

        response = self.get_respone_from_remote_server(remote_uri, params, self.headers)

        if "x-rate-limit-remaining" in response.headers:
            remaining_request_count = int(response.headers["x-rate-limit-remaining"])

            self.logger.info(
                f"Number of requests remaining in this window: {remaining_request_count}. "
                f"Saved {data_item_name} data to file"
            )

            if remaining_request_count < 0:
                raise ValueError("We have exhausted all the requests in the current window")

        return self.write_data_to_file(data_item_name, response.json(), params, self.temp_dir)
