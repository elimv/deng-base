# import os
# from pathlib import Path
# from unittest import TestCase, mock

# from dengbase.sftp_hook import SFTPHook, SFTPOperation
# from dengbase.ssh_hook import SSHHook

# DEFAULT_ENV = {"CONFIG_ENV": "xxx"}
# IS_IN_CIRCLE_CI = os.environ.get("CIRCLE_PROJECT_USERNAME")


# class TestSFTPHook(TestCase):
#     def setUp(self):
#         base_config_patch = mock.patch("dengbase.ssh_hook.Base.config", {})
#         self.base_config_patcher = base_config_patch.start()

#         base_logger_patch = mock.patch("dengbase.ssh_hook.Base.logger")
#         self.base_logger_patcher = base_logger_patch.start()

#         self.env_patcher = mock.patch("dengbase.ssh_hook.os.environ", DEFAULT_ENV)
#         self.env_patcher.start()

#         # resources

#         self.test_dir = "/tmp"
#         self.test_local_dir = "/tmp/local"
#         self.test_remote_dir = "/tmp/remote"

#         self.test_local_filename = "test_local_file"
#         self.test_remote_filename = "test_remote_file"

#         self.test_local_filepath = f"{self.test_dir}/{self.test_local_filename}"

#         self.test_local_filepath_int_dir = (
#             f"{self.test_local_dir}/{self.test_local_filename}"
#         )

#         self.test_remote_filepath = f"{self.test_dir}/{self.test_remote_filename}"

#         self.test_remote_filepath_int_dir = (
#             f"{self.test_remote_dir}/{self.test_remote_filename}"
#         )

#         self.remote_host = "127.0.0.1"
#         # https://stackoverflow.com/questions/6313929/how-do-i-open-port-22-in-os-x-10-6-7
#         # https://github.com/paramiko/paramiko/issues/340#issuecomment-492448662

#         if IS_IN_CIRCLE_CI:
#             self.ssh_hook = SSHHook(
#                 remote_host=self.remote_host, username="foo", password="bar"
#             )
#             self.sftp_hook = SFTPHook(ssh_hook=self.ssh_hook)
#         else:

#             self.ssh_hook = SSHHook(
#                 remote_host=self.remote_host,
#             )
#             self.sftp_hook = SFTPHook(ssh_hook=self.ssh_hook)

#         self.files_in_remote_dir = ["a.txt", "b.txt", "c.txt"]

#         Path(self.test_dir).mkdir(parents=True, exist_ok=True)

#     def delete_local_resource(self):
#         if os.path.exists(self.test_local_filepath):
#             os.remove(self.test_local_filepath)
#         if os.path.exists(self.test_local_filepath_int_dir):
#             os.remove(self.test_local_filepath_int_dir)
#         if os.path.exists(self.test_local_dir):
#             os.rmdir(self.test_local_dir)

#         for f in self.files_in_remote_dir:
#             os.path.exists(f)

#     def delete_remote_resource(self):
#         with self.ssh_hook.get_conn() as ssh_client:
#             ssh_client.exec_command(f"rm -rf {self.test_remote_dir}")
#             ssh_client.exec_command(f"rm -f {self.test_remote_filepath}")

#     def tearDown(self):
#         self.base_logger_patcher.stop()
#         self.delete_local_resource()
#         self.delete_remote_resource()

#     def test_file_transfer_no_intermediate_dir_error_put(self):
#         test_local_file_content = (
#             b"This is local file content \n which is multiline "
#             b"continuing....with other character\nanother line here \n this is last line"
#         )
#         # create a test file locally
#         with open(self.test_local_filepath, "wb") as f:
#             f.write(test_local_file_content)

#         with self.assertRaises(Exception) as error:
#             self.sftp_hook.copy(
#                 remote_host=self.remote_host,
#                 local_filepath=self.test_local_filepath,
#                 remote_filepath=self.test_remote_filepath_int_dir,
#                 operation=SFTPOperation.PUT,
#                 create_intermediate_dirs=False,
#             )

#         self.assertIn("No such file", str(error.exception))

#     def test_file_transfer_intermediate_dir_put(self):
#         test_local_file_content = (
#             b"This is local file content \n which is multiline "
#             b"continuing....with other character\nanother line here \n this is last line"
#         )
#         # create a test file locally
#         Path(self.test_local_dir).mkdir(parents=True)
#         with open(self.test_local_filepath, "wb") as f:
#             f.write(test_local_file_content)

#         self.sftp_hook.copy(
#             remote_host=self.remote_host,
#             local_filepath=self.test_local_filepath,
#             remote_filepath=self.test_remote_filepath_int_dir,
#             operation=SFTPOperation.PUT,
#             create_intermediate_dirs=True,
#         )

#         with self.ssh_hook.get_conn() as ssh_client:
#             _, stdout, _ = ssh_client.exec_command(
#                 f"cat {self.test_remote_filepath_int_dir}"
#             )
#             remote_file_content = stdout.read()

#         self.assertEqual(remote_file_content, test_local_file_content)

#     def test_file_transfer_put(self):
#         test_local_file_content = (
#             b"This is local file content \n which is multiline "
#             b"continuing....with other character\nanother line here \n this is last line"
#         )
#         # create a test file locally
#         with open(self.test_local_filepath, "wb") as f:
#             f.write(test_local_file_content)

#         # put test file to remote
#         self.sftp_hook.copy(
#             remote_host=self.remote_host,
#             local_filepath=self.test_local_filepath,
#             remote_filepath=self.test_remote_filepath,
#             operation=SFTPOperation.PUT,
#             create_intermediate_dirs=True,
#         )

#         with self.ssh_hook.get_conn() as ssh_client:
#             _, stdout, _ = ssh_client.exec_command(f"cat {self.test_remote_filepath}")
#             remote_file_content = stdout.read()

#         self.assertEqual(remote_file_content, test_local_file_content)

#     def test_file_transfer_no_intermediate_dir_error_get(self):
#         test_remote_file_content = (
#             b"This is local file content \n which is multiline "
#             b"continuing....with other character\nanother line here \n this is last line"
#         )
#         with self.ssh_hook.get_conn() as ssh_client:
#             ssh_client.exec_command(f"mkdir -p {self.test_remote_dir}")
#             ssh_client.exec_command(
#                 f"echo '{test_remote_file_content}' > {self.test_remote_filepath}"
#             )

#         with self.assertRaises(Exception) as error:
#             self.sftp_hook.copy(
#                 remote_host=self.remote_host,
#                 local_filepath=self.test_local_filepath_int_dir,
#                 remote_filepath=self.test_remote_filepath,
#                 operation=SFTPOperation.GET,
#                 create_intermediate_dirs=False,
#             )

#         self.assertIn("No such file", str(error.exception))

#     def test_file_transfer_intermediate_dir_get(self):
#         test_remote_file_content = (
#             b"This is local file content \n which is multiline "
#             b"continuing....with other character\nanother line here \n this is last line"
#         )
#         with self.ssh_hook.get_conn() as ssh_client:
#             ssh_client.exec_command(f"mkdir -p {self.test_remote_dir}")
#             ssh_client.exec_command(
#                 f"echo '{test_remote_file_content}' > {self.test_remote_filepath}"
#             )

#         self.sftp_hook.copy(
#             remote_host=self.remote_host,
#             local_filepath=self.test_local_filepath_int_dir,
#             remote_filepath=self.test_remote_filepath,
#             operation=SFTPOperation.GET,
#             create_intermediate_dirs=True,
#         )
#         self.assertTrue(os.path.exists(self.test_local_filepath_int_dir))

#     def test_file_transfer_get(self):
#         test_remote_file_content = (
#             "This is remote file content \n which is also multiline "
#             "another line here \n this is last line. EOF"
#         )

#         with self.ssh_hook.get_conn() as ssh_client:
#             ssh_client.exec_command(f"mkdir -p {self.test_dir}")
#             ssh_client.exec_command(
#                 f"echo '{test_remote_file_content}' > {self.test_remote_filepath}"
#             )

#         # put test file to remote
#         self.sftp_hook.copy(
#             remote_host=self.remote_host,
#             local_filepath=self.test_local_filepath,
#             remote_filepath=self.test_remote_filepath,
#             operation=SFTPOperation.GET,
#             create_intermediate_dirs=True,
#         )

#         local_file = Path(self.test_local_filepath)
#         self.assertTrue(local_file.exists())

#         local_file_contents = local_file.read_text().strip()
#         self.assertEqual(local_file_contents, test_remote_file_content)

#     def test_list_remote_dir(self):

#         with self.ssh_hook.get_conn() as ssh_client:
#             ssh_client.exec_command(f"mkdir -p {self.test_remote_dir}")
#             for f in self.files_in_remote_dir:
#                 ssh_client.exec_command(f"touch {self.test_remote_dir}/{f}")

#         files_in_remote_dir = self.sftp_hook.list_dir(self.test_remote_dir)
#         files_in_remote_dir.sort()
#         list_of_files_in_remote_dir = sorted(self.files_in_remote_dir)

#         self.assertListEqual(files_in_remote_dir, list_of_files_in_remote_dir)
