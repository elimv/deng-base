from typing import Any, Dict, Set


class GSheetConfig:

    """
    Represents the configuration of the gsheet.
    """

    def __init__(self, name: str, config: Dict[str, Any], endpoint_type: str):

        """
        Constructor of GSheet config object. The config expects the dictionary with the
        following structure:
            {'source': {'spreadsheet_document': 'prefix/working/data_item',
                        'worksheet_tab': 'prefix/archive/data_item'}
                     }
        """

        self._name = name
        self._endpoint_type = endpoint_type

        # reserved for future use
        self._optional: Set[str] = set()

        if endpoint_type == "source":
            self._required = {"spreadsheet_document", "worksheet_tab", "suffix"}
        elif endpoint_type == "target":
            raise ValueError("GSheet is not supported as a target")
        else:
            raise ValueError(
                f"Got endpoint_type {endpoint_type}. endpoint_type must be either source or target."
            )

        self._properties = {}

        for property_name in self._required:
            try:
                self._properties[property_name] = config[endpoint_type][property_name]
            except KeyError:
                errmsg = (
                    f"{property_name} must exist in the configuration for google sheet "
                    f"used as {endpoint_type}"
                )
                raise ValueError(errmsg)

    @property
    def name(self):
        return self._name

    @property
    def spreadsheet_document(self):
        return self._properties["spreadsheet_document"]

    @property
    def worksheet_tab(self):
        return self._properties["worksheet_tab"]

    @property
    def suffix(self):
        return self._properties["suffix"]
