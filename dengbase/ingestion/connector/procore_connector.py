"""
This module implements the ProcoreConnector and its related logic
"""
import copy
import itertools
import os
import requests
import tempfile
from collections import defaultdict
from datetime import datetime
from requests import codes
from typing import Any, Dict, List, Optional

from dengbase.ingestion.connector.base_connector import BaseConnector, extract_data, read_saved_data
from dengbase.ingestion.format.web import WebApiConfig
from dengbase.util import Util


class ProcoreConnector(BaseConnector):
    """
    Connector class that extends the BaseConnector and provides ProCore specific connection logic
    and data retrieval logic.
    """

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
        self.headers: Dict[str, str] = {}

        super().__init__()

    def _get_token(self) -> None:

        """
        retrieve token from ProCore and initialize internal structure with the token
        :return: None
        """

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
        """
        Authenticate the token with ProCore
        :return: None
        """

        self._get_token()
        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Procore-Company-Id": f"{self.company_id}",
        }

    def retrieve_data(
        self,
        data_item_name: str,
        remote_uri: str,
        params: Dict[str, str],
        path_params: Dict[str, Any],
    ) -> Optional[str]:
        """
        This method retrieves data using the rest API from Procore and persist data locally.
        :param data_item_name: Name of the data item
        :param remote_uri: Fully resolved URL of remote end point
        :param params: Dict of parameters, if any, to pass to the remote host with the API
        :return:
        """
        response = self.get_response_from_remote_server(remote_uri, params, self.headers)

        if response is None:
            return None

        if "x-rate-limit-remaining" in response.headers:
            remaining_request_count = int(response.headers["x-rate-limit-remaining"])

            self.logger.info(
                f"Number of requests remaining in this window: {remaining_request_count}. "
                f"Saved {data_item_name} data to file"
            )

            if remaining_request_count < 0:
                raise ValueError("We have exhausted all the requests in the current window")

        temp_dir_for_data = os.path.join(self.temp_dir, data_item_name)
        os.makedirs(temp_dir_for_data, exist_ok=True)

        return self.write_data_to_file(
            data_item_name, response.json(), params, path_params, temp_dir_for_data
        )

    def _resolve_project(self, parent_data_files: List[str], field_name: str):

        """
        Generate a collection of project_id that can be used by the api(s) that depend on project
        id.

        For example, to get project details, the url requires project_id in the url path.
        Therefore, the project_detail url depends on project_list. To build the correct url for
        project details for each project, the WebapiEndPoint code would need data generated from
        this function.

        :param parent_data_file:path to the parent file. In the case for project_list, there is
        only one file that lists all the projects.
        :param field_name:the field name to extract from the data file. This typically is the id
        field, but is not limited to the id field
        :return: a Tuple where the first item is a list of dict containing resolved data, and the
        second item is a list of resolved keys
        """

        parent_data_list = [
            read_saved_data(parent_data_file) for parent_data_file in parent_data_files
        ]
        # self.logger.info(f"parent data list = {parent_data_list}")

        parent_data = list(itertools.chain(*parent_data_list))

        key = f"project_list_{field_name}"

        return (
            [
                {"field": {key: extract_data(each_project, field_name)}}
                for each_project in parent_data
            ],
            [key],
        )

    def _resolve_project_submittal(
        self,
        project_list_data: List[Dict[str, Any]],
        parent_data_file: List[str],
        parent_field_name: str,
        field_name: str,
    ):
        """
        Resolve project submittal dependent variables
        :param project_list_data: List of project id info
        :param parent_data_file: List of parent data files
        :param parent_field_name: parent field name
        :param field_name: current field name
        :return:
        """

        ret_data = []
        keys = [f"project_list_{parent_field_name}", f"project_submittal_list_{field_name}"]

        for project_id in project_list_data:

            submittal_list_of_list = [
                read_saved_data(f) for f in parent_data_file[project_id["field"][keys[0]]]
            ]

            submittal_list = list(itertools.chain(*submittal_list_of_list))

            self.logger.info(f"Found {len(submittal_list)} submittals for {project_id}")
            if submittal_list:
                for each_submittal in submittal_list:
                    project_field_map = copy.deepcopy(project_id)
                    project_field_map["field"].update(
                        {keys[1]: extract_data(each_submittal, field_name)}
                    )
                    ret_data.append(project_field_map)

        return ret_data, keys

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
        :param parent_data_cache: A dict of local file paths for the parent data item
        :param dependency: A dict containing information about the data field to extract from the
                            parent data
        :param current_node: Current node that depends on the data from the parent
        :return: a Tuple where the first item is a list of dict containing resolved data, and the
                    second item is a list of resolved keys
        """
        if not parent:
            return None, None

        if len(parent) == 1 and parent[0] == "project_list":

            # Project list is the root of everything, therefore we get the "root" value
            resolved_data, keys = self._resolve_project(
                parent_data_cache["project_list"]["root"], dependency["project_list"]
            )
            return resolved_data, keys
        elif len(parent) == 2:
            if "project_list" in parent:
                project_list_data, keys = self._resolve_project(
                    parent_data_cache["project_list"]["root"], dependency["project_list"]
                )
                if "project_submittal_list" in parent:
                    resolved_data, keys = self._resolve_project_submittal(
                        project_list_data,
                        parent_data_cache["project_submittal_list"],
                        dependency["project_list"],
                        dependency["project_submittal_list"],
                    )

                    return resolved_data, keys

        raise ValueError(f"Parent combination [{parent}] Not supported")
