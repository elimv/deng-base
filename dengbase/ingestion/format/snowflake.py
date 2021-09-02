from pathlib import Path
from typing import Any, Dict, Set, Union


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
                if endpoint_type == "target":
                    if not all([property_name in t for t in config[endpoint_type]]):
                        raise ValueError(
                            f"{property_name} not in all configuration for {endpoint_type}"
                        )
                else:
                    self._properties[property_name] = config[endpoint_type][property_name]
            except KeyError as k:
                errmsg = f"{str(k)} must exist in the configuration for S3 used as {endpoint_type}"
                raise ValueError(errmsg)

        self._target_properties = config[endpoint_type] if endpoint_type == "target" else []

        for property_name in self._optional:
            if property_name in config[endpoint_type]:
                self._properties[property_name] = config[endpoint_type][property_name]

    @property
    def name(self):
        return self._name

    def get_targets(self) -> Union[str, Dict[str, Any]]:
        return self._target_properties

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
