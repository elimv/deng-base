import os
import pathlib
import pytest
import pytest_lazyfixture
import sqlparse
from unittest.mock import Mock

import dengbase
from dengbase.ingestion.handler.json_handler import JsonHandler
from dengbase.sonder_snowflake import SonderSnowflake

file_abs_dir = pathlib.Path(__file__).parent.absolute()


def test_create_db_columns_complex_with_preconfig(
    json_handler_using_complex_json_data_with_specified_preconfig,
):

    json_handler_using_complex_json_data_with_specified_preconfig.infer_schema(
        "config/complex_schema_file.json"
    )
    ret_cols = json_handler_using_complex_json_data_with_specified_preconfig.create_db_columns()

    assert ret_cols == [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["CUSTOM_FIELDS_ORGANIZATION", "STRING"],
        ["CUSTOM_FIELDS_PROBABILITY", "STRING"],
        ["PERSISTENT_MESSAGE_MESSAGE", "STRING"],
        ["PERSISTENT_MESSAGE_TITLE", "STRING"],
    ]


def test_create_db_columns_complex_wo_preconfig(
    json_handler_using_complex_json_from_crawler,
):

    json_handler_using_complex_json_from_crawler.infer_schema("s3://testbucket/key")
    ret_cols = json_handler_using_complex_json_from_crawler.create_db_columns()

    assert ret_cols == [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["CUSTOM_FIELDS__ORGANIZATION", "STRING"],
        ["CUSTOM_FIELDS__PROBABILITY", "STRING"],
        ["CUSTOM_FIELDS__COMPLEX__TEST_FIELD2__DATE", "STRING"],
        ["CUSTOM_FIELDS__COMPLEX__TEST_FIELD2__ID", "BIGINT"],
        ["CUSTOM_FIELDS__COMPLEX__TEST_FIELD2__NAME", "STRING"],
        ["CUSTOM_FIELDS__COMPLEX__TEST_FIELD1", "STRING"],
        ["PERSISTENT_MESSAGE__MESSAGE", "STRING"],
        ["PERSISTENT_MESSAGE__TITLE", "STRING"],
    ]


def test_infer_schema_using_create_db_columns_simple_wo_preconfig(
    json_handler_using_non_nested_json_crawl_results,
):

    with pytest.raises(ValueError) as exception_info:
        json_handler_using_non_nested_json_crawl_results.create_db_columns()
        assert "Json data schema does not exist for data" in str(exception_info.value)

    json_handler_using_non_nested_json_crawl_results.infer_schema("s3://test_bucket/test_key")
    ret_cols = json_handler_using_non_nested_json_crawl_results.create_db_columns()

    assert ret_cols == [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["COMPANY__ID", "BIGINT"],
        ["COMPANY__NAME", "STRING"],
        ["DISPLAY_NAME", "STRING"],
        ["ID", "BIGINT"],
        ["NAME", "STRING"],
        ["PARAM_COMPANY_ID", "BIGINT"],
    ]


def test_create_db_columns_simple_with_preconfig(
    json_handler_using_specified_preconfig_schema,
):

    json_handler_using_specified_preconfig_schema.infer_schema("s3://bucket/key")
    ret_cols = json_handler_using_specified_preconfig_schema.create_db_columns()

    assert ret_cols == [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["COL_TO_BE_ADDED", "BIGINT"],
        ["COMPANY_ID", "BIGINT"],
        ["COMPANY_NAME", "STRING"],
        ["DISPLAY_NAME", "STRING"],
        ["ID", "BIGINT"],
        ["NAME", "STRING"],
        ["PARAM_COMPANY_ID", "BIGINT"],
    ]


def test_create_db_columns_nested_wo_preconfig(
    json_handler_using_nested_complex_json_from_crawler,
):

    json_handler_using_nested_complex_json_from_crawler.infer_schema("s3://testbucket/key")
    ret_cols = json_handler_using_nested_complex_json_from_crawler.create_db_columns()

    assert ret_cols == [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["PARAM_PROJECT_ID", "STRING"],
        ["PROJECT_DATES__DATE", "STRING"],
        ["PROJECT_DATES__ID", "BIGINT"],
        ["PROJECT_DATES__NAME", "STRING"],
        ["SCHEDULE_DATES__FINISH_VARIANCE", "STRING"],
        ["SCHEDULE_DATES__PERCENTAGE_COMPLETE", "INT"],
        ["SCHEDULE_DATES__SUBSTANTIAL_COMPLETION_DATE", "STRING"],
    ]


def test_create_db_columns_nested_with_preconfig(
    json_handler_using_preconfig_schema_with_nested_json,
):

    json_handler_using_preconfig_schema_with_nested_json.infer_schema("s3://testbucket/key")
    ret_cols = json_handler_using_preconfig_schema_with_nested_json.create_db_columns()

    assert ret_cols == [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["PROJECT_DATES__DATE", "STRING"],
        ["PROJECT_DATES__ID", "BIGINT"],
        ["PROJECT_DATES__NAME", "STRING"],
        ["SCHEDULE_DATES__FINISH_VARIANCE", "STRING"],
        ["SCHEDULE_DATES__PERCENTAGE_COMPLETE", "INT"],
        ["SCHEDULE_DATES_SUBSTANTIAL_COMPLETION_DATE", "STRING"],
    ]


def test_get_column_renamed_simple(json_handler_using_specified_preconfig_schema):

    json_handler_using_specified_preconfig_schema.infer_schema("s3://bucket/key")
    assert (
        json_handler_using_specified_preconfig_schema.renamed_column[0]["old_col"]
        == "company__name"
    )


def test_create_db_columns(json_handler_using_specified_preconfig_schema):

    json_handler_using_specified_preconfig_schema.infer_schema("s3://bucket/key")
    actual = json_handler_using_specified_preconfig_schema.create_db_columns()

    expected = [
        ["ingestion_timestamp", "datetime"],
        ["ingest_date", "date"],
        ["file_name", "string"],
        ["COL_TO_BE_ADDED", "BIGINT"],
        ["COMPANY_ID", "BIGINT"],
        ["COMPANY_NAME", "STRING"],
        ["DISPLAY_NAME", "STRING"],
        ["ID", "BIGINT"],
        ["NAME", "STRING"],
        ["PARAM_COMPANY_ID", "BIGINT"],
    ]

    assert expected == actual


def test_json_handler(time_now, json_snowflake_target_config):

    s3hook = Mock()
    jsonHandler = JsonHandler(
        s3hook,
        "test_item",
        os.path.join(file_abs_dir, "config/csv_schema_file.json"),
        time_now,
        json_snowflake_target_config,
    )

    assert jsonHandler is not None


@pytest.mark.parametrize(
    "table_column_def",
    [
        pytest_lazyfixture.lazy_fixture("table_column_def_for_json_data_column_to_be_renamed"),
        pytest_lazyfixture.lazy_fixture("table_column_def_for_json_data_column_already_renamed"),
    ],
)
def test_create_and_modify_and_add_columns_to_table(
    json_handler_using_specified_preconfig_schema, table_column_def, mocker
):
    # todo: complete the docstring
    """Test json handler when user supplies a schema file, under various table column conditions

    When json handler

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
    json_handler_using_specified_preconfig_schema.infer_schema("s3://bucket/test/working/testdata")
    columns = json_handler_using_specified_preconfig_schema.create_db_columns()
    table_schema = {
        "database": "test_db",
        "schema": "test_schema",
        "tablename": "import_table",
        "columns": columns,
    }
    json_handler_using_specified_preconfig_schema.create_table(table_schema, snowflake)

    with pytest.raises(ValueError) as exception_info:
        json_handler_using_specified_preconfig_schema.rename_columns(table_schema, snowflake)

    assert "Unable to rename column from" in str(exception_info.value)

    json_handler_using_specified_preconfig_schema.match_table_schema_with_data(
        table_schema, snowflake
    )

    actual_create = sqlparse.format(sql_statements[0], reindent=True, keyword_case="upper")
    actual_truncate = sqlparse.format(sql_statements[1], reindent=True, keyword_case="upper")
    actual_alter = sqlparse.format(sql_statements[3], reindent=True, keyword_case="upper")

    assert actual_create == sqlparse.format(
        """
                create table if not exists
                test_db.test_schema_staging.raw_import_table (
                    src variant, file_name string
                )""",
        reindent=True,
        keyword_case="upper",
    )

    assert actual_truncate == sqlparse.format(
        """
        truncate table test_db.test_schema_staging.raw_import_table
        """,
        reindent=True,
        keyword_case="upper",
    )

    if "COMPANY_NAME" not in table_column_def.COLUMN_NAME.values:
        assert actual_alter == sqlparse.format(
            """alter table test_db.test_schema.import_table rename column
            COMPANY__NAME to COMPANY_NAME""",
            reindent=True,
            keyword_case="upper",
        )
    else:
        assert actual_alter == sqlparse.format(
            """alter table test_db.test_schema.import_table add column COL_TO_BE_ADDED BIGINT""",
            reindent=True,
            keyword_case="upper",
        )


def test_copy_data(json_handler_using_non_nested_json_crawl_results, mocker):

    sql_statements = []

    def execute(param1, sql: str):
        sql_statements.append(sql)

    snowflake = SonderSnowflake()

    mocker.patch("dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute", execute)

    with pytest.raises(ValueError) as exception_info:
        json_handler_using_non_nested_json_crawl_results.create_db_columns()

    assert "Json data schema does not exist" in str(exception_info.value)

    json_handler_using_non_nested_json_crawl_results.infer_schema(
        "s3://bucket/test/working/testdata"
    )
    json_handler_using_non_nested_json_crawl_results.create_db_columns()

    (
        actual_table_cols,
        actual_data_cols,
        _,
    ) = json_handler_using_non_nested_json_crawl_results.create_sql_select_and_clauses()

    assert actual_table_cols == [
        "COMPANY__ID",
        "COMPANY__NAME",
        "DISPLAY_NAME",
        "ID",
        "NAME",
        "PARAM_COMPANY_ID",
    ]
    assert actual_data_cols == [
        'src:"company":"id"',
        'src:"company":"name"',
        'src:"display_name"',
        'src:"id"',
        'src:"name"',
        'src:"param_company_id"',
    ]
    json_handler_using_non_nested_json_crawl_results.copy_data(
        "stage", snowflake, {"EMPTY_FIELD_AS_NULL": True, "SKIP_HEADER": 1}, "test_db.test_schema"
    )

    actual_copy = sqlparse.format(sql_statements[1], reindent=True, keyword_case="upper")
    expected_copy = sqlparse.format(
        """insert into test_db.test_schema.import_table (ingestion_timestamp, ingest_date,file_name,
        COMPANY__ID, COMPANY__NAME, DISPLAY_NAME, ID, NAME, PARAM_COMPANY_ID )
        select '2021-03-04 00:00:00', split_part(file_name, '/', -3), file_name,
         src:"company":"id", src:"company":"name", src:"display_name", src:"id", src:"name",
         src:"param_company_id" from test_db.test_schema_staging.raw_import_table
        """,
        reindent=True,
        keyword_case="upper",
    )

    assert actual_copy == expected_copy
