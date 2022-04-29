import boto3
import json
import moto
import os
import pandas as pd
import pathlib
import pytest
from datetime import datetime
from freezegun import freeze_time
from moto import mock_s3
from unittest.mock import Mock

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.handler.csv_handler import CsvHandler
from dengbase.ingestion.handler.excel_handler import ExcelHandler
from dengbase.ingestion.handler.glue_crawler import GlueCrawler
from dengbase.ingestion.handler.json_handler import JsonHandler
from dengbase.ingestion.pipeline import PipelineExecutionAttribute

file_abs_dir = pathlib.Path(__file__).parent.absolute()


@pytest.fixture
@freeze_time("2021-03-04")
def time_now():
    return datetime.now()


class MockGlueResponse:
    def start_crawl(self):
        return "Started crawling ... Done"

    def get_simple_json_crawl_result_with_outer_array(self):
        return [
            {
                "Name": "array",
                "Type": "array<struct<id:bigint,name:string,display_name:string,"
                "company:struct<id:bigint,name:string>,param_company_id:bigint>>",
            }
        ]

    def get_nested_crawl_result(self):
        return [
            {
                "Name": "project_dates",
                "Type": "array<struct<id:bigint,date:string,name:string>>",
            },
            {
                "Name": "schedule_dates",
                "Type": "struct<substantial_completion_date:string,"
                "finish_variance:string,percentage_complete:int>",
            },
            {"Name": "param_project_id", "Type": "string"},
        ]

    def get_complex_nested_crawl_result(self):
        return [
            {
                "Name": "persistent_message",
                "Type": "struct<title:string,message:string>",
            },
            {
                "Name": "custom_fields",
                "Type": "struct<Probability:string,Organization:string,"
                "complex:struct<test_field1:string, "
                "test_field2:array<struct<id:bigint,date:string,name:string>>>>",
            },
        ]

    def get_simple_csv_crawl_result(self):
        return [
            {"Name": "Fixed_1", "Type": "bigint"},
            {"Name": "Fixed_2", "Type": "string"},
            {"Name": "Col_to_be_added", "Type": "bigint"},
        ]

    def get_simple_csv_crawl_result_extra_column(self):
        return [
            {"Name": "Fixed_1", "Type": "bigint"},
            {"Name": "Fixed_2", "Type": "string"},
            {"Name": "Col_to_be_added", "Type": "bigint"},
            {"Name": "Col_to_be_renamed", "Type": "string"},
        ]


@pytest.fixture
def table_column_def_column_to_be_renamed():
    return pd.DataFrame(
        {
            "COLUMN_NAME": [
                "INGESTION_TIMESTAMP",
                "INGEST_DATE",
                "FILE_NAME",
                "FIXED_1",
                "FIXED_2",
                "COL_TO_BE_RENAMED",
            ]
        }
    )


@pytest.fixture()
def excel_snowflake_target_config():

    return {
        "schema": "dwh.schema",
        "format": "excel",
        "starting_column": 2,
        "ending_column": 7,
        "starting_row": 7,
        "sheet_name": "Forecast Report",
        "table_name": "import_table",
        "format_options": {
            "TRIM_SPACE": True,
            "EMPTY_FIELD_AS_NULL": True,
            "FIELD_OPTIONALLY_ENCLOSED_BY": '"',
            "FIELD_DELIMITER": ",",
            "SKIP_HEADER": 1,
        },
    }


@pytest.fixture()
def csv_snowflake_target_config():
    return {
        "schema": "dwh.schema",
        "format": "csv",
        "table_name": "import_table",
        "format_options": {
            "TRIM_SPACE": True,
            "EMPTY_FIELD_AS_NULL": True,
            "FIELD_OPTIONALLY_ENCLOSED_BY": '"',
            "FIELD_DELIMITER": ",",
            "SKIP_HEADER": 1,
        },
    }


@pytest.fixture()
def json_snowflake_target_config():
    return {
        "schema": "dwh.schema",
        "format": "json",
        "table_name": "import_table",
        "format_options": {"strip_outer_array": True},
    }


@pytest.fixture()
def excel_content_as_dataframe():

    header = [
        "Portfolio",
        "Client Lease ID",
        "System Lease ID",
        "Lease Template",
        "Name",
        "Description",
    ]

    data = [
        [
            f"{base} {ind}"
            for base in [
                "Portfolio",
                "LeaseID",
                "System ID",
                "Real Estate Lease",
                "Name",
                "Description",
            ]
        ]
        for ind in range(1, 7)
    ]

    return pd.DataFrame(data, columns=header)


@pytest.fixture
def table_column_def_column_already_renamed():
    return pd.DataFrame(
        {
            "COLUMN_NAME": [
                "INGESTION_TIMESTAMP",
                "INGEST_DATE",
                "FILE_NAME",
                "FIXED_1",
                "FIXED_2",
                "COL_RENAMED",
            ]
        }
    )


@pytest.fixture
def table_column_def_for_json_data_column_to_be_renamed():
    return pd.DataFrame(
        {
            "COLUMN_NAME": [
                "INGESTION_TIMESTAMP",
                "INGEST_DATE",
                "FILE_NAME",
                "ID",
                "NAME",
                "DISPLAY_NAME",
                "COMPANY__ID",
                "COMPANY__NAME",
                "PARAM_COMPANY_ID",
            ]
        }
    )


@pytest.fixture
def table_column_def_for_json_data_column_already_renamed():
    return pd.DataFrame(
        {
            "COLUMN_NAME": [
                "INGESTION_TIMESTAMP",
                "INGEST_DATE",
                "FILE_NAME",
                "ID",
                "NAME",
                "DISPLAY_NAME",
                "COMPANY_ID",
                "COMPANY_NAME",
                "PARAM_COMPANY_ID",
            ]
        }
    )


@pytest.fixture
def raw_stella_survey_data():

    with open(os.path.join(file_abs_dir, "data/stella_response.json"), "r") as f:
        survey_data = json.load(f)
    return survey_data


@pytest.fixture
def raw_stella_qa_data():
    with open(os.path.join(file_abs_dir, "data/stella_qa.json"), "r") as f:
        qa_data = json.load(f)
    return qa_data


@pytest.fixture
def otainsight_hotels_data():
    with open(os.path.join(file_abs_dir, "data/hotels.json"), "r") as f:
        hotels_data = json.load(f)
    return hotels_data


@pytest.fixture
def otainsight_rates_data():
    with open(os.path.join(file_abs_dir, "data/rates_subscriptoin_id_145157.json"), "r") as f:
        rates_data = json.load(f)
    return rates_data


@pytest.fixture
def mocked_glue_crawler_response(monkeypatch, mocker):
    r = MockGlueResponse()

    mocker.patch("dengbase.ingestion.handler.glue_crawler.Glue")

    mocker.patch("dengbase.ingestion.handler.glue_crawler.GlueCrawler.start_crawl", r.start_crawl)

    return r


@pytest.fixture
def csv_handler_using_crawl_results(
    mocked_glue_crawler_response, mocker, time_now, csv_snowflake_target_config
):
    s3hook = Mock()
    csv_handler = CsvHandler(s3hook, "test_item", None, time_now, csv_snowflake_target_config)

    mocker.patch(
        "dengbase.ingestion.handler.csv_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_simple_csv_crawl_result,
    )

    return csv_handler


@pytest.fixture
@mock_s3
def excel_handler(mocked_glue_crawler_response, mocker, time_now, excel_snowflake_target_config):

    s3hook = S3Hook(
        aws_access_key_id="access-key",
        aws_secret_access_key="secretkey",
        aws_session_token="token",
        region_name="us-sfo1-1",
    )

    excel_handler = ExcelHandler(s3hook, "test_item", None, time_now, excel_snowflake_target_config)

    return excel_handler


@pytest.fixture
def csv_hanlder_using_specified_preconfig(
    mocked_glue_crawler_response, time_now, csv_snowflake_target_config
):

    s3hook = Mock()
    csvHandler = CsvHandler(
        s3hook,
        "test_item",
        os.path.join(file_abs_dir, "config/csv_schema_file.json"),
        time_now,
        csv_snowflake_target_config,
    )
    return csvHandler


@pytest.fixture
def json_handler_using_specified_preconfig_schema(
    mocked_glue_crawler_response, time_now, json_snowflake_target_config
):
    s3hook = Mock()
    jsonHandler = JsonHandler(
        s3hook,
        "test_item",
        os.path.join(file_abs_dir, "config/simple_schema_file.json"),
        time_now,
        json_snowflake_target_config,
    )
    return jsonHandler


@pytest.fixture
def json_handler_using_non_nested_json_crawl_results(
    mocked_glue_crawler_response, mocker, time_now, json_snowflake_target_config
):
    s3hook = Mock()
    jsonHandler = JsonHandler(s3hook, "test_item", None, time_now, json_snowflake_target_config)

    mocker.patch(
        "dengbase.ingestion.handler.json_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_simple_json_crawl_result_with_outer_array,
    )

    return jsonHandler


@pytest.fixture
def json_handler_using_preconfig_schema_with_nested_json(
    mocked_glue_crawler_response, mocker, time_now, json_snowflake_target_config
):
    s3hook = Mock()
    jsonHandler = JsonHandler(
        s3hook,
        "test_item",
        os.path.join(file_abs_dir, "config/nested_schema_file.json"),
        time_now,
        json_snowflake_target_config,
    )

    mocker.patch(
        "dengbase.ingestion.handler.json_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_nested_crawl_result,
    )

    return jsonHandler


@pytest.fixture
def json_handler_using_nested_complex_json_from_crawler(
    mocked_glue_crawler_response, mocker, time_now, json_snowflake_target_config
):
    s3hook = Mock()
    jsonHandler = JsonHandler(s3hook, "test_item", None, time_now, json_snowflake_target_config)

    mocker.patch(
        "dengbase.ingestion.handler.json_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_nested_crawl_result,
    )

    return jsonHandler


@pytest.fixture
def json_handler_using_complex_json_data_with_specified_preconfig(
    mocked_glue_crawler_response, mocker, time_now, json_snowflake_target_config
):
    s3hook = Mock()
    jsonHandler = JsonHandler(
        s3hook,
        "test_item",
        os.path.join(file_abs_dir, "config/complex_schema_file.json"),
        time_now,
        json_snowflake_target_config,
    )

    mocker.patch(
        "dengbase.ingestion.handler.json_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_complex_nested_crawl_result,
    )

    return jsonHandler


@pytest.fixture
def json_handler_using_complex_json_from_crawler(
    mocked_glue_crawler_response, mocker, time_now, json_snowflake_target_config
):
    s3hook = Mock()
    jsonHandler = JsonHandler(s3hook, "test_item", None, time_now, json_snowflake_target_config)

    mocker.patch(
        "dengbase.ingestion.handler.json_handler.GlueCrawler.get_crawl_results",
        mocked_glue_crawler_response.get_complex_nested_crawl_result,
    )

    return jsonHandler


@pytest.fixture
def mocked_glue_crawler(monkeypatch, mocker):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")

    class MockedGlue:
        def delete_crawler(self, name):
            return "<Mock> Done delete crawler"

        def create_crawler(self, config):
            return '{"name": "mock_crawler"}'

        def get_crawler_state(self, name):
            return "READY"

        def get_crawler(self, name):
            return {"Crawler": {"Name": "mock_crawler", "State": "READY"}}

        def update_crawler(self, name):
            pass

        def start_crawler(self, name):
            pass

        def get_table_details(self, dbname, tablename):
            return {
                "StorageDescriptor": {
                    "Columns": [
                        {
                            "Name": "array",
                            "Type": "array<struct<id:bigint,name:string,display_name:string,"
                            "company:struct<id:bigint,name:string>,"
                            "param_company_id:bigint>>",
                        }
                    ]
                }
            }

    crawlerconfig = {
        "name": "mock_crawler",
        "database": "test_db",
        "targets": {"S3Targets": [{"Path": "s3://sonder-datalake-test/path/to/file/type"}]},
    }
    mocker.patch("dengbase.ingestion.handler.glue_crawler.Glue", MockedGlue)
    gluecrawler = GlueCrawler(crawlerconfig)

    return gluecrawler


@pytest.fixture
def s3_connection(aws_environment_variables):
    with moto.mock_s3():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="sonder-datalake-prod")

        hook = S3Hook()

        yield hook


@pytest.fixture(autouse=True)
def snowflake_environment_variables(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USER", "test-snowflake-user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "test-snowflake-password")
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "test-snowflake-account")


@pytest.fixture(autouse=True)
def aws_environment_variables(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def pipeline_attribute(tmp_path):
    uuid = "uuid"
    utc_now = datetime(2000, 1, 2, 3, 4, 5, 6)
    env = "env"
    config_file_abs_dir = tmp_path / "config_file_abs_path"

    config_file_abs_dir.mkdir()

    return PipelineExecutionAttribute(
        utc_now=utc_now,
        config_file_abs_dir=config_file_abs_dir.as_posix(),
        environment=env,
        uuid=uuid,
    )
