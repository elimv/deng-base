from unittest import TestCase, mock

from dengbase.sftp_hook import SFTPHook, SFTPOperation
from dengbase.ssh_hook import SSHHook


class TestSFTPHook(TestCase):
    def setUp(self):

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

    @mock.patch("dengbase.ssh_hook.paramiko.SSHClient")
    def test_remove(self, mock_ssh):
        mock_sftp_client = mock_ssh().__enter__().open_sftp.return_value

        ssh_hook = SSHHook(remote_host=self.remote_host)
        sftp_hook = SFTPHook(ssh_hook=ssh_hook)

        sftp_hook.remove(self.test_remote_file_path)

        mock_sftp_client.remove.assert_called_once_with(self.test_remote_file_path)
