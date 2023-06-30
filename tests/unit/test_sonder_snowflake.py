import pandas as pd
import pathlib
import pytest

from dengbase.sonder_snowflake import SonderSnowflake

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def table_data_df():
    df = pd.DataFrame(columns=["name", "age"], data=[["Alice", 5], ["Bob", 7], ["Charlie", 8]])
    return df


@pytest.fixture
def snowfake_prepared_for_insert_from_df(snowfake):
    snowfake.allow_query_to_be_executed_multiple_times = True
    snowfake.allow_non_registered_queries = True
    cursor_description = [
        ("name", 2, None, 16777216, None, None, True),
        ("type", 2, None, 16777216, None, None, True),
        ("kind", 2, None, 16777216, None, None, True),
        ("null?", 2, None, 16777216, None, None, True),
        ("default", 2, None, 16777216, None, None, True),
        ("primary key", 2, None, 16777216, None, None, True),
        ("unique key", 2, None, 16777216, None, None, True),
        ("check", 2, None, 16777216, None, None, True),
        ("expression", 2, None, 16777216, None, None, True),
        ("comment", 2, None, 16777216, None, None, True),
        ("policy name", 2, None, 16777216, None, None, True),
    ]
    snowfake.register_query_from_csv(
        'DESC TABLE /* sqlalchemy:_has_object */ schema."table"',
        path=str(RESOURCES_DIRECTORY / "sonder_snowflake" / "table_description.csv"),
        cursor_description=cursor_description,
    )
    dataframe = pd.DataFrame(
        columns=["current_database", "current_schema"], data=[["test_db", "test_schema"]]
    )
    snowfake.register_query_from_dataframe(
        "select current_database(), current_schema();",
        dataframe=dataframe,
        cursor_description=[
            ("CURRENT_DATABASE()", 2, None, 16777216, None, None, True),
            ("CURRENT_SCHEMA()", 2, None, 16777216, None, None, True),
        ],
    )

    return snowfake


def test_ret_query_returns_rows_as_dictionaries(snowfake, table_data_df):
    query = "SELECT * FROM people"
    snowfake.register_query_from_dataframe(query=query, dataframe=table_data_df)

    sonder_snowflake = SonderSnowflake()

    rows = sonder_snowflake.ret_query(sql=query)

    assert rows == table_data_df.to_dict(orient="records")


def test_ret_query_returns_rows_as_dictionaries_with_lowercase_column_names(
    snowfake, table_data_df
):
    query = "SELECT * FROM people"

    upper_case_columns = {col: col.upper() for col in table_data_df.columns}
    renamed_table_data_df = table_data_df.rename(columns=upper_case_columns)
    snowfake.register_query_from_dataframe(query=query, dataframe=renamed_table_data_df)

    sonder_snowflake = SonderSnowflake()

    rows = sonder_snowflake.ret_query(sql=query, column_name_tolower=True)

    assert rows == table_data_df.to_dict(orient="records")


def test_ret_query_accepts_query_params(snowfake, table_data_df):
    query = "SELECT * FROM people WHERE age > ?"
    snowfake.register_query_from_dataframe(query=query, dataframe=table_data_df, params=(3,))

    sonder_snowflake = SonderSnowflake()

    rows = sonder_snowflake.ret_query(sql=query, params=(3,))

    assert rows == table_data_df.to_dict(orient="records")


def test_insert_from_df(snowfake_prepared_for_insert_from_df, table_data_df):
    snowfake = snowfake_prepared_for_insert_from_df
    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
    )

    table_schema = {"database": "db", "schema": "schema", "tablename": "table"}
    sonder_snowflake.insert_from_df(table_data_df, schema=table_schema, if_exists="append")

    inserts = [
        (query, params)
        for (query, params) in snowfake.queries_executed
        if query.startswith('INSERT INTO schema."table"')
    ]
    assert len(inserts) == len(table_data_df)
    inserted_data = pd.DataFrame(params for (query, params) in inserts)
    pd.testing.assert_frame_equal(inserted_data, table_data_df)

    # `SonderSnowflake` objects connect to the database lazily, the connection is only made
    # when first executing a query, so we only expect a single connection here
    # (from pd.DataFrame.to_sql in the `insert_from_df` method)
    assert len(snowfake.connection_parameters) == 1
    args, kwargs = snowfake.connection_parameters[0]
    assert kwargs["database"] == "database"


def test_insert_from_df_can_override_database(snowfake_prepared_for_insert_from_df, table_data_df):
    snowfake = snowfake_prepared_for_insert_from_df
    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
    )

    table_schema = {"database": "db", "schema": "schema", "tablename": "table"}
    sonder_snowflake.insert_from_df(
        table_data_df, schema=table_schema, if_exists="append", override_database=True
    )

    # `SonderSnowflake` objects connect to the database lazily, the connection is only made
    # when first executing a query, so we only expect a single connection here
    # (from pd.DataFrame.to_sql in the `insert_from_df` method)
    args, kwargs = snowfake.connection_parameters[0]
    assert kwargs["database"] == "db"


def test_insert_from_df_can_insert_many_in_single_query(
    snowfake_prepared_for_insert_from_df, table_data_df
):
    snowfake = snowfake_prepared_for_insert_from_df
    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
    )

    table_schema = {"database": "db", "schema": "schema", "tablename": "table"}
    sonder_snowflake.insert_from_df(
        table_data_df, schema=table_schema, if_exists="append", method="multi"
    )

    inserts = [
        (query, params)
        for (query, params) in snowfake.queries_executed
        if query.startswith('INSERT INTO schema."table"')
    ]
    assert len(inserts) == 1
    params = inserts[0][1]
    data = {"name": [], "age": []}
    for key in sorted(params):
        if key.startswith("name"):
            data["name"].append(params[key])
        elif key.startswith("age"):
            data["age"].append(params[key])

    inserted_data = pd.DataFrame(data)
    pd.testing.assert_frame_equal(inserted_data, table_data_df)


def test_insert_from_df_engine_is_disposed_even_if_query_fails(snowfake, table_data_df, mocker):
    mocked_dispose = mocker.patch("sqlalchemy.engine.Engine.dispose")
    mocker.patch("pandas.DataFrame.to_sql", side_effect=Exception("to_sql failure is being tested"))

    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
    )

    table_schema = {"database": "db", "schema": "schema", "tablename": "table"}
    with pytest.raises(Exception, match=r"to_sql failure is being tested"):
        sonder_snowflake.insert_from_df(
            table_data_df, schema=table_schema, if_exists="append", method="multi"
        )

    mocked_dispose.assert_called_once()


def test_snowflake_connection_has_query_tag(mocker):
    mocked_connect = mocker.patch("snowflake.connector.connect")

    query_tag = "test_query_tag"
    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
        query_tag=query_tag,
    )

    # Access the `ctx` property to trigger the connection being made
    _ = sonder_snowflake.ctx

    (args, kwargs) = mocked_connect.call_args
    assert kwargs["session_parameters"]["QUERY_TAG"] == query_tag


def test_snowflake_query_tag_can_be_set_with_environment_variable(mocker, monkeypatch):
    query_tag = "test_query_tag_from_envvar"
    monkeypatch.setenv("DENGBASE__SNOWFLAKE_QUERY_TAG", query_tag)
    mocked_connect = mocker.patch("snowflake.connector.connect")

    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
    )

    # Access the `ctx` property to trigger the connection being made
    _ = sonder_snowflake.ctx

    (args, kwargs) = mocked_connect.call_args
    assert kwargs["session_parameters"]["QUERY_TAG"] == query_tag


def test_snowflake_query_tag_provided_as_arg_will_override_environment_variable(
    mocker, monkeypatch
):
    envvar_query_tag = "test_query_tag_from_envvar"
    monkeypatch.setenv("DENGBASE__SNOWFLAKE_QUERY_TAG", envvar_query_tag)
    mocked_connect = mocker.patch("snowflake.connector.connect")

    query_tag = "test_query_tag_from_arg"
    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
        query_tag=query_tag,
    )

    # Access the `ctx` property to trigger the connection being made
    _ = sonder_snowflake.ctx

    (args, kwargs) = mocked_connect.call_args
    assert kwargs["session_parameters"]["QUERY_TAG"] == query_tag


def test_snowflake_connection_defaults_to_no_query_tag(mocker, monkeypatch):
    monkeypatch.delenv("DENGBASE__SNOWFLAKE_QUERY_TAG", raising=False)

    mocked_connect = mocker.patch("snowflake.connector.connect")

    sonder_snowflake = SonderSnowflake(
        user="user",
        warehouse="warehouse",
        database="database",
        password="password",
        account="account",
        role="role",
    )

    # Access the `ctx` property to trigger the connection being made
    _ = sonder_snowflake.ctx

    (args, kwargs) = mocked_connect.call_args
    assert "QUERY_TAG" not in kwargs.get("session_parameters", {})
