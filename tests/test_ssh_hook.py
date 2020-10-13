from io import StringIO
from unittest import TestCase, mock

import paramiko

from dengbase.ssh_hook import SSHHook

HELLO_SERVER_CMD = """
import socket, sys
listener = socket.socket()
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(('localhost', 2134))
listener.listen(1)
sys.stdout.write('ready')
sys.stdout.flush()
conn = listener.accept()[0]
conn.sendall(b'hello')
"""


def generate_key_string(pkey):
    key_fh = StringIO()
    pkey.write_private_key(key_fh)
    key_fh.seek(0)
    key_str = key_fh.read()
    return key_str


TEST_PKEY = paramiko.RSAKey.generate(4096)
TEST_PRIVATE_KEY = generate_key_string(pkey=TEST_PKEY)
DEFAULT_ENV = {"CONFIG_ENV": "xxx"}


class TestSSHHook(TestCase):
    def setUp(self):
        base_config_patch = mock.patch("dengbase.ssh_hook.Base.config", {})
        self.base_config_patcher = base_config_patch.start()

        base_logger_patch = mock.patch("dengbase.ssh_hook.Base.logger")
        self.base_logger_patcher = base_logger_patch.start()

        self.env_patcher = mock.patch("dengbase.ssh_hook.os.environ", DEFAULT_ENV)
        self.env_patcher.start()

    def tearDown(self):
        self.base_logger_patcher.stop()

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
