import os
import pathlib
import pytest
import pytest_lazyfixture
import sqlparse
from unittest.mock import Mock

import dengbase
from dengbase.ingestion.handler.csv_handler import CsvHandler
from dengbase.sonder_snowflake import SonderSnowflake

file_abs_dir = pathlib.Path(__file__).parent.absolute()


def test_infer_schema(csv_handler_using_crawl_results):

    csv_handler_using_crawl_results.infer_schema("s3://bucket/test/working/testdata")
    assert csv_handler_using_crawl_results.schema["Fixed_2"]["column_name"] == "Fixed_2"


def test_infer_schema_with_specified_schema_configuration(csv_hanlder_using_specified_preconfig):
    csv_hanlder_using_specified_preconfig.infer_schema("s3://bucket/test/working/testdata")
    assert csv_hanlder_using_specified_preconfig.schema["Fixed_2"]["column_name"] == "Fixed_2"


@pytest.mark.parametrize(
    "table_column_def",
    [
        pytest_lazyfixture.lazy_fixture("table_column_def_column_to_be_renamed"),
        pytest_lazyfixture.lazy_fixture("table_column_def_column_already_renamed"),
    ],
)
def test_create_and_modify_and_add_columns_to_table(
    csv_hanlder_using_specified_preconfig, table_column_def, mocker
):
    # todo: complete the docstring
    """Test csv handler when user supplies a schema file, under various table column conditions

    When csv handler

    """

    sql_statements = []

    def execute(param1, sql: str):
        sql_statements.append(sql)

    snowflake = SonderSnowflake()

    mocker.patch("dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute", execute)

    mocker.patch.object(
        dengbase.ingestion.handler.base_handler.SonderSnowflake,
        "query_to_df",
        return_value=table_column_def,
    )

    # if infer_schema:
    csv_hanlder_using_specified_preconfig.infer_schema("s3://bucket/test/working/testdata")
    columns = csv_hanlder_using_specified_preconfig.create_db_columns()
    table_schema = {
        "database": "test_db",
        "schema": "test_schema",
        "tablename": "import_table",
        "columns": columns,
    }
    csv_hanlder_using_specified_preconfig.create_table(table_schema, snowflake)

    # csv_hanlder_using_specified_preconfig.rename_columns(table_schema, snowflake)

    with pytest.raises(ValueError) as exception_info:
        csv_hanlder_using_specified_preconfig.rename_columns(table_schema, snowflake)

    assert "Unable to rename column from" in str(exception_info.value)

    csv_hanlder_using_specified_preconfig.match_table_schema_with_data(table_schema, snowflake)

    actual_create = sqlparse.format(sql_statements[0], reindent=True, keyword_case="upper")
    actual_alter = sqlparse.format(sql_statements[1], reindent=True, keyword_case="upper")

    assert actual_create == sqlparse.format(
        """
                create table if not exists
                test_db.test_schema.import_table (
                    ingestion_timestamp datetime,
                    ingest_date date,
                    file_name string,
                    FIXED_1 INTEGER,
                    FIXED_2 STRING,
                    COL_TO_BE_ADDED INTEGER,
                    COL_RENAMED STRING
                )""",
        reindent=True,
        keyword_case="upper",
    )

    if "COL_RENAMED" not in table_column_def.COLUMN_NAME.values:
        assert actual_alter == sqlparse.format(
            """alter table test_db.test_schema.import_table rename
            column COL_TO_BE_RENAMED to COL_RENAMED""",
            reindent=True,
            keyword_case="upper",
        )
    else:
        assert actual_alter == sqlparse.format(
            """alter table test_db.test_schema.import_table add column COL_TO_BE_ADDED  INTEGER""",
            reindent=True,
            keyword_case="upper",
        )


@pytest.mark.parametrize(
    "table_column_def",
    [
        pytest_lazyfixture.lazy_fixture("table_column_def_column_to_be_renamed"),
        pytest_lazyfixture.lazy_fixture("table_column_def_column_already_renamed"),
    ],
)
def test_create_and_modify_table(csv_handler_using_crawl_results, table_column_def, mocker):

    sql_statements = []

    def execute(param1, sql: str):
        sql_statements.append(sql)

    snowflake = SonderSnowflake()

    mocker.patch("dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute", execute)

    mocker.patch.object(
        dengbase.ingestion.handler.base_handler.SonderSnowflake,
        "query_to_df",
        return_value=table_column_def,
    )

    # csv_handler_using_crawl_results.create_db_columns()

    with pytest.raises(ValueError) as exception_info:
        csv_handler_using_crawl_results.create_db_columns()

    assert "csv data schema does not exist" in str(exception_info.value)

    csv_handler_using_crawl_results.infer_schema("s3://bucket/test/working/testdata")
    columns = csv_handler_using_crawl_results.create_db_columns()

    table_schema = {
        "database": "test_db",
        "schema": "test_schema",
        "tablename": "import_table",
        "columns": columns,
    }

    csv_handler_using_crawl_results.create_table(table_schema, snowflake)
    csv_handler_using_crawl_results.rename_columns(table_schema, snowflake)
    csv_handler_using_crawl_results.match_table_schema_with_data(table_schema, snowflake)

    actual_create = sqlparse.format(sql_statements[0], reindent=True, keyword_case="upper")
    actual_alter = sqlparse.format(sql_statements[1], reindent=True, keyword_case="upper")

    assert actual_create == sqlparse.format(
        """
                create table if not exists
                test_db.test_schema.import_table (
                    ingestion_timestamp datetime,
                    ingest_date date,
                    file_name string,
                    FIXED_1 INTEGER,
                    FIXED_2 STRING,
                    COL_TO_BE_ADDED INTEGER
                )""",
        reindent=True,
        keyword_case="upper",
    )

    assert actual_alter == sqlparse.format(
        """alter table test_db.test_schema.import_table  add column COL_TO_BE_ADDED INTEGER""",
        reindent=True,
        keyword_case="upper",
    )


def test_create_sql_select_and_clauses(csv_handler_using_crawl_results):

    csv_handler_using_crawl_results.infer_schema("s3://bucket/test/working/testdata")
    csv_handler_using_crawl_results.create_db_columns()

    (
        actual_table_cols,
        actual_data_cols,
    ) = csv_handler_using_crawl_results.create_sql_select_and_clauses()

    assert actual_table_cols == ["FIXED_1", "FIXED_2", "COL_TO_BE_ADDED"]
    assert actual_data_cols == ["$1", "$2", "$3"]


def test_copy_data(csv_handler_using_crawl_results, mocker):

    sql_statements = []

    def execute(param1, sql: str):
        sql_statements.append(sql)

    snowflake = SonderSnowflake()

    mocker.patch("dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute", execute)

    csv_handler_using_crawl_results.infer_schema("s3://bucket/test/working/testdata")
    csv_handler_using_crawl_results.create_db_columns()

    (
        actual_table_cols,
        actual_data_cols,
    ) = csv_handler_using_crawl_results.create_sql_select_and_clauses()

    assert actual_table_cols == ["FIXED_1", "FIXED_2", "COL_TO_BE_ADDED"]
    assert actual_data_cols == ["$1", "$2", "$3"]
    csv_handler_using_crawl_results.copy_data(
        "stage", snowflake, {"EMPTY_FIELD_AS_NULL": True, "SKIP_HEADER": 1}, "test_db.test_schema"
    )

    actual_copy = sqlparse.format(sql_statements[0], reindent=True, keyword_case="upper")
    assert actual_copy == sqlparse.format(
        """
        Copy into test_db.test_schema.import_table (ingestion_timestamp, ingest_date, file_name,
         FIXED_1, FIXED_2, COL_TO_BE_ADDED)  from ( select '2021-03-04 00:00:00',
         split_part(metadata$filename, '/', -3), metadata$filename, $1, $2, $3 from @stage )
         pattern = '.*[.]csv'
         file_format = ( type = csv, EMPTY_FIELD_AS_NULL = True, SKIP_HEADER = 1)
        """,
        reindent=True,
        keyword_case="upper",
    )


def test_csv_handler(time_now, csv_snowflake_target_config):

    s3hook = Mock()
    csvhandler = CsvHandler(
        s3hook,
        "test_item",
        os.path.join(file_abs_dir, "config/csv_schema_file.json"),
        time_now,
        csv_snowflake_target_config,
    )

    assert csvhandler.preconfig_schema is not None
