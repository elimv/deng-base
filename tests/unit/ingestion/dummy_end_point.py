from collections import defaultdict

from dengbase.ingestion.endpoint import EndPoint


class DummyTarget(EndPoint):
    """
    This class exists purely just to make testing a bit easier. It should not be used in the
    actual DIF
    """

    def __init__(self):
        self.__dumped_data = defaultdict(set)

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        pass

    def dump_data(self, data_item_name: str, uri: str) -> None:
        self.__dumped_data[data_item_name].add(uri)

    @property
    def dumped_data(self):
        return self.__dumped_data

    def set_up(self):
        pass

    def tear_down(self) -> None:
        pass
