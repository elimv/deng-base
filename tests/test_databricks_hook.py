import itertools

from unittest import TestCase
from unittest.mock import patch, MagicMock, PropertyMock

from requests import exceptions as requests_exceptions

from dengbase.databricks_hook import (
    DatabricksHook,
    RunState,
    SUBMIT_RUN_ENDPOINT,
)


TASK_ID = "databricks-operator"
DEFAULT_CONN_ID = "databricks_default"
NOTEBOOK_TASK = {"notebook_path": "/test"}
NEW_CLUSTER = {
    "spark_version": "2.0.x-scala2.10",
    "node_type_id": "r3.xlarge",
    "num_workers": 1,
}
CLUSTER_ID = "cluster_id"
RUN_ID = 1
JOB_ID = 42
HOST = "xx.cloud.databricks.com"
HOST_WITH_SCHEME = "https://xx.cloud.databricks.com"
LOGIN = "login"
PASSWORD = "password"
TOKEN = "token"
RUN_PAGE_URL = "https://XX.cloud.databricks.com/#jobs/1/runs/1"
LIFE_CYCLE_STATE = "PENDING"
STATE_MESSAGE = "Waiting for cluster"
GET_RUN_RESPONSE = {
    "run_page_url": RUN_PAGE_URL,
    "state": {"life_cycle_state": LIFE_CYCLE_STATE, "state_message": STATE_MESSAGE},
}
NOTEBOOK_PARAMS = {"dry-run": "true", "oldest-time-to-consider": "1457570074236"}
JAR_PARAMS = ["param1", "param2"]
RESULT_STATE = None

BASE_CONFIG = {"default_token": TOKEN, "default_host": HOST}
DEFAULT_ENV = {
    "DATABRICKS_LOGIN": LOGIN,
    "DATABRICKS_PASSWORD": PASSWORD,
}


def run_now_endpoint(host):
    """
    Utility function to generate the run now endpoint given the host.
    """
    return "https://{}/api/2.0/jobs/run-now".format(host)


def submit_run_endpoint(host):
    """
    Utility function to generate the submit run endpoint given the host.
    """
    return "https://{}/api/2.0/jobs/runs/submit".format(host)


def get_run_endpoint(host):
    """
    Utility function to generate the get run endpoint given the host.
    """
    return "https://{}/api/2.0/jobs/runs/get".format(host)


def cancel_run_endpoint(host):
    """
    Utility function to generate the get run endpoint given the host.
    """
    return "https://{}/api/2.0/jobs/runs/cancel".format(host)


def start_cluster_endpoint(host):
    """
    Utility function to generate the get run endpoint given the host.
    """
    return "https://{}/api/2.0/clusters/start".format(host)


def restart_cluster_endpoint(host):
    """
    Utility function to generate the get run endpoint given the host.
    """
    return "https://{}/api/2.0/clusters/restart".format(host)


def terminate_cluster_endpoint(host):
    """
    Utility function to generate the get run endpoint given the host.
    """
    return "https://{}/api/2.0/clusters/delete".format(host)


def create_valid_response_mock(content):
    response = MagicMock()
    response.json.return_value = content
    return response


def create_post_side_effect(exception, status_code=500):
    if exception != requests_exceptions.HTTPError:
        return exception()
    else:
        response = MagicMock()
        response.status_code = status_code
        response.raise_for_status.side_effect = exception(response=response)
        return response


def setup_mock_requests_with_exceptions(
    mock_requests, exception, status_code=500, error_count=None, response_content=None
):
    side_effect = create_post_side_effect(exception, status_code)

    if error_count is None:
        # POST requests will fail indefinitely
        mock_requests.post.side_effect = itertools.repeat(side_effect)
    else:
        # POST requests will fail 'error_count' times, and then they will succeed (once)
        mock_requests.post.side_effect = [side_effect] * error_count + [
            create_valid_response_mock(response_content)
        ]


class RunStateTest(TestCase):
    def test_is_terminal_true(self):
        terminal_states = ["TERMINATED", "SKIPPED", "INTERNAL_ERROR"]
        for state in terminal_states:
            run_state = RunState(state, "", "")
            self.assertTrue(run_state.is_terminal)

    def test_is_terminal_false(self):
        non_terminal_states = ["PENDING", "RUNNING", "TERMINATING"]
        for state in non_terminal_states:
            run_state = RunState(state, "", "")
            self.assertFalse(run_state.is_terminal)

    def test_is_terminal_with_nonexistent_life_cycle_state(self):
        run_state = RunState("blah", "", "")
        with self.assertRaises(Exception):
            run_state.is_terminal

    def test_is_successful(self):
        run_state = RunState("TERMINATED", "SUCCESS", "")
        self.assertTrue(run_state.is_successful)


class DatabricksHookTest(TestCase):
    def setUp(self):
        self.base_patch = patch("dengbase.databricks_hook.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = MagicMock()

        self.environ_patch = patch.dict(
            "dengbase.databricks_hook.os.environ", DEFAULT_ENV
        )
        self.patched_os_environ = self.environ_patch.start()

        self.sleep_patch = patch("dengbase.databricks_hook.sleep")
        self.patched_sleep = self.sleep_patch.start()

    def tearDown(self):
        self.base_patch.stop()
        self.environ_patch.stop()
        self.sleep_patch.stop()

    def test_parse_host_with_proper_host(self):
        hook = DatabricksHook()
        host = hook._parse_host(HOST)
        self.assertEqual(host, HOST)

    def test_parse_host_with_scheme(self):
        hook = DatabricksHook()
        host = hook._parse_host(HOST_WITH_SCHEME)
        self.assertEqual(host, HOST)

    def test_init_bad_retry_limit(self):
        with self.assertRaises(ValueError):
            DatabricksHook(retry_limit=0)

    def test_do_api_call_retries_with_retryable_error(self):
        hook = DatabricksHook()
        for exception in [
            requests_exceptions.ConnectionError,
            requests_exceptions.SSLError,
            requests_exceptions.Timeout,
            requests_exceptions.ConnectTimeout,
            requests_exceptions.HTTPError,
        ]:
            with patch("dengbase.databricks_hook.requests") as mock_requests:
                with patch.object(hook.log, "error") as mock_errors:
                    setup_mock_requests_with_exceptions(mock_requests, exception)

                    with self.assertRaises(Exception):
                        hook._do_api_call(SUBMIT_RUN_ENDPOINT, {})

                    self.assertEqual(mock_errors.call_count, hook.retry_limit)

    @patch("dengbase.databricks_hook.requests")
    def test_do_api_call_does_not_retry_with_non_retryable_error(self, mock_requests):
        setup_mock_requests_with_exceptions(
            mock_requests, requests_exceptions.HTTPError, status_code=400
        )
        hook = DatabricksHook()
        with patch.object(hook.log, "error") as mock_errors:
            with self.assertRaises(Exception):
                hook._do_api_call(SUBMIT_RUN_ENDPOINT, {})

            mock_errors.assert_not_called()

    def test_do_api_call_succeeds_after_retrying(self):
        hook = DatabricksHook()
        for exception in [
            requests_exceptions.ConnectionError,
            requests_exceptions.SSLError,
            requests_exceptions.Timeout,
            requests_exceptions.ConnectTimeout,
            requests_exceptions.HTTPError,
        ]:
            with patch("dengbase.databricks_hook.requests") as mock_requests:
                with patch.object(hook.log, "error") as mock_errors:
                    setup_mock_requests_with_exceptions(
                        mock_requests,
                        exception,
                        error_count=2,
                        response_content={"run_id": "1"},
                    )

                    response = hook._do_api_call(SUBMIT_RUN_ENDPOINT, {})

                    self.assertEqual(mock_errors.call_count, 2)
                    self.assertEqual(response, {"run_id": "1"})

    def test_do_api_call_waits_between_retries(self):
        retry_delay = 5
        hook = DatabricksHook()
        hook.retry_delay = 5

        for exception in [
            requests_exceptions.ConnectionError,
            requests_exceptions.SSLError,
            requests_exceptions.Timeout,
            requests_exceptions.ConnectTimeout,
            requests_exceptions.HTTPError,
        ]:
            with patch("dengbase.databricks_hook.requests") as mock_requests:
                self.patched_sleep.reset_mock()
                setup_mock_requests_with_exceptions(mock_requests, exception)

                with self.assertRaises(Exception):
                    hook._do_api_call(SUBMIT_RUN_ENDPOINT, {})

                self.assertEqual(
                    len(self.patched_sleep.mock_calls), hook.retry_limit - 1
                )
                self.patched_sleep.assert_called_with(retry_delay)

    @patch("dengbase.databricks_hook.requests")
    def test_submit_run(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.post.return_value.json.return_value = {"run_id": "1"}
        _json = {"notebook_task": NOTEBOOK_TASK, "new_cluster": NEW_CLUSTER}
        run_id = hook.submit_run(_json)

        self.assertEqual(run_id, "1")
        mock_requests.post.assert_called_once_with(
            submit_run_endpoint(HOST),
            json={
                "notebook_task": NOTEBOOK_TASK,
                "new_cluster": NEW_CLUSTER,
            },
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_get_run_page_url(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.get.return_value.json.return_value = GET_RUN_RESPONSE

        run_page_url = hook.get_run_page_url(RUN_ID)

        self.assertEqual(run_page_url, RUN_PAGE_URL)
        mock_requests.get.assert_called_once_with(
            get_run_endpoint(HOST),
            json={"run_id": RUN_ID},
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_get_run_state(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.get.return_value.json.return_value = GET_RUN_RESPONSE

        run_state = hook.get_run_state(RUN_ID)

        self.assertEqual(
            run_state, RunState(LIFE_CYCLE_STATE, RESULT_STATE, STATE_MESSAGE)
        )
        mock_requests.get.assert_called_once_with(
            get_run_endpoint(HOST),
            json={"run_id": RUN_ID},
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_cancel_run(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.post.return_value.json.return_value = GET_RUN_RESPONSE

        hook.cancel_run(RUN_ID)

        mock_requests.post.assert_called_once_with(
            cancel_run_endpoint(HOST),
            json={"run_id": RUN_ID},
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_start_cluster(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.codes.ok = 200
        mock_requests.post.return_value.json.return_value = {}
        status_code_mock = PropertyMock(return_value=200)
        type(mock_requests.post.return_value).status_code = status_code_mock

        hook.start_cluster({"cluster_id": CLUSTER_ID})

        mock_requests.post.assert_called_once_with(
            start_cluster_endpoint(HOST),
            json={"cluster_id": CLUSTER_ID},
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_restart_cluster(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.codes.ok = 200
        mock_requests.post.return_value.json.return_value = {}
        status_code_mock = PropertyMock(return_value=200)
        type(mock_requests.post.return_value).status_code = status_code_mock

        hook.restart_cluster({"cluster_id": CLUSTER_ID})

        mock_requests.post.assert_called_once_with(
            restart_cluster_endpoint(HOST),
            json={"cluster_id": CLUSTER_ID},
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_terminate_cluster(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.codes.ok = 200
        mock_requests.post.return_value.json.return_value = {}
        status_code_mock = PropertyMock(return_value=200)
        type(mock_requests.post.return_value).status_code = status_code_mock

        hook.terminate_cluster({"cluster_id": CLUSTER_ID})

        mock_requests.post.assert_called_once_with(
            terminate_cluster_endpoint(HOST),
            json={"cluster_id": CLUSTER_ID},
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )

    @patch("dengbase.databricks_hook.requests")
    def test_run_now(self, mock_requests):
        hook = DatabricksHook()
        mock_requests.codes.ok = 200
        mock_requests.post.return_value.json.return_value = {"run_id": "1"}
        status_code_mock = PropertyMock(return_value=200)
        type(mock_requests.post.return_value).status_code = status_code_mock
        _json = {
            "notebook_params": NOTEBOOK_PARAMS,
            "jar_params": JAR_PARAMS,
            "job_id": JOB_ID,
        }
        with patch(
            "dengbase.databricks_hook.DatabricksHook"
            "._handle_databricks_operator_execution"
        ) as mocked_op:
            run_id = hook.run_now(_json)

        self.assertEqual(run_id, "1")
        mocked_op.assert_called_once_with(run_id)
        mock_requests.post.assert_called_once_with(
            run_now_endpoint(HOST),
            json={
                "notebook_params": NOTEBOOK_PARAMS,
                "jar_params": JAR_PARAMS,
                "job_id": JOB_ID,
            },
            auth=(LOGIN, PASSWORD),
            timeout=hook.timeout_seconds,
        )
