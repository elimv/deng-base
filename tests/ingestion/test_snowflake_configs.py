import pytest

from dengbase.ingestion.snowflake_endpoint import SnowflakeConfig

SQL_QUERY = "select column from table"


@pytest.fixture
def snowflake_source_config_with_raw_sql():
    return {"source": {"query": SQL_QUERY, "delimiter": "|"}}


@pytest.fixture
def snowflake_source_config_with_sql_file(tmp_path):

    query_path = tmp_path / "sql_query.sql"
    query_path.write_text(SQL_QUERY)

    return {"source": {"query": query_path.as_posix(), "delimiter": "|"}}


@pytest.fixture
def snowflake_target_config():
    return {
        "target": {
            "schema": "schema",
            "table_name": "table_name",
            "format": "format",
            "format_options": "format_options",
            "schema_file": "schema_file",
        }
    }


def test_snowflake_config_read_sql_file(
    snowflake_source_config_with_raw_sql,
    snowflake_source_config_with_sql_file,
):
    snowflake_config_with_raw_sql = SnowflakeConfig(
        name="name", config=snowflake_source_config_with_raw_sql, endpoint_type="source"
    )

    snowflake_config_with_sql_file = SnowflakeConfig(
        name="name", config=snowflake_source_config_with_sql_file, endpoint_type="source"
    )

    assert snowflake_config_with_raw_sql.query == snowflake_config_with_sql_file.query
    assert snowflake_config_with_sql_file._properties["query"].endswith(".sql")


def test_snowflake_source(snowflake_source_config_with_raw_sql):
    snowflake_config = SnowflakeConfig(
        name="name", config=snowflake_source_config_with_raw_sql, endpoint_type="source"
    )

    assert snowflake_config.name == "name"
    assert snowflake_config._type == "source"

    assert snowflake_config.query == SQL_QUERY
    assert snowflake_config.delimiter == "|"

    with pytest.raises(KeyError):
        snowflake_config.schema
        snowflake_config.format
        snowflake_config.format_options
        snowflake_config.table_name

    assert snowflake_config.schema_file is None


def test_snowflake_target(snowflake_target_config):
    snowflake_config = SnowflakeConfig(
        name="name", config=snowflake_target_config, endpoint_type="target"
    )

    assert snowflake_config.name == "name"
    assert snowflake_config._type == "target"

    assert snowflake_config.schema == "schema"
    assert snowflake_config.format == "format"
    assert snowflake_config.format_options == "format_options"
    assert snowflake_config.table_name == "table_name"

    assert snowflake_config.schema_file == "schema_file"

    assert snowflake_config.delimiter is None

    with pytest.raises(KeyError):
        snowflake_config.query


def test_snowflake_config_invalid_type_raises_error(snowflake_source_config_with_raw_sql):
    with pytest.raises(ValueError):
        SnowflakeConfig(
            name="name",
            config=snowflake_source_config_with_raw_sql,
            endpoint_type="neither-source-nor-target",
        )


def test_snowflake_target_missing_config_parameters(snowflake_source_config_with_raw_sql):
    with pytest.raises(ValueError):
        SnowflakeConfig(
            name="name", config=snowflake_source_config_with_raw_sql, endpoint_type="target"
        )
