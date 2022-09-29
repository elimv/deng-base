import json
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Union

from dengbase.logger import LoggingMixin


def read_env_file(config_file: str) -> Dict[str, Any]:
    """
    read end file contents
    :param config_file: Configuration file path relative to the caller
    :return: A dictionary representing the config file json
    """
    with open(config_file, "r") as f:
        return json.load(f)


class Config(ABC, LoggingMixin):
    """
    Abstract base class for configuration of instance group, cluster and specs, etc.
    """

    def __init__(self) -> None:
        """
        Constructor of class
        """
        # if config file is passed in, it takes precedence
        super().__init__()

    @abstractmethod
    def to_aws(self) -> Union[Dict[str, Any], List[Any]]:
        """
        Convert this config object to Dict or List format accepted by AWS EMR api.
        :return: A dictionary or list typically required as parameter passed to AWS EMR api call
        """
        pass
