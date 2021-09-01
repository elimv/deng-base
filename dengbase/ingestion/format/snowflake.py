from pathlib import Path
from typing import Any, Dict, Set


class SnowflakeConfig:
    def __init__(self, name: str, config: Dict[str, Any], endpoint_type: str):

        self._name = name
        self._type = endpoint_type

        if endpoint_type == "source":
            self._required = {"query", "delimiter"}
            self._optional: Set[str] = set()
        elif endpoint_type == "target":
            self._required = {"schema", "table_name", "format", "format_options"}
            self._optional = {"schema_file", "db_clean_up_query"}
        else:
            raise ValueError(
                f"Got endpoint_type {endpoint_type}. endpoint_type must be either source or target."
            )

        self._properties = {}

        for property_name in self._required:
            try:
                self._properties[property_name] = config[endpoint_type][property_name]
            except KeyError as k:
                errmsg = f"{str(k)} must exist in the configuration for S3 used as {endpoint_type}"
                raise ValueError(errmsg)

        for property_name in self._optional:
            if property_name in config[endpoint_type]:
                self._properties[property_name] = config[endpoint_type][property_name]

    @property
    def name(self):
        return self._name

    @property
    def schema(self):
        return self._properties["schema"]

    @property
    def table_name(self):
        return self._properties["table_name"]

    @property
    def format(self):
        return self._properties["format"]

    @property
    def format_options(self):
        return self._properties["format_options"]

    @property
    def schema_file(self):
        return self._properties.get("schema_file")

    @property
    def db_clean_up_query(self):
        return self._properties.get("db_clean_up_query")

    @property
    def query(self) -> str:
        try:
            query = self._properties["query"]
        except KeyError:
            raise
        else:
            if query.endswith(".sql"):
                query = Path(query).read_text()
        return query

    @property
    def delimiter(self):
        return self._properties.get("delimiter")

    def validate(self):
        pass
