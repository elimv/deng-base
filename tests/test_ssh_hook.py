from io import StringIO
from unittest import TestCase, mock

import paramiko

from dengbase.ssh_hook import SSHHook


def generate_key_string(pkey):
    key_fh = StringIO()
    pkey.write_private_key(key_fh)
    key_fh.seek(0)
    key_str = key_fh.read()
    return key_str


TEST_PKEY = paramiko.RSAKey.generate(4096)
TEST_PRIVATE_KEY = generate_key_string(pkey=TEST_PKEY)
BASE_CONFIG = {}


class TestSSHHook(TestCase):
    def setUp(self):
        self.base_patch = mock.patch("dengbase.ssh_hook.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = mock.MagicMock()

    def tearDown(self):
        self.base_patch.stop()

    @mock.patch("dengbase.ssh_hook.paramiko.SSHClient")
    def test_ssh_connection_with_password(self, mocked_ssh):

        hook = SSHHook(
            remote_host="remote_host",
            port="port",
            username="username",
            password="password",
            timeout=10,
            key_file="fake.file",
        )

        with hook.get_conn():
            mocked_ssh.return_value.connect.assert_called_once_with(
                hostname="remote_host",
                username="username",
                password="password",
                key_filename="fake.file",
                timeout=10,
                compress=True,
                port="port",
                sock=None,
            )

    @mock.patch("dengbase.ssh_hook.paramiko.SSHClient")
    def test_ssh_connection_without_password(self, mocked_ssh):

        hook = SSHHook(
            remote_host="remote_host",
            port="port",
            username="username",
            timeout=10,
            key_file="fake.file",
        )

        with hook.get_conn():
            mocked_ssh.return_value.connect.assert_called_once_with(
                hostname="remote_host",
                username="username",
                key_filename="fake.file",
                timeout=10,
                compress=True,
                port="port",
                sock=None,
            )

    @mock.patch("dengbase.ssh_hook.SSHTunnelForwarder")
    def test_tunnel_with_password(
        self,
        mocked_ssh,
    ):

        hook = SSHHook(
            remote_host="remote_host",
            port="port",
            username="username",
            password="password",
            timeout=10,
            key_file="fake.file",
        )

        with hook.get_tunnel(1234):
            mocked_ssh.assert_called_once_with(
                "remote_host",
                ssh_port="port",
                ssh_username="username",
                ssh_password="password",
                ssh_pkey="fake.file",
                ssh_proxy=None,
                local_bind_address=("localhost",),
                remote_bind_address=("localhost", 1234),
                logger=hook.log,
            )

    @mock.patch("dengbase.ssh_hook.SSHTunnelForwarder")
    def test_tunnel_without_password(self, mocked_ssh):

        hook = SSHHook(
            remote_host="remote_host",
            port="port",
            username="username",
            timeout=10,
            key_file="fake.file",
        )

        with hook.get_tunnel(1234):
            mocked_ssh.assert_called_once_with(
                "remote_host",
                ssh_port="port",
                ssh_username="username",
                ssh_pkey="fake.file",
                ssh_proxy=None,
                local_bind_address=("localhost",),
                remote_bind_address=("localhost", 1234),
                host_pkey_directories=[],
                logger=hook.log,
            )
