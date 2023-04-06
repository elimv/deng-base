import base64
import json
import os
import pprint
import requests
from requests import exceptions as requests_exceptions
from requests.auth import AuthBase
from time import sleep
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

from dengbase.base import BaseHook

RESTART_CLUSTER_ENDPOINT = ("POST", "api/2.0/clusters/restart")
START_CLUSTER_ENDPOINT = ("POST", "api/2.0/clusters/start")
TERMINATE_CLUSTER_ENDPOINT = ("POST", "api/2.0/clusters/delete")

RUN_NOW_ENDPOINT = ("POST", "api/2.0/jobs/run-now")
SUBMIT_RUN_ENDPOINT = ("POST", "api/2.0/jobs/runs/submit")
GET_RUN_ENDPOINT = ("GET", "api/2.0/jobs/runs/get")
CANCEL_RUN_ENDPOINT = ("POST", "api/2.0/jobs/runs/cancel")
CREATE_FILE_STREAM = ("POST", "api/2.0/dbfs/create")
ADD_DATA_BLOCK = ("POST", "api/2.0/dbfs/add-block")
CLOSE_FILE_STREAM = ("POST", "api/2.0/dbfs/close")
READ_FILE_CONTENTS = ("GET", "api/2.0/dbfs/read")
NOTEBOOK_IMPORT = ("POST", "api/2.0/workspace/import")
NOTEBOOK_EXPORT = ("GET", "api/2.0/workspace/export")
CLUSTER_LIST = ("GET", "api/2.0/clusters/list")
GET_CLUSTER = ("GET", "api/2.0/clusters/get")

request_func_map: Dict[str, Callable[..., requests.Response]] = {
    "POST": requests.post,
    "GET": requests.get,
}


class RunState:
    """
    Utility class for the run state concept of Databricks runs.
    """

    def __init__(self, life_cycle_state, result_state, state_message):
        self.life_cycle_state = life_cycle_state
        self.result_state = result_state
        self.state_message = state_message

    @property
    def is_terminal(self) -> bool:
        """True if the current state is a terminal state."""
        if self.life_cycle_state not in RUN_LIFE_CYCLE_STATES:
            raise Exception(
                (
                    "Unexpected life cycle state: {}: If the state has "
                    "been introduced recently, please check the Databricks user "
                    "guide for troubleshooting information"
                ).format(self.life_cycle_state)
            )
        return self.life_cycle_state in ("TERMINATED", "SKIPPED", "INTERNAL_ERROR")

    @property
    def is_successful(self) -> bool:
        """True if the result state is SUCCESS"""
        return self.result_state == "SUCCESS"

    def __eq__(self, other):
        return (
            self.life_cycle_state == other.life_cycle_state
            and self.result_state == other.result_state
            and self.state_message == other.state_message
        )

    def __repr__(self):
        return str(self.__dict__)


class DatabricksHook(BaseHook):
    """
    Interact with Databricks.
    :param timeout_seconds: The amount of time in seconds the requests library
        will wait before timing-out.
    :type timeout_seconds: int
    :param retry_limit: The number of times to retry the connection in case of
        service outages.
    :type retry_limit: int
    :param retry_delay: The number of seconds to wait between retries (it
        might be a floating point number).
    :type retry_delay: float
    """

    def __init__(
        self,
        databricks_login=None,
        databricks_password=None,
        databricks_token=None,
        databricks_host=None,
        timeout_seconds=180,
        retry_limit=3,
        retry_delay=1.0,
        context=None,
    ):
        super().__init__(context=None)

        self.timeout_seconds = timeout_seconds
        if retry_limit < 1:
            raise ValueError("Retry limit must be greater than equal to 1")
        self.retry_limit = retry_limit
        self.retry_delay = retry_delay

        if databricks_token:
            self.log.info("Using token auth.")
            self.auth = _TokenAuth(databricks_token)
            self.host = self._parse_host(databricks_host)
        else:
            self.log.info("Using basic auth.")
            self.auth = (databricks_login, databricks_password)
            self.host = databricks_host

        self.current_file_dir = os.path.join(os.path.dirname(__file__))

    @staticmethod
    def _parse_host(host):
        """
        The purpose of this function is to be robust to improper connections
        settings provided by users, specifically in the host field.
        For example -- when users supply ``https://xx.cloud.databricks.com`` as the
        host, we must strip out the protocol to get the host.::
            h = DatabricksHook()
            assert h._parse_host('https://xx.cloud.databricks.com') == \
                'xx.cloud.databricks.com'
        In the case where users supply the correct ``xx.cloud.databricks.com`` as the
        host, this function is a no-op.::
            assert h._parse_host('xx.cloud.databricks.com') == 'xx.cloud.databricks.com'
        """
        urlparse_host = urlparse(host).hostname
        if urlparse_host:
            # In this case, host = https://xx.cloud.databricks.com
            return urlparse_host
        else:
            # In this case, host = xx.cloud.databricks.com
            return host

    def _handle_databricks_operator_execution(self, run_id):
        """
        Handles the Airflow + Databricks lifecycle logic for a Databricks operator
        """
        run_page_url = self.get_run_page_url(run_id)
        self.log.info("View run status, Spark UI, and self.logs at %s", run_page_url)
        while True:
            run_state = self.get_run_state(run_id)
            if run_state.is_terminal:
                if run_state.is_successful:
                    self.log.info("Job is completed successfully.")
                    self.log.info("View run status, Spark UI, and self.logs at %s", run_page_url)
                    return
                else:
                    error_message = "Job failed with terminal state: {s}".format(s=run_state)
                    raise Exception(error_message)
            else:
                self.log.info("in run state: %s", run_state)
                self.log.info("View run status, Spark UI, and self.logs at %s", run_page_url)
                self.log.info("Sleeping for 60 seconds.")
                sleep(60)

    def _do_api_call(self, endpoint_info, json_data: Dict[str, Any]):
        """
        Helper function to perform API call with retries
        :param endpoint_info: Tuple of method and endpoint
        :param json_data: tuple[string, string]
        :return: If the api call returns a OK status code,
            this function returns the response as a dict. Otherwise,
            we throw an Exception.
        """

        method, endpoint = endpoint_info

        url = "https://{host}/{endpoint}".format(
            host=self._parse_host(self.host), endpoint=endpoint
        )

        request_func = request_func_map[method]

        attempt_num = 1
        while True:
            try:
                response = request_func(
                    url, json=json_data, auth=self.auth, timeout=self.timeout_seconds
                )
                response.raise_for_status()
                return response.json()
            except requests_exceptions.RequestException as e:
                if not _retryable_error(e):
                    # In this case, the user probably made a mistake.
                    # Don't retry.
                    raise Exception(
                        "Response: {0}, Status Code: {1}".format(
                            e.response.content, e.response.status_code
                        )
                    ) from e

                self._log_request_error(attempt_num, e)

            if attempt_num == self.retry_limit:
                raise Exception(
                    ("API requests to Databricks failed {} times. " + "Giving up.").format(
                        self.retry_limit
                    )
                )

            attempt_num += 1
            sleep(self.retry_delay)

    def _log_request_error(self, attempt_num, error):
        self.log.error(
            "Attempt %s API Request to Databricks failed with reason: %s",
            attempt_num,
            error,
        )

    def run_now(self, json_data) -> int:
        """
        Utility function to call the "api/2.0/jobs/run-now" endpoint. This call blocks until the
        job is finished

        :param json_data: The data used in the body of the request to the "run-now" endpoint.

        :return: the run_id as a string
        """
        response = self._do_api_call(RUN_NOW_ENDPOINT, json_data)
        run_id = response["run_id"]
        self._handle_databricks_operator_execution(run_id)
        return run_id

    def _submit_run(self, json_data: Dict[str, Any], asynchronous=False) -> int:

        response = self._do_api_call(SUBMIT_RUN_ENDPOINT, json_data)
        run_id = response["run_id"]

        if not asynchronous:
            self._handle_databricks_operator_execution(run_id)

        return run_id

    def import_notebook(
        self, local_notebook_path: str, databricks_path: str, overwrite=False
    ) -> str:
        """
        Imports a local notebook to specified location on Databricks.

        :param local_notebook_path: absolute path of the local notebook
        :param databricks_path: the path on Databricks for the notebook
        :param overwrite: True if overwrite the existing one, False otherwise
        :return: the path of the notebook on databricks
        """

        json_data: Dict[str, Any] = {
            "path": databricks_path,
            "format": "JUPYTER",
            "overwrite": overwrite,
        }

        # open local notebook file and upload
        with open(local_notebook_path, "rb") as f:
            contents = f.read()

        data = base64.standard_b64encode(contents)
        json_data["content"] = data
        self._do_api_call(NOTEBOOK_IMPORT, json_data)

        return databricks_path

    def export_notebook(self, databricks_path: str) -> bytes:
        """
        Export a Databricks notebook as bytes. Note Databricks only supports download of notebooks
        less than 10MB in size. This function does not support direct download.

        :param databricks_path: Path on Databricks
        :return: notebook contents
        """

        json_data: Dict[str, Union[str, bool]] = {
            "path": databricks_path,
            "format": "JUPYTER",
            "direct_download": False,
        }

        response = self._do_api_call(NOTEBOOK_EXPORT, json_data)
        file_data = base64.standard_b64decode(response["content"])

        return file_data

    def get_cluster_by_id(self, cluster_id: str) -> Dict[str, Any]:

        json_data = {"cluster_id": cluster_id}
        response = self._do_api_call(GET_CLUSTER, json_data)
        return response

    def get_cluster_by_name(self, cluster_name: str) -> Dict[str, Any]:

        response = self._do_api_call(CLUSTER_LIST, {})
        for each_cluster in response["clusters"]:
            if each_cluster["cluster_name"] == cluster_name:
                return each_cluster

        raise ValueError(f"Cluster with name {cluster_name} doesn't seem to exist on Databricks")

    def list_all_clusters(self) -> Dict[str, str]:
        response = self._do_api_call(CLUSTER_LIST, {})
        name_to_id_mapping: Dict[str, str] = {}
        for each_cluster in response["clusters"]:
            name_to_id_mapping[each_cluster["cluster_name"]] = each_cluster["cluster_id"]

        return name_to_id_mapping

    def _copy_config(
        self, source_config: Dict[str, Any], target_config: Dict[str, Any], key: str
    ) -> Dict[str, Any]:

        if key in source_config:
            target_config[key] = source_config[key]

        return target_config

    def _config_cluster(
        self, cluster_name: str, init_script: str, libs=None, existing_cluster=True
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:

        if libs is None:
            libs = []

        new_cluster = {}
        if existing_cluster:
            cluster_info = self.get_cluster_by_name(cluster_name)
            if init_script:
                new_cluster["init_scripts"] = [{"dbfs": {"destination": init_script}}]

            new_cluster = self._copy_config(cluster_info, new_cluster, "autoscale")
            new_cluster = self._copy_config(cluster_info, new_cluster, "num_workers")
            new_cluster = self._copy_config(cluster_info, new_cluster, "spark_version")
            new_cluster = self._copy_config(cluster_info, new_cluster, "spark_conf")
            new_cluster = self._copy_config(cluster_info, new_cluster, "aws_attributes")
            new_cluster = self._copy_config(cluster_info, new_cluster, "node_type_id")
            new_cluster = self._copy_config(cluster_info, new_cluster, "driver_node_type_id")
            new_cluster = self._copy_config(cluster_info, new_cluster, "ssh_public_keys")
            new_cluster = self._copy_config(cluster_info, new_cluster, "custom_tags")
            new_cluster = self._copy_config(cluster_info, new_cluster, "cluster_log_conf")
            new_cluster = self._copy_config(cluster_info, new_cluster, "docker_image")
            new_cluster = self._copy_config(cluster_info, new_cluster, "spark_env_vars")
            new_cluster = self._copy_config(cluster_info, new_cluster, "enable_elastic_disk")
            new_cluster = self._copy_config(cluster_info, new_cluster, "instance_pool_id")
            new_cluster = self._copy_config(cluster_info, new_cluster, "idempotency_token")
            new_cluster = self._copy_config(
                cluster_info, new_cluster, "apply_policy_default_values"
            )
            new_cluster = self._copy_config(
                cluster_info, new_cluster, "enable_local_disk_encryption"
            )

        else:
            config_file_path = os.path.join(self.current_file_dir, "conf/databricks_cluster.json")

            with open(config_file_path, "r") as f:
                cluster_config = json.load(f)

            if cluster_name not in cluster_config:
                raise ValueError(
                    f"{cluster_name} doesn't exist in the deng-base cluster config file."
                )

            new_cluster = cluster_config[cluster_name]["definition"]

        libraries = []
        if libs:
            for lib_name in libs:
                item: Dict[str, Union[str, Dict[str, str]]] = {}
                if lib_name.endswith(".egg"):
                    item["egg"] = lib_name
                elif lib_name.endswith("whl"):
                    item["whl"] = lib_name
                else:
                    item["pypi"] = {"package": lib_name}
                libraries.append(item)

        return new_cluster, libraries

    def submit_run_on_cluster_like(
        self,
        file_path: str,
        cluster_name: str,
        init_script: str,
        existing_cluster: bool = True,
        parameters: Optional[List[str]] = None,
        libs: Optional[List[str]] = None,
        asynchronous: bool = False,
    ) -> int:
        """
        Submit a local notebook and python file to run on a specific Databricks cluster.

        :param file_path: absolute local file path
        :param cluster_name: cluster name as already exists in Databricks, or specified in the
            dengbase/conf/databricks_cluster.json file. Note jobs submitted using this function will
            always start in a new cluster and treated by Databricks as automated workload.
        :param init_script: cluster_scoped initialization script, if any. Typically the init script
            performs cluster wide initialization or install python packages from password protected
            private packages
        :param existing_cluster: If the cluster name already exists in Databricks, this function
            attempts to clone the existing cluster; if not, it will use the cluster spec in
            conf/databricks_cluster.json
        :param libs: A list of libraries to be installed on the cluster. If the library is an egg
            file, then the entire DBFS or S3 uri for the library should be specified. Otherwise it's
            assumed to be a pypi package from the default pip index. Pypi package name can include
            version as well like simplejson==3.8.0
        :param asynchronous: True if the function returns immediately, False if it's blocking and
            waiting until the job is finished.
        :return: the job id created by Databricks.
        """

        json_data: Dict[str, Any] = {}
        file_base_name = os.path.basename(file_path)
        json_data["run_name"] = file_base_name.split(".")[0]

        json_data["new_cluster"], libraries = self._config_cluster(
            cluster_name, init_script, libs, existing_cluster
        )

        if libraries:
            json_data["libraries"] = libraries

        if file_path.endswith(".py"):
            file_path_on_databricks = self.upload_file(
                file_path, f"dbfs:/FileStore/uploaded/{file_base_name}", overwrite=True
            )
            json_data["spark_python_task"] = {"python_file": file_path_on_databricks}
            if parameters:
                json_data["spark_python_task"]["parameters"] = parameters
        elif file_path.endswith(".ipynb"):
            file_path_on_databricks = self.import_notebook(
                file_path, f"/production_jobs/uploaded/{json_data['run_name']}", overwrite=True
            )
            json_data["notebook_task"] = {"notebook_path": file_path_on_databricks}
        else:
            raise ValueError("Only python source code or python jupyter notebooks are supported")

        self.logger.info(
            f"json_data sent to databricks for submit run = " f"{pprint.pformat(json_data)}"
        )

        return self._submit_run(json_data, asynchronous)

    def upload_file(
        self, file_name: str, remote_path: Union[str, None] = None, overwrite: bool = False
    ) -> str:
        """
        Upload a local file on Databricks dbfs to the location specified by remote_path.  More
        about the Databricks dbfs util can be found  `here`_. This
        method uploads 1MB chunk of data at a time and is suitable for uploading big files (data,
        etc) into Databricks.  If you want the file to be accessible (downloadable) via browser,
        make sure to start the remote_path with "/FileStore". For example, if you upload the file
        /FileStore/etl/get_data_from_sf.py, the same file can be downloaded via
        https://dbc-e73e91a3-52bb.cloud.databricks.com/files/etl/get_data_from_sf.py

        :param file_name: local absolute file path to be uploaded to Databricks
        :param remote_path: remote location on data bricks for the file. If not specified,
            the remote file name is under /temp, with the same base name as the local file name.
            For example, if the local file name is /user/jane/data/etl.py, then the remote path
            is /temp/etl.py if this parameter is not specified.
        :param overwrite: True if any existing file will be overwritten in the remote location. If
            it's set to False and the same file already exists, an exception
            RESOURCE_ALREADY_EXISTS is raised by Databricks.
        :return: the path of the file on Databricks

        .. _here: https://docs.databricks.com/data/databricks-file-system.html
        """

        if not remote_path:
            base_file_name = os.path.basename(file_name)
            remote_path = f"/temp/{base_file_name}"

        create_response = self._do_api_call(
            CREATE_FILE_STREAM, {"path": remote_path, "overwrite": overwrite}
        )
        file_handle = create_response["handle"]

        with open(file_name, "rb") as f:
            while True:
                # A block can be at most 1 MB
                block = f.read(1 << 20)
                if not block:
                    break
                data = base64.standard_b64encode(block)
                self._do_api_call(ADD_DATA_BLOCK, {"handle": file_handle, "data": data})

        self._do_api_call(CLOSE_FILE_STREAM, {"handle": file_handle})

        return remote_path

    def read_file(self, file_path: str, chunk: int = -1) -> bytes:
        """
        Reads file content from location specified by file_path on Databricks. If the file does
        not exist, this call throws an exception with RESOURCE_DOES_NOT_EXIST. If the path is a
        directory, the read length is negative, or if the offset is negative,
        this call throws an exception with INVALID_PARAMETER_VALUE.

        :param file_path: Path to file on Databricks
        :param chunk: number of bytes each time it reads. If not specified, or -1, it reads 1MB of
            data at a time
        :return: The entire file contents in bytes
        """

        # read 1MB at a time
        if chunk == -1:
            chunk = 1 << 20

        offset, bytes_read = 0, 0

        ret = b""

        while True:
            file_data = self._do_api_call(
                READ_FILE_CONTENTS,
                {"path": file_path, "offset": offset, "length": chunk},
            )

            bytes_read = file_data["bytes_read"]
            offset += bytes_read
            ret += base64.standard_b64decode(file_data["data"])

            if bytes_read < chunk:
                break

        return ret

    def get_run_page_url(self, run_id: str) -> str:
        """
        Retrieves run_page_url.
        :param run_id: id of the run
        :return: URL of the run page
        """
        json_data = {"run_id": run_id}
        response = self._do_api_call(GET_RUN_ENDPOINT, json_data)
        return response["run_page_url"]

    def get_run_state(self, run_id: str) -> RunState:
        """
        Retrieves run state of the run.
        :param run_id: id of the run
        :return: state of the run
        """
        json_data = {"run_id": run_id}
        response = self._do_api_call(GET_RUN_ENDPOINT, json_data)
        state = response["state"]
        life_cycle_state = state["life_cycle_state"]
        # result_state may not be in the state if not terminal
        result_state = state.get("result_state", None)
        state_message = state["state_message"]
        return RunState(life_cycle_state, result_state, state_message)

    def cancel_run(self, run_id: str) -> None:
        """
        Cancels the run.
        :param run_id: id of the run
        """
        json_data = {"run_id": run_id}
        self._do_api_call(CANCEL_RUN_ENDPOINT, json_data)

    def restart_cluster(self, json_data: dict) -> None:
        """
        Restarts the cluster.
        :param json_data: data dictionary containing cluster specification.
        """
        self._do_api_call(RESTART_CLUSTER_ENDPOINT, json_data)

    def start_cluster(self, json_data: dict) -> None:
        """
        Starts the cluster.
        :param json_data: data dictionary containing cluster specification.
        """
        self._do_api_call(START_CLUSTER_ENDPOINT, json_data)

    def terminate_cluster(self, json_data: dict) -> None:
        """
        Terminates the cluster.
        :param json_data: data dictionary containing cluster specification.
        """
        self._do_api_call(TERMINATE_CLUSTER_ENDPOINT, json_data)


def _retryable_error(exception):
    return (
        isinstance(
            exception,
            (requests_exceptions.ConnectionError, requests_exceptions.Timeout),
        )
        or exception.response is not None
        and exception.response.status_code >= 500
    )


RUN_LIFE_CYCLE_STATES = [
    "PENDING",
    "RUNNING",
    "TERMINATING",
    "TERMINATED",
    "SKIPPED",
    "INTERNAL_ERROR",
]


class _TokenAuth(AuthBase):
    """
    Helper class for requests Auth field. AuthBase requires you to implement the __call__
    magic function.
    """

    def __init__(self, token):
        self.token = token

    def __call__(self, r):
        r.headers["Authorization"] = "Bearer " + self.token
        return r
