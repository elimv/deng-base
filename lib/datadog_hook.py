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

    def create_monitor(self, monitor_type, query, name, message, tags,
                       options):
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
