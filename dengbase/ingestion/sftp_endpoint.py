import os
from functools import lru_cache
from pathlib import Path
from typing import Dict

from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.sftp_hook import SFTPHook, SFTPOperation
from dengbase.ssh_hook import SSHHook
from dengbase.util import Util


class SFTPEndPoint(EndPoint):
    ENDPOINT_NAME = "sftp"

    def __init__(self, config: Dict[str, Dict], pipeline_attr: PipelineExecutionAttribute):

        self.logger = Util.get_logger("S3")

        self.config = config["data_item"]

        self.username = os.environ["SFTP_REMOTE_USERNAME"]
        self.password = os.environ["SFTP_REMOTE_PASSWORD"]
        self.host = os.environ["SFTP_REMOTE_HOST"]
        self.key_file = os.environ["SFTP_REMOTE_KEY_FILE"]
        self.pkey = os.environ["SFTP_REMOTE_PKEY"]
        self.port = os.environ.get("SFTP_REMOTE_PORT", 22)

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

    def get_remote_path(self, directory, local_filepath: str) -> str:
        local_file_path = Path(local_filepath)
        directory_path = Path(directory)
        file_name = local_file_path.name
        remote_file_path = directory_path.joinpath(file_name)
        return str(remote_file_path)

    def dump_data(self, data_item_name: str, local_filepath: str) -> None:

        data_item_config = self.config[data_item_name]
        directory = data_item_config["directory"]

        remote_filepath = self.get_remote_path(directory=directory, local_filepath=local_filepath)

        self.hook.copy(
            local_filepath=local_filepath,
            remote_filepath=remote_filepath,
            create_intermediate_dirs=True,
            operation=SFTPOperation.PUT,
            confirm=True,
        )

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        raise NotImplementedError("SFTP has not yet implemented collectData")

    def tear_down(self) -> None:
        pass
