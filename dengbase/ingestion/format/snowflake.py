"""
Contains configuration and supporting methods for snowflake endpoint
"""

import csv
from pathlib import Path
from typing import Any, Dict, List, Set, Union


def _validate(property_name: str, property_val: Union[str, int, float], endpoint_type: str):
    """
    Validate the property value against allowed property value
    :param property_name: Name of the property
    :param property_val: Value of the property as specified in the config file
    :param endpoint_type:  Name of the endpoint type, either "source" or "target"
    :return: None
    """
    if property_name in SnowflakeConfig.valid_option and (
        property_val not in SnowflakeConfig.valid_option[property_name]
    ):
        raise ValueError(
            f"{property_name} in SnowflakeConfig for {endpoint_type} must be a "
            f"value of {SnowflakeConfig.valid_option[property_name]}"
        )


class SnowflakeConfig:

    """
    This class wraps up configurations relevant to snowflake endpoint used as either a source
    or destination. When Snowflake endpoint is used as a source, the endpoint extracts a specified
    query and writes the results of the query to a file. The configuration for snowflake endpoint
    used as source looks like the following:


    data_item:
        item_1:
            source:
                query: select col1 from sample_table
                delimiter: "\t"
                quoting_option: nonnumeric


    where delimiter and query fields are required, but quoting_option is optional. When
    quoting_optional is specified, it should be either "minimal", "nonnumeric", "none" or "all".
    These options corresponds to the quoting options available to the to_csv function of the pandas
    dataframe. When quoting_optional is not specified, the quoting of columns defaults to "minimal"

    The query field can either be an actual query string, or a path to the file containing the sql
    string. The path must be relative to the directory where the program is launched.

    The configuration for snowflake endpoint used as target looks like the following:

    data_item:
        item_1:
            target:
                - schema_file: schema/schema.json
                    schema: dwh.schema1
                    format: json
                    table_name: sample_table1
                    format_options:
                      strip_outer_array: True
                - schema_file: schema/schema2.json
                    schema: dwh.schema1
                    format: json
                    table_name: sample_table2
                    format_options:
                      strip_outer_array: True


    where schema, format, table_name and format_options are required parameters. The format_options
    should mirror those supported by snowflake's ingestion of the corresponding data type, see
    https://docs.snowflake.com/en/sql-reference/sql/copy-into-table.html#format-type-options-formattypeoptions
    The format field should be one of json, csv or excel. The example given here also allows a
    single data source to be ingested into multiple targets by specifying an array of
    configurations. This is useful when ingesting nested json files.
    """

    quoting_option_map = {
        "minimal": csv.QUOTE_MINIMAL,
        "nonnumeric": csv.QUOTE_NONNUMERIC,
        "none": csv.QUOTE_NONE,
        "all": csv.QUOTE_ALL,
    }
    valid_option = {
        "quoting_option": list(quoting_option_map.keys()),
        "format": ["csv", "json", "excel"],
    }

    def __init__(self, name: str, config: Dict[str, Any], endpoint_type: str):
        """
        Initialize the internals of the classes
        :param name: name of the config
        :param config: configuration as defined in the config file
        :param endpoint_type: type of endpoint, either source or target
        """

        self._name = name
        self._type = endpoint_type

        if endpoint_type == "source":
            self._required = {"query", "delimiter"}
            self._optional: Set[str] = {"quoting_option", "write_index"}
        elif endpoint_type == "target":
            self._required = {"schema", "table_name", "format", "format_options"}
            self._optional = {"schema_file", "db_clean_up_query", "is_truncate_required"}
        else:
            raise ValueError(
                f"Got endpoint_type {endpoint_type}. endpoint_type must be either source or target."
            )

        self._properties = {}

        # config[endpoint_type] may be a dict instead of list of dict, so convert it to be a
        # list of dict to be backwards compatible. For now this applies only to when snowflake
        # is used as target
        if endpoint_type == "target":
            self._target_properties = (
                [config[endpoint_type]]
                if type(config[endpoint_type]) is dict
                else config[endpoint_type]
            )

        for property_name in self._required:
            try:
                # validate the required parameters for "target" configuration
                if endpoint_type == "target":
                    if not all([property_name in t for t in self._target_properties]):
                        raise ValueError(
                            f"{property_name} not in all configuration for {endpoint_type}"
                        )
                    for each_property in self._target_properties:
                        _validate(property_name, each_property[property_name], endpoint_type)
                else:
                    # validate and set the required property for "source" configuration
                    _validate(property_name, config[endpoint_type][property_name], endpoint_type)
                    self._properties[property_name] = config[endpoint_type][property_name]
            except KeyError as k:
                errmsg = (
                    f"{str(k)} must exist in the configuration for Snowflake used as "
                    f"{endpoint_type}"
                )
                raise ValueError(errmsg)

        for property_name in self._optional:
            if endpoint_type == "source" and property_name in config[endpoint_type]:
                property_val = config[endpoint_type][property_name]
                _validate(property_name, property_val, endpoint_type)
                self._properties[property_name] = property_val

    @property
    def name(self) -> str:
        """Returns the name property"""
        return self._name

    def get_targets(self) -> List[Dict[str, Any]]:
        """
        Returns target config as list
        :return: a list of target config
        """
        if self._type == "source":
            raise ValueError(
                "Invalid call to get_targets when Snowflake endpoint is used as a source"
            )

        return self._target_properties

    @property
    def query(self) -> str:
        """
        Returns query specified in the config, or the query string contained in
        the specified file
        :return: query string
        """
        try:
            query = self._properties["query"]
        except KeyError:
            raise
        else:
            if query.endswith(".sql"):
                query = Path(query).read_text()
        return query

    @property
    def delimiter(self) -> str:
        """
        Returns the delimiter string
        :return: delimiter string
        """
        return self._properties.get("delimiter", ",")

    @property
    def write_index(self) -> bool:
        """
        Returns whether row names should be written
        :return: True if row names should be written, False otherwise. Defaults to True
        """
        return self._properties.get("write_index", True)

    @property
    def quoting_option(self) -> int:
        """
        Returns quoting_option to be used by the snowflake endpoint
        :return: quoting_option
        """
        return SnowflakeConfig.quoting_option_map[self._properties.get("quoting_option", "minimal")]
