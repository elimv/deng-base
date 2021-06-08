import pandas as pd
import pathlib
import pytest

from dengbase.sonder_snowflake import SonderSnowflake

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def table_data_df():
    df = pd.DataFrame(columns=["name", "age"], data=[["Alice", 5], ["Bob", 7], ["Charlie", 8]])
    return df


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
