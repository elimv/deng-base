import jmespath
import json
import os
import requests
import tempfile
from collections import defaultdict
from itertools import chain
from requests import Response
from typing import IO, Any, Dict, List, Union

from dengbase.ingestion.format.web import WebApiConfig
from dengbase.util import Util


def read_json(file_path: str) -> List[Dict[str, Any]]:
    """
    Reads a json file from the given path, if the json itself is not an array, turn it into an array
    :param file_path: json absolute file path
    :return: an array of dict
    """
    with open(file_path, "r") as f:
        ret = json.load(f)

    if not isinstance(ret, list):
        ret = [ret]

    return ret


def read_saved_data(file_path: str) -> List[Dict[str, Any]]:
    """
    Read saved data. Currently only json files are supprted.
    :param file_path: abs file path of the json data
    :return:
    """
    if os.path.exists(file_path):
        if file_path.endswith(".json"):
            return read_json(file_path)
        else:
            raise ValueError("{file_path} has unsupported file type")

    raise ValueError(f"File does not exist {file_path}")


def extract_data(data: Dict[str, Any], field_name):
    """

    :param data:
    :param field_name:
    :return:
    """
    return jmespath.search(field_name, data)


def get_temp_storage_file(mode="w+t", suffix=None, prefix=None, directory=None) -> IO:
    """

    :param mode:
    :param suffix:
    :param prefix:
    :param directory:
    :return:
    """
    fd = tempfile.NamedTemporaryFile(
        mode=mode, suffix=suffix, prefix=prefix, dir=directory, delete=False
    )
    return fd


class BaseConnector:
    """
    Serves as a base class for external endpoint specific connectors, such as Procore and Stella
    """

    RETRY_COUNT = 3

    def __init__(self):
        self.session = requests.Session()
        self.logger = Util.get_logger("BaseConnector")

    def get_response_from_remote_server(
        self, remote_uri: str, params: Dict[str, str], headers: Dict[str, str]
    ) -> Response:
        """

        :param remote_uri:
        :param params:
        :param headers:
        :return:
        """
        retry_count = self.RETRY_COUNT
        response = None

        self.logger.info(f"Getting response from {remote_uri}")

        while retry_count:
            try:
                response = self.session.get(remote_uri, params=params, headers=headers)

                if response.status_code != requests.codes.ok:
                    raise requests.exceptions.HTTPError(
                        f"Received a status code of {response.status_code} while status "
                        f"code of 200 is expected."
                    )

                retry_count = 0

            except requests.exceptions.Timeout:
                retry_count -= 1
                self.logger.error(
                    f"Existing retrieve request timed out. {retry_count} left. \nRetrying ... "
                )
            except requests.exceptions.ConnectionError as e:
                raise SystemExit("Connection error: ") from e
            except requests.exceptions.HTTPError as e:
                retry_count -= 1
                self.logger.error(
                    f"Existing retrieve request had an HTTPError: {str(e)}. {retry_count} "
                    f"left. \nRetrying ... "
                )
            except requests.exceptions.RequestException as e:
                raise SystemExit("Error countered: ") from e

        if not response:
            raise ValueError(f"Unable to get response from {remote_uri}")

        return response

    def write_data_to_file(
        self,
        data_item_name: str,
        data: Union[List, Dict[str, Any]],
        params: Dict[str, str],
        path_params: Dict[str, Any],
        temp_dir: str,
    ) -> str:
        """

        :param data_item_name: name of the data item
        :param data: data to write
        :param params: parameter to send wth the api
        :param path_params: parameters in the path
        :param temp_dir: temp dir
        :return:
        """

        gen = chain(params.items(), path_params.items())
        for param_name, param_val in gen:
            if isinstance(data, list):
                for each_item in data:
                    each_item[f"param_{param_name}"] = param_val
            else:
                data[f"param_{param_name}"] = param_val

        with get_temp_storage_file(suffix=".json", prefix=data_item_name, directory=temp_dir) as fd:
            json.dump(data, fd)

        self.logger.info(f"Writing {data_item_name} to {fd.name}")

        return fd.name

    def retrieve_data(
        self,
        data_item_name: str,
        remote_uri: str,
        params: Dict[str, str],
        path_params: Dict[str, Any],
    ) -> str:
        """

        :param data_item_name: data item name
        :param remote_uri: the remote uri used to retrieve data
        :param params: parameters to send with the api
        :param path_params: parameters resolved in the uri path.
        """
        pass

    def resolve_dependent_data(
        self,
        parent: List[str],
        parent_data_file: defaultdict,
        dependency: Dict[str, Any],
        current_node: str,
        node_config: WebApiConfig,
    ):
        """

        :param parent: A list of parent data items, as defined in the yaml configuration file
        :param parent_data_file: A list of local file paths for the parent data item
        :param dependency: A dict containing information about the data field to extract from the
                            parent data
        :param current_node: The current node in the dependency dag. Supplying this information
                            can be helpful if additional connector specific filtering is required
                            based on the current api
        :return: a Tuple where the first item is a list of dict containing resolved data, and the
                    second item is a list of resolved keys
        """
        pass

    def authenticate(self) -> None:
        """
        Subclass should implement any logic to authentic with the remote host
        :return: None
        """
        pass
