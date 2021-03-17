import os
import pathlib
import pytest
import re
import sqlparse
import textwrap

import dengbase.ingestion.gsheet_endpoint
import dengbase.ingestion.s3_endpoint
import dengbase.ingestion.snowflake_endpoint
from dengbase.ingestion.pipeline import Pipeline

file_abs_dir = pathlib.Path(__file__).parent.absolute()


@pytest.fixture
def prepare(mocker, monkeypatch):

    monkeypatch.setenv("SNOWFLAKE_USER", "test-snowflake-user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "test-snowflake-password")
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "test-snowflake-account")

    mocker.patch("dengbase.ingestion.gsheet_endpoint.GsheetEndPoint.set_up")
    mocker.patch.object(
        dengbase.ingestion.gsheet_endpoint.GsheetEndPoint,
        "_load_sheet",
        return_value=os.path.join(file_abs_dir, "../data/math_test_result.csv"),
    )


@pytest.fixture
def prepare_nonmatching_schema(prepare, mocker, mocked_glue_crawler_response):
    mocker.patch(
        "dengbase.ingestion.handler.csv_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_simple_csv_crawl_result_extra_column,
    )


def test_gsheet_to_snowflake_pipeline_with_schema(
    mocker,
    s3_connection,
    prepare_nonmatching_schema,
    mocked_glue_crawler_response,
    table_column_def_column_to_be_renamed,
):

    sql_statements = []

    def execute(param1, sql: str):

        sql_statements.append(sql)

    mocker.patch("dengbase.ingestion.snowflake_endpoint.SonderSnowflake.execute", execute)

    mocker.patch.object(
        dengbase.ingestion.handler.base_handler.SonderSnowflake,
        "query_to_df",
        return_value=table_column_def_column_to_be_renamed,
    )

    env = "dev"

    config_dir = os.path.join(file_abs_dir, "../config/gsheet")
    pipeline = Pipeline(config_dir)
    pipeline.run(env)

    actual_create = sqlparse.format(
        re.sub(
            r"working/math_test_result_[a-z0-9-]*'", "working/math_test_result'", sql_statements[0]
        ),
        keyword_case="upper",
    )
    expected_create = sqlparse.format(
        textwrap.dedent(
            """
        create or replace Temporary stage  dwh_dev.gsheet.math_test_result_stage
        url = 's3://sonder-datalake-prod/gsheet/working/math_test_result'
        credentials=(aws_key_id='foobar_key' aws_secret_key='foobar_secret',
        aws_token='test-token')
        file_format = ( type = csv, EMPTY_FIELD_AS_NULL = True,SKIP_HEADER = 1)"""
        ),
        keyword_case="upper",
    )

    assert actual_create == expected_create
