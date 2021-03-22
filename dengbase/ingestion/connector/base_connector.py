import json
import requests
import tempfile
from requests import Response
from typing import IO, Any, Dict, List, Union

from dengbase.util import Util


class BaseConnector:

    RETRY_COUNT = 3

    def __init__(self):
        self.session = requests.Session()
        self.logger = Util.get_logger("BaseConnector")

    def get_respone_from_remote_server(
        self, remote_uri: str, params: Dict[str, str], headers: Dict[str, str]
    ) -> Response:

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

    def _get_temp_storage_file(self, mode="w+t", suffix=None, prefix=None, directory=None) -> IO:
        fd = tempfile.NamedTemporaryFile(
            mode=mode, suffix=suffix, prefix=prefix, dir=directory, delete=False
        )
        return fd

    def write_data_to_file(
        self,
        data_item_name: str,
        data: Union[List, Dict[str, Any]],
        params: Dict[str, str],
        temp_dir: str,
    ) -> str:

        for param_name, param_val in params.items():
            if isinstance(data, list):
                for each_item in data:
                    each_item[f"param_{param_name}"] = param_val
            else:
                data[f"param_{param_name}"] = param_val

        with self._get_temp_storage_file(
            suffix=".json", prefix=data_item_name, directory=temp_dir
        ) as fd:
            json.dump(data, fd)

        return fd.name

    def retrieve_data(self, data_item_name: str, remote_uri: str, params: Dict[str, str]) -> str:
        pass
