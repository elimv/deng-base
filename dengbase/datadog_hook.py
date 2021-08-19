from datadog import api, initialize
from datadog.api.exceptions import HTTPError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed
from typing import Any, Dict, List, Optional

from dengbase.base import BaseHook

RETRY_LIMIT = 5
RETRY_WAIT = 5


class DatadogHook(BaseHook):
    """
    Thin wrapper around https://docs.datadoghq.com/api/
    """

    def __init__(self, api_key=None, app_key=None, context=None):
        super().__init__(context=context)

        self.api_key = api_key
        self.app_key = app_key

        self._initialize()

    def _initialize(self):
        initialize(api_key=self.api_key, app_key=self.app_key)

    def event_monitor(self, query, name, message, tags, options):
        response = self.create_monitor(
            monitor_type="event alert",
            query=query,
            name=name,
            message=message,
            tags=tags,
            options=options,
        )
        return response

    def create_monitor(self, monitor_type, query, name, message, tags=[], options={}):
        response = api.Monitor.create(
            type=monitor_type,
            query=query,
            name=name,
            message=message,
            tags=tags,
            options=options,
        )
        return response

    def update_monitor(self, monitor_id, **kwargs):

        response = api.Monitor.update(monitor_id, **kwargs)
        return response

    def get_monitor(self, monitor_id, group_states="all"):
        response = api.Monitor.get(monitor_id, group_states="all")
        return response

    def search_monitor(self, query=None, page=None, per_page=None, sort=None):
        response = api.Monitor.search(query=query, page=page, per_page=per_page, sort=sort)
        return response

    def delete_monitor(self, monitor_id):
        response = api.Monitor.delete(monitor_id)
        return response

    @retry(
        reraise=True,
        retry=retry_if_exception_type(HTTPError),
        stop=stop_after_attempt(RETRY_LIMIT),
        wait=wait_fixed(RETRY_WAIT),
    )
    def send_metric(self, metric_name, datapoint, host=None, tags=None, type_=None, interval=None):
        """
        Sends a single datapoint metric to DataDog
        :param metric_name: The name of the metric
        :type metric_name: str
        :param datapoint: A single integer or float related to the metric
        :type datapoint: int or float
        :param tags: A list of tags associated with the metric
        :type tags: list
        :param type_: Type of your metric: gauge, rate, or count
        :type type_: str
        :param interval: If the type of the metric is rate or count,
            define the corresponding interval
        :type interval: int
        """

        # ocassionally datadog returns a 504 that needs to be retried
        response = api.Metric.send(
            metric=metric_name,
            points=datapoint,
            host=host,
            tags=tags,
            type=type_,
            interval=interval,
        )

        self.validate_response(response)
        return response

    def send_event(
        self,
        *,
        title: str,
        description: str,
        tags: Optional[List[str]] = None,
        alert_type: str = "info"
    ) -> Dict[str, Any]:
        """
        Posts an event to the Datadog API

        :param title: A short descriptive title for the event
        :param description: A description of the event
        :param tags: A list of tags to be used to find and group events
        :param alert_type: Level of the alert.
            Should be one of ["error", "warning", "info", "success"]. (Default: "info")

        :return: The API's response
        """
        tags = tags or []

        response = api.Event.create(title=title, text=description, tags=tags, alert_type=alert_type)
        self.validate_response(response)
        return response

    def validate_response(self, response):
        if response["status"] != "ok":
            self.log.error("Datadog returned: %s", response)
            raise Exception("Error status received from Datadog")
