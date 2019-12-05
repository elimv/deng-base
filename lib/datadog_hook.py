from datadog import initialize, api
import os


class DatadogHook():
    '''
    Thin wrapper around https://docs.datadoghq.com/api/
    '''
    def __init__(self):
        options = {
            'api_key': os.getenv('DATA_ENG_DATADOG_API_KEY'),
            'application_key': os.getenv('DATA_ENG_DATADOG_APP_KEY')
        }
        initialize(**options)

    def event_monitor(self, query, name, message, tags, options):
        response = self.create_monitor(monitor_type='event alert',
                                       query=query,
                                       name=name,
                                       message=message,
                                       tags=tags,
                                       options=options)
        return response

    def create_monitor(self,
                       monitor_type,
                       query,
                       name,
                       message,
                       tags=[],
                       options={}):
        response = api.Monitor.create(type=monitor_type,
                                      query=query,
                                      name=name,
                                      message=message,
                                      tags=tags,
                                      options=options)
        return response

    def update_monitor(self, monitor_id, **kwargs):

        response = api.Monitor.update(monitor_id, **kwargs)
        return response

    def get_monitor(self, monitor_id, group_states='all'):
        response = api.Monitor.get(monitor_id, group_states='all')
        return response

    def search_monitor(self, query=None, page=None, per_page=None, sort=None):
        response = api.Monitor.search(query=query,
                                      page=page,
                                      per_page=per_page,
                                      sort=sort)
        return response

    def delete_monitor(self, monitor_id):
        response = api.Monitor.delete(monitor_id)
        return response

    def send_metric(self,
                    metric_name,
                    datapoint,
                    host=None,
                    tags=None,
                    type_=None,
                    interval=None):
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
        :param interval: If the type of the metric is rate or count, define the corresponding interval
        :type interval: int
        """
        response = api.Metric.send(metric=metric_name,
                                   points=datapoint,
                                   host=host,
                                   tags=tags,
                                   type=type_,
                                   interval=interval)

        self.validate_response(response)
        return response

    def validate_response(self, response):
        if response['status'] != 'ok':
            #self.log.error("Datadog returned: %s", response)
            print("Datadog returned: %s", response)
            raise Exception("Error status received from Datadog")
