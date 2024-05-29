"""
Fork of https://github.com/apache/airflow/blob/master/airflow/contrib/operators/sftp_operator.py
"""

import os

from dengbase.base import BaseHook


class SFTPOperation:
    PUT = "put"
    GET = "get"


class SFTPHook(BaseHook):
    """
    SFTPHook for transferring files from remote host to local or vice a versa.
    This hook uses ssh_hook to open sftp transport channel that serve as basis
    for file transfer.
    :param ssh_hook: predefined ssh_hook to use for remote execution.
    :type ssh_hook: ssh_hook
    :param remote_host: remote host to connect (templated)
        Nullable. If provided, it will replace the `remote_host` which was
        defined in `ssh_hook`
    :type remote_host: str
    :param local_filepath: local file path to get or put. (templated)
    :type local_filepath: str
    :param remote_filepath: remote file path to get or put. (templated)
    :type remote_filepath: str
    :param operation: specify operation 'get' or 'put', defaults to put
    :type operation: str
    :param confirm: specify if the SFTP operation should be confirmed, defaults to True
    :type confirm: bool
    :param create_intermediate_dirs: create missing intermediate directories when
        copying from remote to local and vice-versa. Default is False.
        Example: The following task would copy ``file.txt`` to the remote host
        at ``/tmp/tmp1/tmp2/`` while creating ``tmp``,``tmp1`` and ``tmp2`` if they
        don't exist. If the parameter is not passed it would error as the directory
        does not exist. ::
    :type create_intermediate_dirs: bool
    """

    def __init__(self, ssh_hook=None, context=None):
        super().__init__(context=context)

        self.ssh_hook = ssh_hook

    def list_dir(self, dir_path):
        with self.ssh_hook.get_conn() as ssh_client:
            sftp_client = ssh_client.open_sftp()
            dirs = sftp_client.listdir(dir_path)
        return dirs

    def rename(self, old_path: str, new_path: str, create_intermediate_dirs=True) -> None:

        with self.ssh_hook.get_conn() as ssh_client:
            sftp_client = ssh_client.open_sftp()
            remote_folder = os.path.dirname(new_path)
            self.logger.info(f"{remote_folder=}")
            if create_intermediate_dirs:
                _make_intermediate_dirs(
                    sftp_client=sftp_client,
                    remote_directory=remote_folder,
                )
            sftp_client.rename(old_path, new_path)

    def remove(self, path_to_file):
        with self.ssh_hook.get_conn() as ssh_client:
            sftp_client = ssh_client.open_sftp()
            sftp_client.remove(path_to_file)

    def copy(
        self,
        remote_host=None,
        local_filepath=None,
        remote_filepath=None,
        operation=SFTPOperation.PUT,
        confirm=True,
        create_intermediate_dirs=False,
        *args,
        **kwargs,
    ):

        if not (operation.lower() == SFTPOperation.GET or operation.lower() == SFTPOperation.PUT):
            raise TypeError(
                "unsupported operation value {0}, expected {1} or {2}".format(
                    operation, SFTPOperation.GET, SFTPOperation.PUT
                )
            )

        file_msg = None
        try:
            if not self.ssh_hook:
                raise Exception("Cannot operate without ssh_hook .")

            if remote_host is not None:
                self.log.info(
                    "remote_host is provided explicitly. "
                    + "It will replace the remote_host which was defined "
                    + "in ssh_hook ."
                )
                self.ssh_hook.remote_host = remote_host

            with self.ssh_hook.get_conn() as ssh_client:
                sftp_client = ssh_client.open_sftp()
                if operation.lower() == SFTPOperation.GET:
                    local_folder = os.path.dirname(local_filepath)
                    if create_intermediate_dirs:
                        # Create Intermediate Directories if it doesn't exist
                        try:
                            os.makedirs(local_folder)
                        except OSError:
                            if not os.path.isdir(local_folder):
                                raise
                    file_msg = "from {0} to {1}".format(remote_filepath, local_filepath)
                    self.log.info("Starting to transfer %s", file_msg)
                    sftp_client.get(remote_filepath, local_filepath)
                else:
                    remote_folder = os.path.dirname(remote_filepath)
                    if create_intermediate_dirs:
                        _make_intermediate_dirs(
                            sftp_client=sftp_client,
                            remote_directory=remote_folder,
                        )
                    file_msg = "from {0} to {1}".format(local_filepath, remote_filepath)
                    self.log.info("Starting to transfer file %s", file_msg)
                    sftp_client.put(local_filepath, remote_filepath, confirm=confirm)

        except Exception as e:
            raise Exception("Error while transferring {0}, error: {1}".format(file_msg, str(e)))

        return local_filepath


def _make_intermediate_dirs(sftp_client, remote_directory):
    """
    Create all the intermediate directories in a remote host
    :param sftp_client: A Paramiko SFTP client.
    :param remote_directory: Absolute Path of the directory containing the file
    :return:
    """
    if remote_directory == "/":
        sftp_client.chdir("/")
        return
    if remote_directory == "":
        return
    try:
        sftp_client.chdir(remote_directory)
    except OSError:
        dirname, basename = os.path.split(remote_directory.rstrip("/"))
        _make_intermediate_dirs(sftp_client, dirname)
        sftp_client.mkdir(basename)
        sftp_client.chdir(basename)
        return
