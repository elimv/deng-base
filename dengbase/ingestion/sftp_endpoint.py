import base64
import datetime
import jinja2
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Dict
from urllib.parse import urlparse

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.ingestion.format.sftp import SftpConfig
from dengbase.sftp_hook import SFTPHook, SFTPOperation
from dengbase.ssh_hook import SSHHook
from dengbase.util import Util


class SFTPEndPoint(EndPoint):
    ENDPOINT_NAME = "sftp"

    def __init__(
        self,
        config: Dict[str, Dict],
        pipeline_attr: PipelineExecutionAttribute,
        endpoint_type: str,
    ):

        self.logger = Util.get_logger("Sftp")

        self.config = {}
        self.pipeline_attr = pipeline_attr

        self.username = os.environ["SFTP_REMOTE_USERNAME"]
        self.password = os.environ.get("SFTP_REMOTE_PASSWORD")
        self.host = os.environ["SFTP_REMOTE_HOST"]
        self.key_file = None

        if self.password is None:
            private_key_contents = os.environ["SFTP_PRIVATE_KEY"]
            private_key_bytes = private_key_contents.encode("ascii")
            key_bytes = base64.b64decode(private_key_bytes)
            private_key = key_bytes.decode("ascii")

            self.key_file = f"sftp_private_key_{str(uuid.uuid4())}"

            with open(self.key_file, "w") as f:
                f.write(private_key)

        self.pkey = None
        self.port = os.environ.get("SFTP_REMOTE_PORT", 22)

        data_config = config["data_items"]
        for key, each_config in data_config.items():
            self.config[key] = SftpConfig(key, each_config, endpoint_type)

    @lru_cache()
    def get_hook(self):
        """
        lazy once init of the sftp and ssh hook.
        """
        ssh_hook = SSHHook(
            remote_host=self.host,
            username=self.username,
            password=self.password,
            key_file=self.key_file,
            pkey=self.pkey,
            port=self.port,
        )
        return SFTPHook(ssh_hook=ssh_hook)

    def set_up(self) -> None:
        self.hook = self.get_hook()

    def _get_remote_path(self, directory: str, local_filepath: str) -> str:
        local_file_path = Path(local_filepath)
        directory_path = Path(directory)
        file_name = local_file_path.name
        remote_file_path = directory_path.joinpath(file_name)
        return str(remote_file_path)

    def _expand_filename(self, file_name_template: str):
        environment = jinja2.Environment()
        template = environment.from_string(file_name_template)

        tool = {
            "timedelta": datetime.timedelta,
        }

        return template.render(
            datetime=self.pipeline_attr.utc_now, tool=tool, uuid=str(uuid.uuid4())
        )

    def dump_data(self, data_item_name: str, sonder_filepath: str) -> None:

        data_item_config = self.config[data_item_name]
        file_name_to_send = self._expand_filename(data_item_config.remote_file_name)

        parsed_uri = urlparse(sonder_filepath)

        # if the  sonder_filepath is an object in S3, we download the file first
        if parsed_uri.scheme == "s3":
            s3hook = S3Hook()
            source_bucket = parsed_uri.netloc

            if parsed_uri.path[0] == "/":
                source_key = parsed_uri.path[1:]
            else:
                source_key = parsed_uri.path

            if s3hook.check_for_key(source_key, source_bucket):
                s3hook.download_file(source_bucket, source_key, file_name_to_send)
                self.logger.info(
                    f"File retrieved from {sonder_filepath}, renamed to {file_name_to_send}"
                )
            else:
                raise (ValueError(f"File doesn't exist in location {sonder_filepath}"))
        elif parsed_uri.scheme == "file":
            # rename sonder_filepath to file_name_to_send in current dir
            os.rename(parsed_uri.path, file_name_to_send)
        else:
            raise ValueError("Only local files or S3 file objects are supported")

        remote_filepath = self._get_remote_path(
            directory=data_item_config.remote_directory_name, local_filepath=file_name_to_send
        )

        self.hook.copy(
            local_filepath=file_name_to_send,
            remote_filepath=remote_filepath,
            create_intermediate_dirs=False,
            operation=SFTPOperation.PUT,
            confirm=True,
        )

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        """
        Collect data from remote sftp host and transfer the data to the target endpoint
        :param target: An endpoint instance representing the target
        :return:
        """

        for data_item_name, data_config in self.config.items():

            files = self.hook.list_dir(data_config.remote_directory_name)

            for file_name in files:
                match_object = re.match(data_config.pattern, file_name)
                if match_object is None:
                    self.logger.info(
                        f"{file_name} failed to match {data_config.pattern}, hence not downloaded"
                    )
                else:
                    self.logger.info(
                        f"Matched file {file_name} with pattern " f"{data_config.pattern}"
                    )

                    file_name = self.hook.copy(
                        self.host,
                        file_name,
                        os.path.join(data_config.remote_directory_name, file_name),
                        SFTPOperation.GET,
                        confirm=False,
                    )

                    target.dump_data(data_item_name, file_name)

                    if data_config.move_to is not None:
                        self.logger.info(
                            f"Move remote file from {data_config.remote_directory_name}"
                            f" to {data_config.move_to}"
                        )
                        self.hook.rename(
                            os.path.join(data_config.remote_directory_name, file_name),
                            os.path.join(data_config.move_to, file_name),
                        )

    def clean_up(self) -> None:
        pass
