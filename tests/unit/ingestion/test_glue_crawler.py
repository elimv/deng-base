import pathlib

file_abs_dir = pathlib.Path(__file__).parent.absolute()


def test_create_glue_crawler(mocked_glue_crawler):
    mocked_glue_crawler.start_crawl()


def test_get_crawl_results(mocked_glue_crawler):
    results = mocked_glue_crawler.get_crawl_results()
    assert results == [
        {
            "Name": "array",
            "Type": "array<struct<id:bigint,name:string,display_name:string,"
            "company:struct<id:bigint,name:string>,param_company_id:bigint>>",
        }
    ]


def test_derive_table_name_from_uri(mocked_glue_crawler):
    table_name = mocked_glue_crawler._derive_table_name_from_uri()
    assert table_name == "type"

    # test using a slightly different target
    crawlerconfig_having_ending_slash = {
        "name": "mock_crawler",
        "database": "test_db",
        "targets": {"S3Targets": [{"Path": "s3://sonder-datalake-test/path/to/file/type/"}]},
    }
    mocked_glue_crawler.crawler_config = crawlerconfig_having_ending_slash
    table_name = mocked_glue_crawler._derive_table_name_from_uri()
    assert table_name == "type"
