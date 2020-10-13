import os
from pathlib import Path
from unittest import TestCase, mock

from dengbase.google_api import Drive

DEFAULT_ENV = {"CONFIG_ENV": "xxx"}
ACCESS_TOKEN = '{"access_token": "access_token", "client_id": "client_id", "client_secret": "client_secret","refresh_token": "refresh_token", "token_expiry": "token_expiry", "token_uri": "token_uri", "user_agent": "user_agent", "invalid": "False"}'


class TestGoogleApiHook(TestCase):
    def setUp(self):
        base_config_patch = mock.patch("dengbase.google_api.Base.config", {})
        self.base_config_patcher = base_config_patch.start()

        base_logger_patch = mock.patch("dengbase.google_api.Base.logger")
        self.base_logger_patcher = base_logger_patch.start()

        self.env_patcher = mock.patch("dengbase.google_api.os.environ", DEFAULT_ENV)
        self.env_patcher.start()

        self.access_token_file = "/tmp/access_token_file.json"
        Path(self.access_token_file).touch()

        self.client_secrets = "/tmp/client_secrets.json"
        Path(self.client_secrets).touch()

        self.local_file_path = "/tmp/local_file"

        self.oauth_scope = "https://www.googleapis.com/auth/drive"

        self.hook = Drive(
            client_secrets=self.client_secrets, access_token_file=self.access_token_file
        )

    def tearDown(self):
        self.base_logger_patcher.stop()
        Path(self.access_token_file).unlink()
        Path(self.client_secrets).unlink()

    def test_default_init(self):
        hook = Drive()

        client_secrets = "/var/src/deng-base/.ssh/goog_client_secrets.json"
        access_token_file = "/var/src/deng-base/.ssh/goog_access_token.json"

        self.assertEqual(client_secrets, hook.client_secrets)
        self.assertEqual(access_token_file, hook.access_token_file)

    @mock.patch("dengbase.google_api.input")
    @mock.patch("dengbase.google_api.open", new_callable=mock.mock_open)
    @mock.patch("dengbase.google_api.client.flow_from_clientsecrets")
    def test_perform_oauth2_auth_flow(self, mock_client_secrets, mock_open, mock_input):
        mock_flow = mock.MagicMock()
        mock_credentials = mock.MagicMock()
        mock_credentials.to_json.return_value = ACCESS_TOKEN
        mock_flow.step2_exchange.return_value = mock_credentials
        mock_client_secrets.return_value = mock_flow

        VERIFICATION = "verfication"
        mock_input.return_value = VERIFICATION

        self.hook.perform_oauth2_auth_flow()

        mock_client_secrets.assert_called_once_with(
            self.client_secrets, self.oauth_scope
        )

        mock_flow.step1_get_authorize_url.assert_called_once()
        mock_flow.step2_exchange.assert_called_once_with(VERIFICATION)

        mock_credentials.to_json.assert_called_once()

        mock_open.assert_called_once_with(self.access_token_file, "w+")
        mock_handle = mock_open()
        mock_handle.write.assert_called_once()

    @mock.patch(
        "dengbase.google_api.open",
        new_callable=mock.mock_open,
        read_data=ACCESS_TOKEN,
    )
    @mock.patch("dengbase.google_api.googleapiclient.discovery.build")
    @mock.patch("dengbase.google_api.httplib2.Http")
    def test_ret_service_handler(self, mock_http, mock_build, mock_open):
        http_handler = mock_http()
        self.hook.ret_service_handler()

        mock_open.assert_called_once_with(self.access_token_file, "r")
        mock_build.assert_called_once_with("drive", "v3", http=http_handler)

    def test_ret_team_drive_id_exist(self):
        response = {
            "teamDrives": [
                {"name": "xy", "id": "zzy"},
                {"name": "foo", "id": "bar"},
            ]
        }
        mock_service = mock.MagicMock()
        mock_service.teamdrives.return_value.list.return_value.execute.return_value = (
            response
        )

        self.assertEqual(self.hook.ret_team_drive_id(mock_service, "foo"), "bar")

    def test_ret_team_drive_id_not_exist(self):
        response = {
            "teamDrives": [
                {"name": "xy", "id": "zzy"},
                {"name": "foo", "id": "bar"},
            ]
        }
        mock_service = mock.MagicMock()
        mock_service.teamdrives.return_value.list.return_value.execute.return_value = (
            response
        )

        self.assertEqual(self.hook.ret_team_drive_id(mock_service, "doot"), None)

    def test_ret_team_drive_file_id_single_parent(self):
        response = {
            "files": [
                {"name": "xy", "id": "zzy"},
                {"name": "foo", "id": "bar"},
            ]
        }

        mock_service = mock.MagicMock()
        mock_service.files.return_value.list.return_value.execute.return_value = (
            response
        )

        file_id = self.hook.ret_team_drive_file_id(
            service=mock_service, team_drive_id=1, file_name="foo", parent_folder_id=1
        )

        query = "'1' in parents"

        mock_service.files.return_value.list.assert_called_once_with(
            supportsTeamDrives=True,
            includeTeamDriveItems=True,
            teamDriveId=1,
            corpora="teamDrive",
            q=query,
            pageToken=None,
        )

        self.assertEqual(file_id, "bar")

    def test_ret_team_drive_file_id_single_no_parent_exists(self):
        response = {
            "files": [
                {"name": "xy", "id": "zzy"},
                {"name": "foo", "id": "bar"},
            ]
        }

        mock_service = mock.MagicMock()
        mock_service.files.return_value.list.return_value.execute.return_value = (
            response
        )

        file_id = self.hook.ret_team_drive_file_id(
            service=mock_service, team_drive_id=1, file_name="foo"
        )

        mock_service.files.return_value.list.assert_called_once_with(
            supportsTeamDrives=True,
            includeTeamDriveItems=True,
            teamDriveId=1,
            corpora="teamDrive",
            q=None,
            pageToken=None,
        )

        self.assertEqual(file_id, "bar")

    def test_ret_team_drive_file_id_single_no_parent_not_exists(self):
        response = {
            "files": [
                {"name": "xy", "id": "zzy"},
                {"name": "foo", "id": "bar"},
            ]
        }

        mock_service = mock.MagicMock()
        mock_service.files.return_value.list.return_value.execute.return_value = (
            response
        )

        file_id = self.hook.ret_team_drive_file_id(
            service=mock_service, team_drive_id=1, file_name="doot"
        )

        mock_service.files.return_value.list.assert_called_once_with(
            supportsTeamDrives=True,
            includeTeamDriveItems=True,
            teamDriveId=1,
            corpora="teamDrive",
            q=None,
            pageToken=None,
        )

        self.assertEqual(file_id, None)

    def test_ret_team_drive_file_id_pagination_no_parent_exists(self):
        responses = [
            {
                "files": [
                    {"name": "xy", "id": "zzy"},
                    {"name": "foo", "id": "bar"},
                ],
                "nextPageToken": "nextPageToken",
            },
            {
                "files": [
                    {"name": "doot", "id": "moot"},
                    {"name": "soot", "id": "toot"},
                ]
            },
        ]

        mock_service = mock.MagicMock()
        mock_execute = mock_service.files.return_value.list.return_value.execute
        mock_execute.side_effect = responses

        file_id = self.hook.ret_team_drive_file_id(
            service=mock_service, team_drive_id=1, file_name="doot"
        )

        self.assertEqual(file_id, "moot")
        self.assertEqual(mock_execute.call_count, 2)

    def test_ret_team_drive_file_id_pagination_no_parent_not_exists(self):
        responses = [
            {
                "files": [
                    {"name": "xy", "id": "zzy"},
                    {"name": "foo", "id": "bar"},
                ],
                "nextPageToken": "nextPageToken",
            },
            {
                "files": [
                    {"name": "doot", "id": "moot"},
                    {"name": "soot", "id": "toot"},
                ]
            },
        ]

        mock_service = mock.MagicMock()
        mock_service.files.return_value.list.return_value.execute.side_effect = (
            responses
        )

        file_id = self.hook.ret_team_drive_file_id(
            service=mock_service, team_drive_id=1, file_name="root"
        )

        self.assertEqual(file_id, None)

    @mock.patch("dengbase.google_api.googleapiclient.http.MediaFileUpload")
    def test_upload_file_to_drive(self, mock_upload):
        file_metadata = {
            "name": "name",
            "description": "description",
            "teamDriveId": 1,
            "folderId": 1,
            "upload_file": "upload_file",
            "mimetype": "mimetype",
        }

        mock_service = mock.MagicMock()
        mock_media_body = mock.MagicMock()
        mock_upload.return_value = mock_media_body

        self.hook.upload_file_to_drive(mock_service, file_metadata)

        mock_upload.assert_called_once_with(
            "upload_file", mimetype="mimetype", resumable=True
        )

        mock_service.files.return_value.create.assert_called_once_with(
            body={
                "name": "name",
                "description": "description",
                "teamDriveId": 1,
                "parents": [1],
            },
            media_body=mock_media_body,
            supportsTeamDrives=True,
        )

        mock_service.files.return_value.create.return_value.execute.assert_called_once()

    @mock.patch("dengbase.google_api.googleapiclient.http.MediaIoBaseDownload")
    def test_download_file_from_drive(self, mock_download):
        mock_service = mock.MagicMock()

        mock_download.return_value.next_chunk.side_effect = [
            (mock.MagicMock(), False),
            (mock.MagicMock(), True),
        ]
        self.hook.download_file_from_drive(mock_service, 1, self.local_file_path)

        self.assertEqual(mock_download.return_value.next_chunk.call_count, 2)
        mock_service.files.return_value.get_media.assert_called_once_with(fileId=1)

    @mock.patch("dengbase.google_api.Drive.ret_team_drive_id")
    def test_ret_search_teamdrive_files_exists(self, mock_drive_id):
        mock_drive_id.return_value = 1
        mock_service = mock.MagicMock()

        team_drive_name = "team_drive_name"
        search = "search"

        responses = [
            {
                "files": [
                    {"name": "a", "id": 1, "parents": ["dad"], "fileExtension": "txt"},
                    {"name": "a", "id": 2, "parents": ["dad"], "fileExtension": "csv"},
                ],
                "nextPageToken": "nextPageToken",
            },
            {
                "files": [
                    {"name": "a", "id": 3, "parents": ["dad"], "fileExtension": "pdf"},
                    {"name": "a", "id": 4, "parents": ["dad"], "fileExtension": "zip"},
                ],
                "nextPageToken": "nextPageToken",
            },
            {
                "files": [
                    {"name": "a", "id": 5, "parents": ["dad"], "fileExtension": "rar"},
                    {"name": "a", "id": 6, "parents": ["dad"], "fileExtension": "csv"},
                ]
            },
        ]

        mock_service.files.return_value.list.return_value.execute.side_effect = (
            responses
        )

        matching_files = self.hook.ret_search_teamdrive_files(
            mock_service, team_drive_name, search
        )

        self.assertEqual(mock_service.files.return_value.list.call_count, 3)
        self.assertEqual(len(matching_files), 2)

    @mock.patch("dengbase.google_api.Drive.ret_team_drive_id")
    def test_ret_search_teamdrive_files_not_exists(self, mock_drive_id):
        mock_drive_id.return_value = 1
        mock_service = mock.MagicMock()

        team_drive_name = "team_drive_name"
        search = "search"

        responses = [
            {
                "files": [
                    {"name": "a", "id": 1, "parents": ["dad"], "fileExtension": "txt"},
                    {"name": "a", "id": 2, "parents": ["dad"], "fileExtension": "tsv"},
                ],
                "nextPageToken": "nextPageToken",
            },
            {
                "files": [
                    {"name": "a", "id": 3, "parents": ["dad"], "fileExtension": "pdf"},
                    {"name": "a", "id": 4, "parents": ["dad"], "fileExtension": "zip"},
                ],
                "nextPageToken": "nextPageToken",
            },
            {
                "files": [
                    {"name": "a", "id": 5, "parents": ["dad"], "fileExtension": "rar"},
                    {"name": "a", "id": 6, "parents": ["dad"], "fileExtension": "mp4"},
                ]
            },
        ]

        mock_service.files.return_value.list.return_value.execute.side_effect = (
            responses
        )

        matching_files = self.hook.ret_search_teamdrive_files(
            mock_service, team_drive_name, search
        )

        self.assertEqual(mock_service.files.return_value.list.call_count, 3)
        self.assertEqual(len(matching_files), 0)

    @mock.patch("dengbase.google_api.Drive.ret_service_handler")
    @mock.patch("dengbase.google_api.Drive.ret_team_drive_id")
    @mock.patch("dengbase.google_api.Drive.ret_team_drive_file_id")
    @mock.patch("dengbase.google_api.Drive.upload_file_to_drive")
    @mock.patch("dengbase.google_api.time.sleep")
    def test_upload_to_gdrive_folder(
        self,
        mock_sleep,
        mock_upload,
        mock_team_drive_file_id,
        mock_drive_id,
        mock_service,
    ):
        mock_team_drive_file_id.return_value = 1
        mock_drive_id.return_value = 1

        self.hook.upload_to_gdrive_folder(
            self.local_file_path, "subfoldername", "description", "team_drive", "folder"
        )

        mock_service.assert_called_once()
        mock_drive_id.assert_called_once_with(mock_service.return_value, "team_drive")
        self.assertEqual(mock_team_drive_file_id.call_count, 3)
        mock_sleep.assert_called_once_with(15)

        mock_upload.assert_called_once_with(
            mock_service.return_value,
            {
                "upload_file": self.local_file_path,
                "mimetype": Drive.MIME_TYPES["stream"],
                "name": os.path.basename(self.local_file_path),
                "teamDriveId": 1,
                "folderId": 1,
                "description": "description",
            },
        )
