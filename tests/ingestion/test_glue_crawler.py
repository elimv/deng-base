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
