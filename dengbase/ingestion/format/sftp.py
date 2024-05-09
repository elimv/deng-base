from typing import Any, Dict, Optional, Set


class SftpConfig:

    """
    Represents the configuration of the sftp end point in the data ingestion framework.
    """

    def __init__(self, name: str, config: Dict[str, Any], endpoint_type: str):

        """
        Constructor of sftp config object. The config expects the dictionary with
        the following structure:
           {'source': {'remote_directory_name': 'toSonder',
                       'pattern': 'sonder-([-A-Z0-9]+).csv'}
           }
           OR,
           {'target': {'remote_directory_name': 'fromSonder',
                       'remote_file_name': 'sonder-data-{{ datetime.strftime("%Y-%m-%d") }}.csv' }
           }

           remote_file_name can optionally use datetime and uuid variables as python datetime object and string object
           and invoke associated functions in jinja template.
        """

        self._name = name
        self._type = endpoint_type

        self._required = {"remote_directory_name"}

        if self._type == "source":
            self._required.add("pattern")
        elif self._type == "target":
            self._required.add("remote_file_name")
        else:
            raise ValueError(
                f"Got endpoint_type {endpoint_type}. endpoint_type must be either source or target."
            )

        self._properties = {}

        if config[self._type].keys() != self._required:
            raise ValueError(
                f"For {endpoint_type} endpoint, {self._required} and only must be defined"
            )

        for property_name in self._required:
            self._properties[property_name] = config[endpoint_type][property_name]

    @property
    def name(self):
        return self._name

    @property
    def remote_directory_name(self):
        return self._properties["remote_directory_name"]

    @property
    def pattern(self):
        return self._properties["pattern"]

    @property
    def remote_file_name(self):
        return self._properties["remote_file_name"]
