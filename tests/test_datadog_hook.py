import itertools
from unittest import TestCase, mock

from datadog.api.exceptions import HTTPError
from dengbase.datadog_hook import RETRY_LIMIT, DatadogHook
from tenacity import wait_none

DEFAULT_ENV = {
    "DATA_ENG_DATADOG_API_KEY": "apikey",
    "DATA_ENG_DATADOG_APP_KEY": "appkey",
}

APP_KEY = "app_key"
API_KEY = "api_key"
METRIC_NAME = "metric"
DATAPOINT = 7
TAGS = ["tag"]
TYPE = "rate"
INTERVAL = 30
TITLE = "title"
TEXT = "text"
AGGREGATION_KEY = "aggregation-key"
ALERT_TYPE = "warning"
DATE_HAPPENED = 12345
HANDLE = "handle"
PRIORITY = "normal"
RELATED_EVENT_ID = 7
DEVICE_NAME = "device-name"
HOST = "xxx.datadog.com"

BASE_CONFIG = {}


class TestDatadogHook(TestCase):
    def setUp(self):

        self.env_patch = mock.patch.dict(
            "dengbase.datadog_hook.os.environ", DEFAULT_ENV, clear=True
        )
        self.patched_os_env = self.env_patch.start()

        self.hook = DatadogHook()
        self.hook.send_metric.retry.wait = wait_none()  # disable waits for unittests
        # https://stackoverflow.com/questions/47906671/python-retry-with-tenacity-disable-wait-for-unittest

    def tearDown(self):
        self.env_patch.stop()

    def test_validate_response_valid(self):
        try:
            self.hook.validate_response({"status": "ok"})
        except Exception:
            self.fail("Unexpected Exception raised")

    def test_validate_response_invalid(self):
        with self.assertRaises(Exception):
            self.hook.validate_response({"status": "error"})

    @mock.patch("dengbase.datadog_hook.api.Metric.send")
    def test_send_metric_success(self, mock_send):
        mock_send.return_value = {"status": "ok"}
        self.hook.send_metric(
            METRIC_NAME,
            DATAPOINT,
            host=HOST,
            tags=TAGS,
            type_=TYPE,
            interval=INTERVAL,
        )
        mock_send.assert_called_with(
            metric=METRIC_NAME,
            points=DATAPOINT,
            host=HOST,
            tags=TAGS,
            type=TYPE,
            interval=INTERVAL,
        )

    @mock.patch("dengbase.datadog_hook.api.Metric.send")
    def test_send_metric_failure_after_retry(self, mock_send):
        mock_send.side_effect = itertools.repeat(HTTPError)

        with self.assertRaises(HTTPError):
            self.hook.send_metric(
                METRIC_NAME,
                DATAPOINT,
                host=HOST,
                tags=TAGS,
                type_=TYPE,
                interval=INTERVAL,
            )

        self.assertEqual(mock_send.call_count, RETRY_LIMIT)

    @mock.patch("dengbase.datadog_hook.api.Metric.send")
    def test_send_metric_success_after_retry(self, mock_send):
        mock_send.side_effect = [HTTPError, HTTPError, mock.DEFAULT]
        mock_send.return_value = {"status": "ok"}

        self.hook.send_metric(
            METRIC_NAME,
            DATAPOINT,
            host=HOST,
            tags=TAGS,
            type_=TYPE,
            interval=INTERVAL,
        )

        self.assertEqual(mock_send.call_count, 3)

    @mock.patch("dengbase.datadog_hook.api.Monitor.create")
    def test_create_monitor(self, mock_create):
        mock_create.response_value = {"status": "ok"}
        self.hook.create_monitor(
            monitor_type="type",
            query="query",
            name="name",
            message="message",
            tags=TAGS,
            options="options",
        )

        mock_create.assert_called_once_with(
            type="type",
            query="query",
            name="name",
            message="message",
            tags=TAGS,
            options="options",
        )

    @mock.patch("dengbase.datadog_hook.api.Monitor.create")
    def test_event_monitor(self, mock_create):
        mock_create.response_value = {"status": "ok"}
        self.hook.create_monitor(
            monitor_type="event alert",
            query="query",
            name="name",
            message="message",
            tags=TAGS,
            options="options",
        )

        mock_create.assert_called_once_with(
            type="event alert",
            query="query",
            name="name",
            message="message",
            tags=TAGS,
            options="options",
        )

    @mock.patch("dengbase.datadog_hook.api.Monitor.update")
    def test_update_monitor(self, mock_update):
        mock_update.response_value = {"status": "ok"}
        self.hook.update_monitor(monitor_id=1)
        mock_update.assert_called_once_with(1)

    @mock.patch("dengbase.datadog_hook.api.Monitor.get")
    def test_get_monitor(self, mock_get):
        mock_get.response_value = {"status": "ok"}
        self.hook.get_monitor(monitor_id=1, group_states="all")
        mock_get.assert_called_once_with(1, group_states="all")

    @mock.patch("dengbase.datadog_hook.api.Monitor.search")
    def test_search_monitor(self, mock_search):
        mock_search.response_value = {"status": "ok"}
        self.hook.search_monitor(query="query", page="page", per_page=1, sort="sort")
        mock_search.assert_called_once_with(
            query="query", page="page", per_page=1, sort="sort"
        )

    @mock.patch("dengbase.datadog_hook.api.Monitor.delete")
    def test_delete_monitor(self, mock_delete):
        mock_delete.response_value = {"status": "ok"}
        self.hook.delete_monitor(monitor_id=1)
        mock_delete.assert_called_once_with(1)
