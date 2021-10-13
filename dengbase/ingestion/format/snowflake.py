from pathlib import Path
from typing import Any, Dict, List, Set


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

        # config[endpoint_type] may be a dict instead of list of dict, so convert it to be a
        # list of dict to be backwards compatible
        if endpoint_type == "target":
            self._target_properties = (
                [config[endpoint_type]]
                if type(config[endpoint_type]) is dict
                else config[endpoint_type]
            )
            print(type(config[endpoint_type]))

        for property_name in self._required:
            try:
                if endpoint_type == "target":
                    if not all([property_name in t for t in self._target_properties]):
                        raise ValueError(
                            f"{property_name} not in all configuration for {endpoint_type}"
                        )
                else:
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

    def get_targets(self) -> List[Dict[str, Any]]:

        if self._type == "source":
            raise ValueError(
                "Invalid call to get_targets when Snowflake endpoint is used as a source"
            )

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
