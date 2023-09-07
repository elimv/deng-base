import os
import pathlib
import unittest
import yaml
from collections import defaultdict
from datetime import datetime
from freezegun import freeze_time
from moto import mock_s3
from unittest import TestCase

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import PipelineExecutionAttribute
from dengbase.ingestion.s3_endpoint import S3EndPoint
from tests.unit.ingestion.dummy_end_point import DummyTarget


class TestS3EndPoint(TestCase):
    @freeze_time("2021-03-04")
    @mock_s3
    def setUp(self):

        path = pathlib.Path(__file__).parent

        with open(os.path.join(path, "config/s3_to_s3_test.yaml"), "r") as f:
            s3_to_s3_config = yaml.safe_load(f)

        with open(os.path.join(path, "config/s3_snowflake_test.yaml"), "r") as f:
            config = yaml.safe_load(f)

        with open(os.path.join(path, "config/procore_s3_test.yaml"), "r") as f:
            config_target = yaml.safe_load(f)

        self.utcnow = datetime.utcnow()
        self.utcdate = datetime.strftime(self.utcnow, "%Y-%m-%d")
        self.s3ep_source = S3EndPoint(
            config, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid"), "source"
        )
        self.s3ep_source.set_up()

        self.s3ep_target = S3EndPoint(
            config_target, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid"), "target"
        )
        self.s3ep_target.set_up()

        self.s3ep_file_move_source = S3EndPoint(
            s3_to_s3_config, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid"), "source"
        )
        self.s3ep_file_move_source.set_up()

        self.s3ep_file_move_target = S3EndPoint(
            s3_to_s3_config, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid"), "target"
        )
        self.s3ep_file_move_target.set_up()

    @mock_s3
    def test_dump_data_without_latest_prefix(self):

        path = pathlib.Path(__file__).parent.absolute()

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]
        prefix = self.s3ep_target.config["project_list"].prefix

        hook.create_bucket("sonder-datalake-prod", "us-sfo1-1")
        self.s3ep_target.dump_data("project_list", os.path.join(path, "data/local_test_file"))

        keys = hook.list_keys(
            bucket_name="sonder-datalake-prod",
            prefix=f"{prefix}/{self.utcdate}/{timestamp}",
        )
        total_bucket_keys = hook.list_keys(
            bucket_name="sonder-datalake-prod",
            prefix="",
        )
        self.assertTrue(len(keys) == 1, "Data not saved to S3")
        self.assertTrue(len(total_bucket_keys) == 1, "Duplicate files created")

        self.assertTrue(
            str(keys[0]).startswith(
                f"{prefix}/{self.utcdate}/{timestamp}/project_list_{timestamp}"
            ),
            "File name is incorrect",
        )

    @mock_s3
    def test_dump_data(self):
        @mock_s3
        def test_dump_data_with_moving_existing_files_in_working(data_item: str):
            path = pathlib.Path(__file__).parent.absolute()

            hook = S3Hook(
                aws_access_key_id="access-key",
                aws_secret_access_key="secretkey",
                aws_session_token="token",
                region_name="us-sfo1-1",
            )

            timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]
            prefix = self.s3ep_target.config[data_item].prefix

            hook.create_bucket("sonder-datalake-prod", "us-sfo1-1")

            local_file_path = os.path.join(path, "data/local_test_file")
            hook.load_file(
                local_file_path,
                f"{prefix}/{self.utcdate}/{timestamp}/{data_item}_{timestamp}",
                bucket_name="sonder-datalake-prod",
            )

            self.s3ep_target.dump_data(data_item, local_file_path)

            keys = hook.list_keys(
                bucket_name="sonder-datalake-prod",
                prefix=f"{prefix}/{self.utcdate}/{timestamp}",
            )

            failed_keys = hook.list_keys(
                bucket_name="sonder-datalake-prod",
                prefix=f"{prefix.replace('/working', '/failed')}/{self.utcdate}/{timestamp}",
            )

            total_bucket_keys = hook.list_keys(
                bucket_name="sonder-datalake-prod",
                prefix="",
            )

            self.assertTrue(len(keys) == 1, "Data not saved to S3")
            self.assertTrue(len(total_bucket_keys) == 2, "Duplicate files created")

            self.assertTrue(
                str(keys[0]).startswith(
                    f"{prefix}/{self.utcdate}/{timestamp}/{data_item}_{timestamp}"
                ),
                "File name is incorrect",
            )

            self.assertTrue(
                str(failed_keys[0]).startswith(
                    f"{prefix.replace('/working', '/failed')}/{self.utcdate}/{timestamp}"
                    f"/{data_item}_{timestamp}"
                ),
                "File name is incorrect",
            )

        @mock_s3
        def test_dump_data_without_moving_existing_files_in_working(data_item: str):
            path = pathlib.Path(__file__).parent.absolute()

            hook = S3Hook(
                aws_access_key_id="access-key",
                aws_secret_access_key="secretkey",
                aws_session_token="token",
                region_name="us-sfo1-1",
            )

            timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]
            prefix = self.s3ep_target.config[data_item].prefix

            hook.create_bucket("sonder-datalake-prod", "us-sfo1-1")

            local_file_path = os.path.join(path, "data/local_test_file")
            hook.load_file(
                local_file_path,
                f"{prefix}/{self.utcdate}/{timestamp}/{data_item}",
                bucket_name="sonder-datalake-prod",
            )

            self.s3ep_target.dump_data(data_item, local_file_path)

            keys = hook.list_keys(
                bucket_name="sonder-datalake-prod",
                prefix=f"{prefix}/{self.utcdate}/{timestamp}",
            )

            total_bucket_keys = hook.list_keys(
                bucket_name="sonder-datalake-prod",
                prefix="",
            )

            self.assertTrue(len(keys) == 2, "Data not saved to S3")
            self.assertTrue(len(total_bucket_keys) == 2, "Duplicate files created")

            self.assertTrue(
                str(keys[0]).startswith(
                    f"{prefix}/{self.utcdate}/{timestamp}/{data_item}_{timestamp}"
                )
                or str(keys[1]).startswith(
                    f"{prefix}/{self.utcdate}/{timestamp}/{data_item}_{timestamp}"
                ),
                "File name is incorrect",
            )

        test_dump_data_with_moving_existing_files_in_working("project_list")
        test_dump_data_without_moving_existing_files_in_working("dummy_data_item")

    @mock_s3
    def test_dump_data_with_latest_prefix(self):
        path = pathlib.Path(__file__).parent.absolute()

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        bucket_name = "sonder-datalake-prod"
        timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]
        prefix = self.s3ep_target.config["project_list_with_latest"].prefix
        latest_prefix = self.s3ep_target.config["project_list_with_latest"].latest_file_prefix

        hook.create_bucket(bucket_name, "us-sfo1-1")
        self.s3ep_target.dump_data(
            "project_list_with_latest", os.path.join(path, "data/local_test_file")
        )
        self.s3ep_target.clean_up()

        backup_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix=f"{prefix}/{self.utcdate}/{timestamp}",
        )
        all_bucket_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix="",
        )

        self.assertTrue(len(backup_keys) == 1, "Data not saved to S3")
        self.assertTrue(len(all_bucket_keys) == 2, "Static file missing")
        self.assertTrue(
            len(
                [
                    key
                    for key in all_bucket_keys
                    if key.startswith(
                        f"{prefix}/{self.utcdate}/{timestamp}/project_list_with_latest_{timestamp}"
                    )
                    or key.startswith(f"{latest_prefix}")
                ]
            )
            == 2,
            "File names are incorrect",
        )

        temp_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix=os.path.join(latest_prefix, S3EndPoint.LATEST_TEMP_FOLDER),
        )
        self.assertTrue(len(temp_keys) == 0)

        with open(os.path.join(path, "config/procore_s3_test.yaml"), "r") as f:
            config_target = yaml.safe_load(f)
        with freeze_time("2021-03-04"):
            new_s3ep_target = S3EndPoint(
                config_target, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid"), "target"
            )
            new_s3ep_target.set_up()

        new_s3ep_target.dump_data(
            "project_list_with_latest", os.path.join(path, "data/local_test_file")
        )
        new_s3ep_target.clean_up()

        latest_keys = hook.list_keys(bucket_name=bucket_name, prefix=latest_prefix)
        backup_keys = hook.list_keys(bucket_name=bucket_name, prefix=prefix)
        self.assertTrue(len(latest_keys) == 1)
        self.assertTrue(len(backup_keys) == 1)

    @mock_s3
    def test_dump_data_with_latest_prefix_and_static_file_name(self):
        path = pathlib.Path(__file__).parent.absolute()

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        bucket_name = "sonder-datalake-prod"
        timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]
        data_item_config = self.s3ep_target.config["project_list_with_static_file_name"]
        prefix = data_item_config.prefix
        latest_prefix = data_item_config.latest_file_prefix
        static_file_name = data_item_config.static_file_name

        hook.create_bucket(bucket_name, "us-sfo1-1")
        self.s3ep_target.dump_data(
            "project_list_with_static_file_name", os.path.join(path, "data/local_test_file")
        )

        self.s3ep_target.clean_up()

        backup_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix=f"{prefix}/{self.utcdate}/{timestamp}",
        )
        all_bucket_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix="",
        )

        self.assertTrue(len(backup_keys) == 1, "Data not saved to S3")
        self.assertTrue(len(all_bucket_keys) == 2, "Static file missing")
        expected_static_key = f"{prefix}/{self.utcdate}/{timestamp}/{static_file_name}"
        expected_latest_key = (
            f"{latest_prefix}{static_file_name}"  # Include the static file name in latest prefix
        )

        self.assertIn(expected_static_key, all_bucket_keys, "Static file not found")
        self.assertIn(expected_latest_key, all_bucket_keys, "Latest file not found")

        temp_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix=os.path.join(latest_prefix, S3EndPoint.LATEST_TEMP_FOLDER),
        )
        self.assertTrue(len(temp_keys) == 0)

        latest_keys = hook.list_keys(bucket_name=bucket_name, prefix=latest_prefix)
        backup_keys = hook.list_keys(bucket_name=bucket_name, prefix=prefix)
        self.assertTrue(len(latest_keys) == 1)
        self.assertTrue(len(backup_keys) == 1)

    @mock_s3
    def test_dump_data_with_copy_failure_and_static_file_name(self):
        path = pathlib.Path(__file__).parent.absolute()

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        bucket_name = "sonder-datalake-prod"
        timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]
        data_item_config = self.s3ep_target.config["project_list_with_static_file_name"]
        prefix = data_item_config.prefix
        latest_prefix = data_item_config.latest_file_prefix
        static_file_name = data_item_config.static_file_name

        hook.create_bucket(bucket_name, "us-sfo1-1")
        bucket = hook.get_bucket(bucket_name)
        self.s3ep_target.dump_data(
            "project_list_with_static_file_name", os.path.join(path, "data/local_test_file")
        )

        # Simulate the scenario where there's already a file in latest_prefix with the same name
        existing_latest_key = f"{latest_prefix}{static_file_name}"
        bucket.put_object(Key=existing_latest_key, Body=b"Existing Content")

        # Add a test case to simulate a failure during copy
        with unittest.mock.patch.object(
            self.s3ep_target, "_copy_to_latest_file_prefix"
        ) as mock_copy:
            mock_copy.side_effect = Exception("Copy failed")
            with self.assertRaises(Exception) as context:
                self.s3ep_target.clean_up()
            self.assertEqual(str(context.exception), "Copy failed")

        # Verify that the existing file in the latest prefix is still present
        # self.assertTrue(self.s3ep_target.s3hook.key_exists(bucket_name, existing_latest_key))

        backup_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix=f"{prefix}/{self.utcdate}/{timestamp}",
        )
        all_bucket_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix="",
        )

        self.assertTrue(len(backup_keys) == 1, "Data not saved to S3")
        self.assertTrue(
            len(all_bucket_keys) == 3, "Static file missing"
        )  # One extra due to the existing file
        expected_static_key = f"{prefix}/{self.utcdate}/{timestamp}/{static_file_name}"
        expected_latest_key = (
            f"{latest_prefix}{static_file_name}"  # Include the static file name in latest prefix
        )

        self.assertIn(expected_static_key, all_bucket_keys, "Static file not found")
        self.assertIn(expected_latest_key, all_bucket_keys, "Latest file not found")

        temp_keys = hook.list_keys(
            bucket_name=bucket_name,
            prefix=os.path.join(latest_prefix, S3EndPoint.LATEST_TEMP_FOLDER),
        )
        self.assertTrue(len(temp_keys) == 1)  # since the copy operation was not successful

        latest_keys = hook.list_keys(
            bucket_name=bucket_name, prefix=f"{latest_prefix}{static_file_name}"
        )
        backup_keys = hook.list_keys(bucket_name=bucket_name, prefix=prefix)
        self.assertTrue(len(latest_keys) == 1)
        self.assertTrue(len(backup_keys) == 1)

    @mock_s3
    def test_collect_data_move_files_between_s3_buckets(self):

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        hook.create_bucket("source-bucket", "us-sfo1-1")
        bucket = hook.get_bucket("source-bucket")
        bucket.put_object(Key="path/to/file/testfile.csv", Body=b"a")
        prefix = self.s3ep_file_move_target.config["item_name"].prefix
        timestamp = self.utcnow.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]

        hook.create_bucket("target-bucket", "us-sfo1-1")

        self.s3ep_file_move_source.collect_data_and_transfer_to(self.s3ep_file_move_target)

        keys = hook.list_keys(bucket_name="target-bucket", prefix="new/path/to/file")

        # Is the file copied to the target bucket?
        self.assertTrue(
            str(keys[0]).startswith(f"{prefix}/{self.utcdate}/{timestamp}/item_name_{timestamp}"),
            "File is not correctly copied",
        )

        # Is the file archived correctly
        keys = hook.list_keys(
            bucket_name="source-bucket", prefix=f"path/to/archive/file/{self.utcdate}/{timestamp}"
        )

        self.assertTrue(
            str(keys[0]).startswith(f"path/to/archive/file/{self.utcdate}/{timestamp}"),
            "File is not correctly archived",
        )

    @mock_s3
    def test_collect_data_moves_files_from_source_to_target(self):

        dummy = DummyTarget()
        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )
        hook.create_bucket("sonder-datalake-prod", "us-sfo1-1")
        bucket = hook.get_bucket("sonder-datalake-prod")
        bucket.put_object(Key="procore/working/project_list/uuid/2020_12_20/list.csv", Body=b"a")
        bucket.put_object(Key="procore/working/project_list/uuid/2020_12_21/nyc.csv", Body=b"a")
        bucket.put_object(Key="procore/working/project_list/uuid/2020_12_22/sfo.csv", Body=b"a")

        self.s3ep_source.collect_data_and_transfer_to(dummy)
        expected_ret = defaultdict(set)
        expected_ret["project_list"] = {"s3://sonder-datalake-prod/procore/working/project_list"}

        self.assertDictEqual(
            dummy.dumped_data, expected_ret, "Collected data differs from expected"
        )

        self.assertTrue(
            hook.check_for_key(
                key="procore/archive/project_list/uuid/2020_12_20/list.csv",
                bucket_name="sonder-datalake-prod",
            ),
            "key procore/archive/project_list/uuid/2020_12_20/list.csv does not exist",
        )

        self.assertTrue(
            hook.check_for_key(
                key="procore/archive/project_list/uuid/2020_12_21/nyc.csv",
                bucket_name="sonder-datalake-prod",
            ),
            "key procore/archive/project_list/uuid/2020_12_21/nyc.csv does not exist",
        )

        self.assertTrue(
            hook.check_for_key(
                key="procore/archive/project_list/uuid/2020_12_22/sfo.csv",
                bucket_name="sonder-datalake-prod",
            ),
            "key procore/archive/project_list/uuid/2020_12_22/sfo.csv does not exist",
        )

        self.assertFalse(
            hook.check_for_key(
                key="procore/working/project_list/uuid/2020_12_21/sfo.csv",
                bucket_name="sonder-datalake-prod",
            ),
            "key procore/working/project_list/2020_12_20/list.csv should not exist",
        )

        self.assertFalse(
            hook.check_for_key(
                key="procore/working/project_list/uuid/2020_12_21/nyc.csv",
                bucket_name="sonder-datalake-prod",
            ),
            "key procore/working/project_list/uuid/2020_12_21/nyc.csv should not exist",
        )

        self.assertFalse(
            hook.check_for_key(
                key="procore/working/project_list/2020_12_21/sfo.csv",
                bucket_name="sonder-datalake-prod",
            ),
            "key procore/working/project_list/2020_12_22/sfo.csv should not exist",
        )
