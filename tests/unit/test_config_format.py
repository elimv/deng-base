from unittest import TestCase

from dengbase.ingestion.format.gsheet import GSheetConfig
from dengbase.ingestion.format.s3 import S3Config


class TestConfigFormat(TestCase):
    def test_s3_construction_as_source(self):

        test_dict = {
            "source": {
                "bucket": "sonder-datalake-prod",
                "prefix": "prefix/working/data_item",
                "suffix": "csv",
            }
        }

        with self.assertRaises(ValueError) as ctx:
            S3Config("test_item", test_dict, "source")

        self.assertEqual(
            str(ctx.exception),
            "archive must exist in the configuration for S3 used as source",
        )

    def test_s3_construction_as_target(self):

        test_dict = {
            "target": {
                "bucket": "sonder-datalake-prod",
                "prefix": "prefix/working/data_item",
                "suffix": "csv",
            },
        }

        s3_target = S3Config("test_item", test_dict, "target")
        self.assertEqual("sonder-datalake-prod", s3_target.bucket)

    def test_gsheet_construction_as_source(self):

        test_dict = {
            "source": {"spreadsheet_document": "prefix/working/data_item", "suffix": "csv"}
        }

        with self.assertRaises(ValueError) as ctx:
            GSheetConfig("test_item", test_dict, "source")

        self.assertEqual(
            str(ctx.exception),
            "worksheet_tab must exist in the configuration for google sheet used as source",
        )

    def test_s3_construction_as_target_with_no_suffix(self):
        test_dict = {
            "target": {
                "bucket": "sonder-datalake-prod",
                "prefix": "prefix/working/data_item",
            },
        }

        with self.assertRaises(ValueError, msg="Should raise a value error") as ctx:
            S3Config("test_item", test_dict, "target")

        self.assertEqual(
            str(ctx.exception),
            "suffix must exist in the configuration for S3 used as target",
        )

    def test_gsheet_construction_as_target_exception_raised(self):

        test_dict = {"target": {"spreadsheet_document": "prefix/working/data_item"}}

        with self.assertRaises(ValueError) as ctx:
            GSheetConfig("test_item", test_dict, "target")

        self.assertEqual(str(ctx.exception), "GSheet is not supported as a target")

    def test_s3_config_properties_as_source(self):

        test_dict = {
            "source": {
                "bucket": "sonder-datalake-prod",
                "prefix": "prefix/working/data_item",
                "archive": "prefix/archive/data_item",
                "suffix": "csv",
            }
        }

        source = S3Config("test_item", test_dict, "source")
        self.assertEqual("sonder-datalake-prod", source.bucket)
        self.assertEqual("prefix/working/data_item", source.prefix)
        self.assertEqual("prefix/archive/data_item", source.archive)
        self.assertEqual("csv", source.suffix)

    def test_s3_config_properties_as_target(self):

        test_dict = {
            "target": {
                "bucket": "sonder-datalake-prod",
                "prefix": "prefix/working/data_item",
                "suffix": "csv",
            },
        }
        target = S3Config("test_item", test_dict, "target")
        self.assertEqual("sonder-datalake-prod", target.bucket)
        self.assertEqual("prefix/working/data_item", target.prefix)
        self.assertEqual("csv", target.suffix)

    def test_gsheet_config_properties_as_source(self):

        test_dict = {
            "source": {
                "spreadsheet_document": "test_sheet",
                "worksheet_tab": "testworksheet",
                "suffix": "csv",
            }
        }

        source = GSheetConfig("test_item", test_dict, "source")
        self.assertEqual("test_sheet", source.spreadsheet_document)
        self.assertEqual("testworksheet", source.worksheet_tab)
        self.assertEqual("csv", source.suffix)
