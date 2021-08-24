from abc import ABC, abstractmethod
from datetime import datetime
from typing import NamedTuple


class PipelineExecutionAttribute(NamedTuple):
    utc_now: datetime
    config_file_abs_dir: str
    environment: str
    uuid: str


class EndPoint(ABC):
    """
    An abstract class that represents a connection to a data source or target. To implement a
    connection to a data source or target, one should extend this class and provide the logic to
    collect and save data.
    """

    @abstractmethod
    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        """
        Collect data from the source.
        :param target: the target end point to call dump_data to store data.
        :return:
        """
        pass

    @abstractmethod
    def dump_data(self, data_item_name: str, data_location_uri: str) -> None:
        """
        Save data to the
        :param data_item_name: name of the data item
        :param uri: the location of this data item
        :return:
        """
        pass

    @abstractmethod
    def set_up(self) -> None:
        """
        Performs any necessary additional initialization, e.g. connecting to external systems, etc
        """
        pass

    @abstractmethod
    def tear_down(self) -> None:
        """
        Performs any necessary clean up operations. e.g. removing temporary files, etc
        """
