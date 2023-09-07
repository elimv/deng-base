import logging
import os
import uuid
from datetime import datetime
from functools import lru_cache
from jinja2 import Template
from typing import Dict, Generator, List, Optional, Tuple
from urllib.parse import urlparse

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.util import Util

from .format.s3 import S3Config


class S3EndPoint(EndPoint):

    """
    Implementation of Endpoint abstract class to get data / store data in S3.
    """

    ENDPOINT_NAME = "s3"
    LATEST_TEMP_FOLDER = "temp"

    def __init__(
        self, config: Dict[str, Dict], pipeline_attr: PipelineExecutionAttribute, endpoint_type: str
    ):
        self.logger = Util.get_logger("S3 endpoint")

        self.job_exec_date_utc = datetime.strftime(pipeline_attr.utc_now, "%Y-%m-%d")
        self.logger.info("Created an S3 end point")
        data_config = config["data_items"]
        self.config = {}

        # type = "source" if config["source"]["name"] == S3EndPoint.ENDPOINT_NAME else "target"

        for key, each_config in data_config.items():
            self.config[key] = S3Config(key, each_config, endpoint_type)

        self.pipeline_attr = pipeline_attr

    @lru_cache()
    def get_s3_hook(self):
        s3hook = S3Hook()
        s3hook.logger.setLevel(logging.INFO)
        return s3hook

    def set_up(self) -> None:
        self.s3hook = self.get_s3_hook()

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        """
        Loops through the object specified in the "source" section of the data_items key in the
        config file and "send" the data to the target end point ( e.g. snowflake ) for ingestion.
        Each "source" section in the config file is wrapped in an S3Config object.
        Refer to S3Config object doc for the required and optional fields.

        :param target: The target endpoint
        :return:
        """

        for data_item_name, data_config in self.config.items():
            source_bucket = data_config.bucket
            source_prefix = data_config.prefix
            archive_prefix = data_config.archive

            path = f"s3://{source_bucket}/{source_prefix}"
            self.logger.info(f"Dump {data_item_name} data at location {path}")
            target.dump_data(data_item_name, path)

            # list all keys under the source_prefix in the source_bucket. If the source_prefix
            # is a key, the key is returned. The prefix of the keys are then replaced with the
            # archive prefix
            keys = self.s3hook.list_keys(bucket_name=source_bucket, prefix=source_prefix)
            keys_archive = {key: key.replace(source_prefix, archive_prefix) for key in keys}

            keys_to_delete = []

            # archive data and delete existing files.
            # If the source prefix is a key, then it's recommended that the archive prefix
            # contain a data var to ensure earlier archived data is not overwritten. The data
            # var should be specified using jinja template syntax. If a data var is specified,
            # then it will be resolved to the execute date and time (utc) of the current job
            date = {
                "date": self.job_exec_date_utc,
                "date_time": self.pipeline_attr.utc_now.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3],
            }

            for landing_key, archive_key_template in keys_archive.items():
                if str(landing_key).startswith(source_prefix):
                    # resolve the date variable in the archive path, if any
                    archive_key = Template(archive_key_template).render(date=date)
                    # we always archive the data in the same bucket so tha target bucket of the copy
                    # operation is the source bucket
                    self.s3hook.copy(landing_key, archive_key, source_bucket, source_bucket)
                    keys_to_delete.append(landing_key)

            if len(keys_to_delete):
                self.s3hook.delete_objects(source_bucket, keys_to_delete)

    def _create_key_names(self, data_item_name: str) -> Tuple[str, Optional[str]]:
        """
        Returns a tuple that has a dynamic path (date/timestamp) and a fixed path
        to a temp folder that gets used if the data_item requires latest_file_prefix.
        If static_file_name is specified in the config, the file name will be generated
        using the format. Otherwise, the file name will be generated using the timestamp and uuid.
        :param data_item_name: name of the data item
        :return: The tuple of paths
        """

        data_item_config = self.config[data_item_name]
        prefix = data_item_config.prefix
        latest_file_prefix = data_item_config.latest_file_prefix
        suffix = data_item_config.suffix
        timestamp = self.pipeline_attr.utc_now.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]

        backup_path = f"{prefix}/{self.job_exec_date_utc}/{timestamp}"
        if data_item_config.static_file_name:
            file_name = data_item_config.static_file_name
        else:
            file_name = f"{data_item_name}_{timestamp}_{str(uuid.uuid4())[-12:]}.{suffix}"
        temp_folder = S3EndPoint.LATEST_TEMP_FOLDER

        backup_key = os.path.join(backup_path, file_name)
        latest_key_in_temp_folder = (
            os.path.join(latest_file_prefix, temp_folder, file_name) if latest_file_prefix else None
        )

        return backup_key, latest_key_in_temp_folder

    def dump_data(self, data_item_name: str, uri: str) -> None:
        """
        Saves the data in S3 bucket.
        :param data_item_name: name of the data item
        :param uri: path to the file name. This could be a local path, or a path on S3.
        :return:
        """

        data_item_config = self.config[data_item_name]
        data_bucket_name = data_item_config.bucket
        dest_prefix = data_item_config.prefix

        backup_key, latest_key = self._create_key_names(data_item_name)

        self.logger.info(
            f"File to be backed up with key: <{backup_key}> in target bucket "
            f"<{data_bucket_name}>"
        )

        parsed_uri = urlparse(uri)

        # s3 copy function doesn't like key to start with '/' but urlparse keep the leading '/'
        # in the path
        if parsed_uri.path[0] == "/":
            source_key = parsed_uri.path[1:]
        else:
            source_key = parsed_uri.path

        source_bucket = parsed_uri.netloc

        # Check if there are any keys already present in the destination prefix, only
        # move if keys exist and configured to do so
        existing_keys_in_dest_prefix = self.s3hook.list_keys(
            bucket_name=data_bucket_name, prefix=dest_prefix
        )
        if existing_keys_in_dest_prefix and data_item_config.move_existing_working_file:
            self._clean_up_failed_files(existing_keys_in_dest_prefix, data_bucket_name, dest_prefix)

        if parsed_uri.scheme == "s3":

            # Only copy if the file exists in S3.
            if self.s3hook.check_for_key(source_key, source_bucket):
                self.s3hook.copy(source_key, backup_key, source_bucket, data_bucket_name)
            else:
                # we log it for now if the file doesn't exist so other ingestion can continue. We
                # probably should post a message to a slack channel
                self.logger.error(f"The file expected as source at {uri} doesn't exist.")
        else:
            self.s3hook.load_file(uri, backup_key, data_bucket_name)

        if data_item_config.latest_file_prefix:
            self.logger.info(f"Latest key name: {latest_key}")
            self.s3hook.copy(
                source_bucket_key=backup_key,
                dest_bucket_key=latest_key,
                source_bucket_name=data_bucket_name,
                dest_bucket_name=data_bucket_name,
            )

    def clean_up(self) -> None:
        """
        Go through all data items and, where needed, move the latest file keys from a temp location
        to the one specified in the 'latest_file_prefix' config key.
        """
        for data_item in self._get_valid_buckets():
            temp_keys = self._get_new_latest_files_from_temp_folder(data_item)
            current_keys = self._get_current_keys_in_latest_prefix(data_item)
            keys_to_delete = current_keys + temp_keys if temp_keys else []
            destination_keys = self._copy_to_latest_file_prefix(data_item=data_item, keys=temp_keys)
            keys_to_delete = [key for key in keys_to_delete if key not in destination_keys]
            self.logger.info(f"Deleting keys {keys_to_delete} from '{data_item.bucket}'")
            self.s3hook.delete_objects(bucket=data_item.bucket, keys=keys_to_delete)

    def _get_valid_buckets(self) -> Generator:
        for data_item in self.config.values():
            if self._needs_to_be_cleaned(data_item):
                yield data_item

    def _needs_to_be_cleaned(self, data_item: S3Config) -> bool:
        return bool(
            data_item._type == "target"
            and data_item.latest_file_prefix
            and self.s3hook.check_for_bucket(data_item.bucket)
        )

    def _get_new_latest_files_from_temp_folder(self, data_item: S3Config) -> List:
        temp_path = os.path.join(str(data_item.latest_file_prefix), S3EndPoint.LATEST_TEMP_FOLDER)
        new_temp_keys = self.s3hook.list_keys(data_item.bucket, temp_path)
        return new_temp_keys

    def _get_current_keys_in_latest_prefix(self, data_item: S3Config) -> List:
        all_keys = self.s3hook.list_keys(data_item.bucket, data_item.latest_file_prefix)
        current_keys = [
            key
            for key in all_keys
            if key not in self._get_new_latest_files_from_temp_folder(data_item)
        ]
        return current_keys

    def _copy_to_latest_file_prefix(self, data_item: S3Config, keys: list) -> List:
        destination_keys = []
        for key in keys:
            destination_key = os.path.join(str(data_item.latest_file_prefix), os.path.basename(key))
            self.s3hook.copy(
                source_bucket_name=data_item.bucket,
                dest_bucket_name=data_item.bucket,
                source_bucket_key=key,
                dest_bucket_key=destination_key,
            )
            # destination_keys.append(self.s3hook.list_keys(data_item.bucket, destination_key))
            destination_keys.append(destination_key)
        return destination_keys

    def _clean_up_failed_files(self, keys: List, data_bucket_name: str, prefix: str) -> None:
        """
        Clean up data that was left in the datalake working prefix due to previous failed run.
        asana task:https://app.asana.com/0/inbox/1192059890948040/1203429266179803/1203482540444851
        :param keys: List of failed keys
        :param data_bucket_name: the name of the data bucket
        :return:
        """
        # The date and the timestamp will be the same
        # This will help us identify when was the failed file created in the original prefix
        for key in keys:
            if "/working/" in prefix:
                failed_prefix = prefix.replace("/working", "/failed", 1)
                failed_key = key.replace(f"{prefix}", f"{failed_prefix}", 1)
                self.logger.info(f"move {key} from the previous failed job to {failed_key}")
                self.s3hook.copy(key, failed_key, data_bucket_name, data_bucket_name)
                self.s3hook.delete_objects(data_bucket_name, key)
            else:
                self.logger.info(f"Prefix {prefix} doesn't contain the word 'working'")
