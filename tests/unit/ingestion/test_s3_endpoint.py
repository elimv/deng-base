import os
import pathlib
import yaml
from collections import defaultdict
from datetime import datetime
from moto import mock_s3
from unittest import TestCase

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import PipelineExecutionAttribute
from dengbase.ingestion.s3_endpoint import S3EndPoint
from tests.unit.ingestion.dummy_end_point import DummyTarget


class TestS3EndPoint(TestCase):
    # @freeze_time("2021-03-04")
    # (VG) This decorator breaks when a timestamp() gets called on a UTC date it freezes
    # I don't see this value being used anywhere. Tests work without it.
    def setUp(self):

        path = pathlib.Path(__file__).parent

        with open(os.path.join(path, "config/s3_snowflake_test.yaml"), "r") as f:
            config = yaml.safe_load(f)

        with open(os.path.join(path, "config/procore_s3_test.yaml"), "r") as f:
            config_target = yaml.safe_load(f)

        self.utcnow = datetime.utcnow()
        self.utcdate = datetime.strftime(self.utcnow, "%Y-%m-%d")
        self.s3ep_source = S3EndPoint(
            config, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid")
        )
        self.s3ep_source.set_up()
        self.s3ep_target = S3EndPoint(
            config_target, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid")
        )
        self.s3ep_target.set_up()

    @mock_s3
    def test_dump_data_without_static(self):

        path = pathlib.Path(__file__).parent.absolute()

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        unix_ts_str = str(int(self.utcnow.timestamp()))

        hook.create_bucket("sonder-datalake-prod", "us-sfo1-1")
        self.s3ep_target.dump_data("project_list", os.path.join(path, "data/local_test_file"))

        keys = hook.list_keys(
            bucket_name="sonder-datalake-prod",
            prefix=f"procore/working/project_list/{self.utcdate}/{unix_ts_str}",
        )
        total_bucket_keys = hook.list_keys(
            bucket_name="sonder-datalake-prod",
            prefix=f"procore/working/project_list/",
        )
        self.assertTrue(len(keys) == 1, "Data not saved to S3")
        self.assertTrue(len(total_bucket_keys) == 1, "Duplicate files created")

        self.assertTrue(
            str(keys[0]).startswith(
                f"procore/working/project_list/{self.utcdate}/{unix_ts_str}/project_list_{unix_ts_str}"
            ),
            "File name is incorrect",
        )

    @mock_s3
    def test_dump_data_with_static_copy(self):
        path = pathlib.Path(__file__).parent.absolute()

        hook = S3Hook(
            aws_access_key_id="access-key",
            aws_secret_access_key="secretkey",
            aws_session_token="token",
            region_name="us-sfo1-1",
        )

        unix_ts_str = str(int(self.utcnow.timestamp()))

        hook.create_bucket("sonder-datalake-prod", "us-sfo1-1")
        self.s3ep_target.dump_data(
            "project_list_static", os.path.join(path, "data/local_test_file")
        )
        # testing that s3_hooks 'copy' method overwrites properly
        self.s3ep_target.dump_data(
            "project_list_static", os.path.join(path, "data/local_test_file")
        )

        archive_keys = hook.list_keys(
            bucket_name="sonder-datalake-prod",
            prefix=f"procore/working/project_list_static/{self.utcdate}/{unix_ts_str}",
        )

        all_bucket_keys = hook.list_keys(
            bucket_name="sonder-datalake-prod",
            prefix=f"procore/working/project_list_static",
        )
        self.assertTrue(len(archive_keys) == 1, "Data not saved to S3")
        self.assertTrue(len(all_bucket_keys) == 2, "Static file missing")

        self.assertTrue(
            len(
                [
                    key
                    for key in all_bucket_keys
                    if key.startswith(
                        f"procore/working/project_list_static/{self.utcdate}/{unix_ts_str}/project_list_static_{unix_ts_str}"
                    )
                    or key.startswith("procore/working/project_list_static/project_list_static")
                ]
            )
            == 2,
            "File names are incorrect",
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
