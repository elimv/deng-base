import csv
import pytest

from dengbase.ingestion.snowflake_endpoint import SnowflakeConfig


@pytest.fixture
def sql_query():
    return "select column from table"


@pytest.fixture
def snowflake_source_config_with_raw_sql(sql_query):
    return {
        "source": {"query": sql_query, "delimiter": "|"},
    }


@pytest.fixture
def snowflake_source_config_with_missing_required_field(sql_query):
    return {
        "source": {"query": sql_query},
    }


@pytest.fixture
def snowflake_target_config_missing_required_field(sql_query):
    return {
        "target": [
            {
                "schema_file": "schema/hotels.json",
                "schema": "dwh.otainsight",
                "format": "json",
                "format_options": {"strip_outer_array": True},
            }
        ],
    }


@pytest.fixture
def snowflake_source_config_with_sql_file(tmp_path, sql_query):

    query_path = tmp_path / "sql_query.sql"
    query_path.write_text(sql_query)

    return {
        "source": {"query": query_path.as_posix(), "delimiter": "|", "quoting_option": "minimal"}
    }


@pytest.fixture
def snowflake_source_config_with_sql_file_and_invalid_quoting(tmp_path, sql_query):

    query_path = tmp_path / "sql_query.sql"
    query_path.write_text(sql_query)

    return {
        "source": {"query": query_path.as_posix(), "delimiter": "|", "quoting_option": "bad_name"}
    }


@pytest.fixture
def snowflake_target_config_with_sql_file_and_invalid_format(tmp_path, sql_query):

    query_path = tmp_path / "sql_query.sql"
    query_path.write_text(sql_query)

    return {
        "target": [
            {
                "schema": "schema",
                "table_name": "table_name",
                "format": "format",
                "format_options": "format_options",
                "schema_file": "schema_file",
            }
        ]
    }


@pytest.fixture
def snowflake_target_config():
    return {
        "target": [
            {
                "schema": "schema",
                "table_name": "table_name",
                "format": "csv",
                "format_options": "format_options",
                "schema_file": "schema_file",
            }
        ]
    }


def test_snowflake_config_read_sql_file(snowflake_source_config_with_sql_file, sql_query):
    snowflake_config_with_sql_file = SnowflakeConfig(
        name="name", config=snowflake_source_config_with_sql_file, endpoint_type="source"
    )

    assert snowflake_config_with_sql_file.query == sql_query


def test_snowflake_source(snowflake_source_config_with_raw_sql, sql_query):
    snowflake_config = SnowflakeConfig(
        name="name", config=snowflake_source_config_with_raw_sql, endpoint_type="source"
    )

    assert snowflake_config.name == "name"
    assert snowflake_config._type == "source"

    assert snowflake_config.query == sql_query
    assert snowflake_config.delimiter == "|"


def test_snowflake_target(snowflake_target_config):
    snowflake_config = SnowflakeConfig(
        name="name", config=snowflake_target_config, endpoint_type="target"
    )

    assert snowflake_config.name == "name"
    assert snowflake_config._type == "target"

    assert snowflake_config.get_targets()[0]["schema"] == "schema"
    assert snowflake_config.get_targets()[0]["format"] == "csv"
    assert snowflake_config.get_targets()[0]["format_options"] == "format_options"
    assert snowflake_config.get_targets()[0]["table_name"] == "table_name"

    assert snowflake_config.get_targets()[0]["schema_file"] == "schema_file"


def test_snowflake_config_invalid_type_raises_error(snowflake_source_config_with_raw_sql):
    with pytest.raises(ValueError, match=r"Got endpoint_type .*"):
        SnowflakeConfig(
            name="name",
            config=snowflake_source_config_with_raw_sql,
            endpoint_type="neither-source-nor-target",
        )


def test_snowflake_target_missing_config_parameters(snowflake_target_config_missing_required_field):
    with pytest.raises(ValueError, match="not in all configuration for target*"):
        SnowflakeConfig(
            name="name",
            config=snowflake_target_config_missing_required_field,
            endpoint_type="target",
        )


def test_snowflake_source_invalid_quoting_option(
    snowflake_source_config_with_sql_file_and_invalid_quoting,
):
    with pytest.raises(ValueError, match="must be a value of"):
        SnowflakeConfig(
            name="name",
            config=snowflake_source_config_with_sql_file_and_invalid_quoting,
            endpoint_type="source",
        )


def test_snowflake_quoting_option(snowflake_source_config_with_sql_file):
    config = SnowflakeConfig(
        name="test", config=snowflake_source_config_with_sql_file, endpoint_type="source"
    )
    assert config.quoting_option == csv.QUOTE_MINIMAL


def test_snowflake_source_invalid_file_format_for_target(
    snowflake_target_config_with_sql_file_and_invalid_format,
):
    with pytest.raises(ValueError, match="must be a value of"):
        SnowflakeConfig(
            name="name",
            config=snowflake_target_config_with_sql_file_and_invalid_format,
            endpoint_type="target",
        )


def test_snowflake_source_config_with_missing_field(
    snowflake_source_config_with_missing_required_field,
):
    with pytest.raises(ValueError) as exception:
        SnowflakeConfig(
            name="name",
            config=snowflake_source_config_with_missing_required_field,
            endpoint_type="source",
        )

    assert "'delimiter' must exist in the configuration for Snowflake used as source" == str(
        exception.value
    )
