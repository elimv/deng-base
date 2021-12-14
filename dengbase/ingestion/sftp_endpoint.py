import base64
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Dict

from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.sftp_hook import SFTPHook, SFTPOperation
from dengbase.ssh_hook import SSHHook
from dengbase.util import Util


class SFTPEndPoint(EndPoint):
    ENDPOINT_NAME = "sftp"

    def __init__(
        self, config: Dict[str, Dict], pipeline_attr: PipelineExecutionAttribute, endpoint_type: str
    ):

        self.logger = Util.get_logger("S3")

        self.config = config["data_items"]

        self.username = os.environ["SFTP_REMOTE_USERNAME"]
        self.password = None
        # self.password = os.environ["SFTP_REMOTE_PASSWORD"]
        self.host = os.environ["SFTP_REMOTE_HOST"]
        private_key_contents = os.environ["SFTP_PRIVATE_KEY"]
        private_key_bytes = private_key_contents.encode("ascii")
        key_bytes = base64.b64decode(private_key_bytes)
        private_key = key_bytes.decode("ascii")

        self.key_file = f"sftp_private_key_{str(uuid.uuid4())}"

        with open(self.key_file, "w") as f:
            f.write(private_key)

        self.pkey = None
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
        """
        Collect data from remote sftp host and transfer the data to the target endpoint
        :param target: An endpoint instance representing the target
        :return:
        """

        for data_item_name, data_config in self.config.items():

            files = self.hook.list_dir(data_config["source"]["directory"])

            for file_name in files:
                match_object = re.match(data_config["source"]["pattern"], file_name)
                if match_object is not None:
                    self.logger.info(
                        f"Matched file {file_name} with pattern "
                        f'{data_config["source"]["pattern"]}'
                    )

                    self.hook.copy(
                        self.host,
                        file_name,
                        os.path.join(data_config["source"]["directory"], file_name),
                        SFTPOperation.GET,
                        confirm=False,
                    )

                    target.dump_data(data_item_name, file_name)

                    self.hook.rename(
                        os.path.join(data_config["source"]["directory"], file_name),
                        os.path.join(
                            data_config["source"]["archive_dir"],
                            f"{str(uuid.uuid4())}" f"_{file_name}",
                        ),
                    )

    def clean_up(self) -> None:
        pass
