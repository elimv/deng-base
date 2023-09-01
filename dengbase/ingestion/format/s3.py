from typing import Any, Dict, Optional, Set


class S3Config:

    """
    Represents the configuration of the s3 end point in the data ingestion framework.
    """

    def __init__(self, name: str, config: Dict[str, Any], endpoint_type: str):

        """
        Constructor of GSheet config object. The config expects the dictionary with
        the following structure:
           {'source': {'bucket': 'sonder-datalake-prod',
                               'prefix': 'prefix/working/data_item',
                               'archive': 'prefix/archive/data_item',
                               'suffix': 'csv'},
            'target': {'bucket': 'sonder-datalake-prod',
                       'prefix': 'prefix/working/data_item',
                       'suffix': 'csv'}
           }
        """

        self._name = name
        self._type = endpoint_type

        # reserved for future use
        self._optional: Set[str] = set()

        if endpoint_type == "source":
            self._required = {"bucket", "prefix", "suffix", "archive"}
        elif endpoint_type == "target":
            self._required = {"bucket", "prefix", "suffix"}
            self._optional = {
                "latest_file_prefix",
                "move_existing_working_file",
                "static_file_name",
            }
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
                    f"{property_name} must exist in the configuration for S3 used "
                    f"as {endpoint_type}"
                )
                raise ValueError(errmsg)

        for property_name in self._optional:
            if property_name in config[endpoint_type]:
                self._properties[property_name] = config[endpoint_type][property_name]

    @property
    def name(self):
        return self._name

    @property
    def bucket(self):
        return self._properties["bucket"]

    @bucket.setter
    def bucket(self, value):
        if value.find("_") != -1:
            raise ValueError("S3 buckets cannot have underscore _")
        self._properties["bucket"] = value

    @property
    def prefix(self):
        return self._properties["prefix"]

    @prefix.setter
    def prefix(self, value):
        self._properties["prefix"] = value

    @property
    def archive(self):
        return self._properties["archive"]

    @archive.setter
    def archive(self, value):
        self._properties["archive"] = value

    @property
    def suffix(self):
        return self._properties["suffix"]

    @suffix.setter
    def suffix(self, value):
        self._properties["suffix"] = value

    @property
    def latest_file_prefix(self) -> Optional[str]:
        return self._properties.get("latest_file_prefix")

    @latest_file_prefix.setter
    def latest_file_prefix(self, value: str) -> None:
        if not isinstance(value, str):
            raise ValueError("The 'latest_file_prefix' must be a path")
        self._properties["latest_file_prefix"] = value

    @property
    def move_existing_working_file(self) -> Optional[bool]:
        return self._properties.get("move_existing_working_file", True)

    @move_existing_working_file.setter
    def move_existing_working_file(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise ValueError("The 'move_existing_working_file' must be a boolean")

        self._properties["move_existing_working_file"] = value

    @property
    def static_file_name(self) -> Optional[str]:
        return self._properties.get("static_file_name")

    @static_file_name.setter
    def static_file_name(self, value: str) -> None:
        if not isinstance(value, str):
            raise ValueError("The 'static_file_name' must be a string")
        self._properties["static_file_name"] = value
