import os
from unittest import TestCase, mock

from dengbase.sftp_hook import SFTPHook, SFTPOperation, _make_intermediate_dirs
from dengbase.ssh_hook import SSHHook

DEFAULT_ENV = {"CONFIG_ENV": "xxx"}
IS_IN_CIRCLE_CI = os.environ.get("CIRCLE_PROJECT_USERNAME")


class TestSFTPHook(TestCase):
    def setUp(self):
        base_config_patch = mock.patch("dengbase.ssh_hook.Base.config", {})
        self.base_config_patcher = base_config_patch.start()

        base_logger_patch = mock.patch("dengbase.ssh_hook.Base.logger")
        self.base_logger_patcher = base_logger_patch.start()

        self.env_patcher = mock.patch("dengbase.ssh_hook.os.environ", DEFAULT_ENV)
        self.env_patcher.start()

        # resources

        self.test_local_file_path = "test_local_file"
        self.test_remote_file_path = "test_remote_file"
        self.remote_host = "127.0.0.1"
        # https://stackoverflow.com/questions/6313929/how-do-i-open-port-22-in-os-x-10-6-7
        # https://github.com/paramiko/paramiko/issues/340#issuecomment-492448662

    @mock.patch("dengbase.ssh_hook.paramiko.SSHClient")
    def test_put(self, mock_ssh):

        mock_sftp_client = mock_ssh().__enter__().open_sftp.return_value

        ssh_hook = SSHHook(remote_host=self.remote_host)
        sftp_hook = SFTPHook(ssh_hook=ssh_hook)

        confirm = True

        sftp_hook.copy(
            remote_host=self.remote_host,
            local_filepath=self.test_local_file_path,
            remote_filepath=self.test_remote_file_path,
            operation=SFTPOperation.PUT,
            confirm=confirm,
        )
        mock_sftp_client.put.assert_called_once_with(
            self.test_local_file_path, self.test_remote_file_path, confirm=confirm
        )

    @mock.patch("dengbase.ssh_hook.paramiko.SSHClient")
    def test_get(self, mock_ssh):

        mock_sftp_client = mock_ssh().__enter__().open_sftp.return_value

        ssh_hook = SSHHook(remote_host=self.remote_host)
        sftp_hook = SFTPHook(ssh_hook=ssh_hook)

        confirm = True

        sftp_hook.copy(
            remote_host=self.remote_host,
            local_filepath=self.test_local_file_path,
            remote_filepath=self.test_remote_file_path,
            operation=SFTPOperation.GET,
            confirm=confirm,
        )

        mock_sftp_client.get.assert_called_once_with(
            self.test_remote_file_path,
            self.test_local_file_path,
        )
