from botocore.exceptions import ClientError
from datetime import datetime
from unittest import TestCase, mock

from dengbase.aws.glue import Glue


class TestGlue(TestCase):
    def setUp(self):
        self.client_patcher = mock.patch("dengbase.aws.glue.Glue.get_client_type")
        self.mock_get_client_type = self.client_patcher.start()
        self.mock_client = mock.MagicMock()
        self.mock_get_client_type.return_value = self.mock_client

    def tearDown(self):
        self.client_patcher.stop()

    def test_init(self):
        glue = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        glue.client
        self.mock_get_client_type.assert_called_once_with("glue", "us-east-1")

    def test_init_when_providing_region_name(self):
        glue = Glue(
            aws_access_key_id="access-key",
            aws_secret_access_key="secret-key",
            region_name="region",
        )
        glue.client
        self.mock_get_client_type.assert_called_once_with("glue", "region")

    def test_get_crawler(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        hook.get_crawler(crawler_name="crawler")
        self.mock_client.get_crawler.assert_called_once_with(Name="crawler")

    def test_get_crawler_error(self):
        self.mock_client.get_crawler.side_effect = ClientError(
            operation_name="get_crawler", error_response={"ERROR": "error"}
        )
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        crawler = hook.get_crawler(crawler_name="crawler")

        self.mock_client.get_crawler.assert_called_once_with(Name="crawler")
        self.assertIsNone(crawler)

    def test_start_crawler(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        hook.start_crawler(crawler_name="crawler")
        self.mock_client.start_crawler.assert_called_once_with(Name="crawler")

    def test_get_crawler_state(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        self.mock_client.get_crawler.return_value = {"Crawler": {"State": "state"}}

        state = hook.get_crawler_state(crawler_name="crawler")
        self.assertEqual(state, "state")

    def test_ret_crawler_status_ready(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        self.mock_client.get_crawler.return_value = {
            "Crawler": {"State": "READY", "LastCrawl": {"Status": "status"}}
        }

        state = hook.ret_crawler_status(crawler_name="crawler")
        self.assertEqual(state, "status")

    def test_ret_crawler_status_failed(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        self.mock_client.get_crawler.return_value = {
            "Crawler": {"State": "FAILED", "LastCrawl": {"Status": "status"}}
        }

        state = hook.ret_crawler_status(crawler_name="crawler")
        self.assertEqual(state, "FAILED")

    def test_get_tables(self):
        self.mock_client.get_tables.return_value = {"TableList": ["a", "b", "c"]}

        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        table_list = hook.get_tables(database="database", expression="expression")

        self.assertListEqual(table_list, ["a", "b", "c"])
        self.mock_client.get_tables.assert_called_once_with(
            DatabaseName="database", Expression="expression"
        )

    def test_get_table_catalog_id(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        hook.get_table(database="database", table_name="table_name", catalog_id="catalog_id")
        self.mock_client.get_table.assert_called_once_with(
            CatalogId="catalog_id", DatabaseName="database", Name="table_name"
        )

    def test_get_table_no_catalog_id(self):
        self.mock_client.get_tables.return_value = {"TableList": ["a", "b", "c"]}

        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        hook.get_table(database="database", table_name="table_name")
        self.mock_client.get_table.assert_called_once_with(
            DatabaseName="database", Name="table_name"
        )

    def test_create_crawler(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        crawler = {
            "name": "name",
            "role": "role",
            "database": "database",
            "description": "description",
            "targets": "targets",
            "schema_change_policy": "schema_change_policy",
            "configuration": "configuration",
            "tableprefix": "tableprefix",
        }

        hook.create_crawler(crawler_config=crawler)
        self.mock_client.create_crawler.assert_called_once_with(
            Name="name",
            Role="role",
            DatabaseName="database",
            Description="description",
            Targets="targets",
            SchemaChangePolicy="schema_change_policy",
            Configuration="configuration",
            TablePrefix="tableprefix",
        )

    def test_delete_crawler(self):
        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        hook.delete_crawler(crawler="crawler")
        self.mock_client.delete_crawler.assert_called_once_with(Name="crawler")

    def test_get_table_details(self):
        self.mock_client.get_table.return_value = {
            "Table": {
                "Name": "string",
                "DatabaseName": "string",
                "Description": "string",
                "Owner": "string",
                "CreateTime": datetime(2015, 1, 1),
                "UpdateTime": datetime(2015, 1, 1),
                "LastAccessTime": datetime(2015, 1, 1),
                "LastAnalyzedTime": datetime(2015, 1, 1),
                "Retention": 123,
                "StorageDescriptor": {
                    "Columns": [
                        {
                            "Name": "string",
                            "Type": "string",
                            "Comment": "string",
                            "Parameters": {"string": "string"},
                        },
                    ],
                    "Location": "string",
                    "InputFormat": "string",
                    "OutputFormat": "string",
                    "Compressed": True,
                    "NumberOfBuckets": 123,
                    "SerdeInfo": {
                        "Name": "string",
                        "SerializationLibrary": "string",
                        "Parameters": {"string": "string"},
                    },
                    "BucketColumns": [
                        "string",
                    ],
                    "SortColumns": [
                        {"Column": "string", "SortOrder": 123},
                    ],
                    "Parameters": {"string": "string"},
                    "SkewedInfo": {
                        "SkewedColumnNames": [
                            "string",
                        ],
                        "SkewedColumnValues": [
                            "string",
                        ],
                        "SkewedColumnValueLocationMaps": {"string": "string"},
                    },
                    "StoredAsSubDirectories": True,
                },
                "PartitionKeys": [
                    {
                        "Name": "string",
                        "Type": "string",
                        "Comment": "string",
                        "Parameters": {"string": "string"},
                    },
                ],
                "ViewOriginalText": "string",
                "ViewExpandedText": "string",
                "TableType": "string",
                "Parameters": {"string": "string"},
                "CreatedBy": "string",
                "IsRegisteredWithLakeFormation": True,
                "TargetTable": {
                    "CatalogId": "string",
                    "DatabaseName": "string",
                    "Name": "string",
                },
                "CatalogId": "string",
            }
        }

        expected_response = {
            "Name": "string",
            "Description": "string",
            "Owner": "string",
            "LastAccessTime": datetime(2015, 1, 1),
            "LastAnalyzedTime": datetime(2015, 1, 1),
            "Retention": 123,
            "StorageDescriptor": {
                "Columns": [
                    {
                        "Name": "string",
                        "Type": "string",
                        "Comment": "string",
                        "Parameters": {"string": "string"},
                    },
                ],
                "Location": "string",
                "InputFormat": "string",
                "OutputFormat": "string",
                "Compressed": True,
                "NumberOfBuckets": 123,
                "SerdeInfo": {
                    "Name": "string",
                    "SerializationLibrary": "string",
                    "Parameters": {"string": "string"},
                },
                "BucketColumns": [
                    "string",
                ],
                "SortColumns": [
                    {"Column": "string", "SortOrder": 123},
                ],
                "Parameters": {"string": "string"},
                "SkewedInfo": {
                    "SkewedColumnNames": [
                        "string",
                    ],
                    "SkewedColumnValues": [
                        "string",
                    ],
                    "SkewedColumnValueLocationMaps": {"string": "string"},
                },
                "StoredAsSubDirectories": True,
            },
            "PartitionKeys": [
                {
                    "Name": "string",
                    "Type": "string",
                    "Comment": "string",
                    "Parameters": {"string": "string"},
                },
            ],
            "ViewOriginalText": "string",
            "ViewExpandedText": "string",
            "TableType": "string",
            "Parameters": {"string": "string"},
            "IsRegisteredWithLakeFormation": True,
            "TargetTable": {
                "CatalogId": "string",
                "DatabaseName": "string",
                "Name": "string",
            },
            "CatalogId": "string",
        }

        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        returned_reponse = hook.get_table_details(dbname="dbname", table_name="table_name")

        self.mock_client.get_table.assert_called_once_with(DatabaseName="dbname", Name="table_name")
        self.assertDictEqual(returned_reponse, expected_response)

    def test_update_table_details_csv(self):
        table_details = {
            "Name": "string",
            "Description": "string",
            "Owner": "string",
            "LastAccessTime": datetime(2015, 1, 1),
            "LastAnalyzedTime": datetime(2015, 1, 1),
            "Retention": 123,
            "StorageDescriptor": {
                "Columns": [
                    {
                        "Name": "string",
                        "Type": "string",
                        "Comment": "string",
                        "Parameters": {"string": "string"},
                    },
                ],
                "Location": "string",
                "InputFormat": "string",
                "OutputFormat": "string",
                "Compressed": True,
                "NumberOfBuckets": 123,
                "SerdeInfo": {
                    "Name": "string",
                    "SerializationLibrary": "string",
                    "Parameters": {"string": "string"},
                },
                "BucketColumns": [
                    "string",
                ],
                "SortColumns": [
                    {"Column": "string", "SortOrder": 123},
                ],
                "Parameters": {"string": "string"},
                "SkewedInfo": {
                    "SkewedColumnNames": [
                        "string",
                    ],
                    "SkewedColumnValues": [
                        "string",
                    ],
                    "SkewedColumnValueLocationMaps": {"string": "string"},
                },
                "StoredAsSubDirectories": True,
            },
            "PartitionKeys": [
                {
                    "Name": "string",
                    "Type": "string",
                    "Comment": "string",
                    "Parameters": {"string": "string"},
                },
            ],
            "ViewOriginalText": "string",
            "ViewExpandedText": "string",
            "TableType": "string",
            "Parameters": {"string": "string"},
            "IsRegisteredWithLakeFormation": True,
            "TargetTable": {
                "CatalogId": "string",
                "DatabaseName": "string",
                "Name": "string",
            },
            "CatalogId": "string",
        }

        expected_call = {
            "Name": "string",
            "Description": "string",
            "Owner": "string",
            "LastAccessTime": datetime(2015, 1, 1),
            "LastAnalyzedTime": datetime(2015, 1, 1),
            "Retention": 123,
            "StorageDescriptor": {
                "Columns": [
                    {
                        "Name": "string",
                        "Type": "string",
                        "Comment": "string",
                        "Parameters": {"string": "string"},
                    },
                ],
                "Location": "string",
                "InputFormat": "string",
                "OutputFormat": "string",
                "Compressed": True,
                "NumberOfBuckets": 123,
                "SerdeInfo": {
                    "SerializationLibrary": Glue.csv_serialization_lib,
                    "Parameters": {
                        "skip.header.line.count": "1",
                        "escapeChar": "\\",
                        "quoteChar": '"',
                        "field.delim": ",",
                        "delimiter": ",",
                        "separatorChar": ",",
                    },
                },
                "BucketColumns": [
                    "string",
                ],
                "SortColumns": [
                    {"Column": "string", "SortOrder": 123},
                ],
                "Parameters": {"string": "string"},
                "SkewedInfo": {
                    "SkewedColumnNames": [
                        "string",
                    ],
                    "SkewedColumnValues": [
                        "string",
                    ],
                    "SkewedColumnValueLocationMaps": {"string": "string"},
                },
                "StoredAsSubDirectories": True,
            },
            "PartitionKeys": [
                {
                    "Name": "string",
                    "Type": "string",
                    "Comment": "string",
                    "Parameters": {"string": "string"},
                },
            ],
            "ViewOriginalText": "string",
            "ViewExpandedText": "string",
            "TableType": "string",
            "Parameters": {"string": "string"},
            "IsRegisteredWithLakeFormation": True,
            "TargetTable": {
                "CatalogId": "string",
                "DatabaseName": "string",
                "Name": "string",
            },
            "CatalogId": "string",
        }

        hook = Glue(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        hook.update_table_details_csv(
            table_details=table_details, dbname="dbname", table_name="table_name"
        )

        self.mock_client.update_table.assert_called_once_with(
            DatabaseName="dbname", TableInput=expected_call
        )
