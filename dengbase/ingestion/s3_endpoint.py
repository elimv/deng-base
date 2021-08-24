import logging
import os
import tempfile
import uuid
from datetime import datetime
from functools import lru_cache
from typing import Dict, Tuple

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.util import Util

from .format.s3 import S3Config


class S3EndPoint(EndPoint):

    """
    Implementation of Endpoint abstract class to get data / store data in S3.
    """

    ENDPOINT_NAME = "s3"

    def __init__(
        self,
        config: Dict[str, Dict],
        pipeline_attr: PipelineExecutionAttribute
        # timestamp_utc: datetime,
        # config_file_base_dir: str,
        # environment: str,
    ):
        self.logger = Util.get_logger("S3 endpoint")

        self.job_exec_date_utc = datetime.strftime(pipeline_attr.utc_now, "%Y-%m-%d")
        self.logger.info("Created an S3 end point")
        data_config = config["data_items"]
        self.config = {}

        type = "source" if config["source"]["name"] == S3EndPoint.ENDPOINT_NAME else "target"

        for key, each_config in data_config.items():
            self.config[key] = S3Config(key, each_config, type)

        self.pipeline_attr = pipeline_attr

    @lru_cache()
    def get_s3_hook(self):
        s3hook = S3Hook()
        s3hook.logger.setLevel(logging.INFO)
        return s3hook

    def set_up(self) -> None:
        self.s3hook = self.get_s3_hook()
        self._purge_latest_prefixes()

    def _purge_latest_prefixes(self) -> None:
        def needs_to_be_cleaned(data_item) -> bool:
            return (
                data_item._type == "target"
                and data_item.latest_file_prefix
                and self.s3hook.check_for_bucket(data_item.bucket)
            )

        def get_valid_buckets() -> dict:
            for data_item in self.config.values():
                if needs_to_be_cleaned(data_item):
                    yield data_item

        latest_keys_to_purge = dict()
        for data_item in get_valid_buckets():
            keys_in_bucket = self.s3hook.list_keys(
                bucket_name=data_item.bucket, prefix=data_item.latest_file_prefix
            )
            latest_keys_to_purge.setdefault(data_item.bucket, list()).append(set(keys_in_bucket))

        for bucket, keys in latest_keys_to_purge.items():
            self.s3hook.delete_objects(bucket, keys)
            self.logger.info(f"Deleting key(s) {keys} in bucket '{bucket}'")

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        """
        Loops through the object specified in the "source" section of the data_items key in the
        config file and "send" the data to the target end point ( e.g. snowflake ) for ingestion.
        Each "source" section in the config file is wrapped in an S3Config object.
        Refer to S3Config object doc for the required and optional fields.

        :param target:
        :return:
        """

        for data_item_name, data_config in self.config.items():
            source_bucket = data_config.bucket
            source_prefix = data_config.prefix
            archive_prefix = data_config.archive

            # list all files in the bucket+prefix up to the file name
            keys = self.s3hook.list_keys(bucket_name=source_bucket, prefix=source_prefix)
            keys_archive = {key: key.replace(source_prefix, archive_prefix) for key in keys}

            keys_to_delete = []

            path = f"s3://{source_bucket}/{source_prefix}"
            self.logger.info(f"Dump {data_item_name} data at location {path}")
            target.dump_data(data_item_name, path)

            # move data:
            for landing_key, archive_key in keys_archive.items():
                if str(landing_key).startswith(source_prefix):
                    self.s3hook.copy_object(landing_key, archive_key, source_bucket, source_bucket)
                    keys_to_delete.append(landing_key)

            if len(keys_to_delete):
                self.s3hook.delete_objects(source_bucket, keys_to_delete)

    def _create_key_names(self, data_item_name: str) -> Tuple[str, str]:
        """
        Return a key name that doesn't change and points to the latest file.
        :param data_item_name: name of the data item
        :return: The path string
        """

        data_item_config = self.config[data_item_name]
        prefix = prefix = data_item_config.prefix
        latest_file_prefix = data_item_config.latest_file_prefix
        suffix = data_item_config.suffix
        timestamp = self.pipeline_attr.utc_now.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]

        backup_path = f"{prefix}/{self.job_exec_date_utc}/{timestamp}"
        file_name = f"{data_item_name}_{timestamp}_{str(uuid.uuid4())[-12:]}.{suffix}"

        backup_key = os.path.join(backup_path, file_name)
        latest_key = os.path.join(latest_file_prefix, file_name) if latest_file_prefix else None
        return backup_key, latest_key

    def dump_data(self, data_item_name: str, uri: str) -> None:
        """
        Saves the data in S3 bucket.
        :param data_item_name: name of the data item
        :param uri: local path to the file name
        :return:
        """

        data_item_config = self.config[data_item_name]
        data_bucket_name = data_item_config.bucket

        backup_key, latest_key = self._create_key_names(data_item_name)

        self.logger.info(f"Key of file in S3 bucket: {backup_key}")
        self.s3hook.load_file(uri, backup_key, data_bucket_name)

        if data_item_config.latest_file_prefix:
            self.logger.info(f"Latest key name: {latest_key}")
            self.s3hook.copy(
                source_bucket_key=backup_key,
                dest_bucket_key=latest_key,
                source_bucket_name=data_bucket_name,
                dest_bucket_name=data_bucket_name,
            )

    def _get_temp_storage_file(self, mode="w+t", suffix=None, prefix=None, directory=None):
        fd = tempfile.NamedTemporaryFile(
            mode=mode, suffix=suffix, prefix=prefix, dir=directory, delete=False
        )
        return fd
