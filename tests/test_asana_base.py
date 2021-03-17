from asana.error import NoAuthorizationError
from unittest import TestCase, mock

from dengbase.asana_base import AsanaBase
from tests.resources.asana import CUSTOM_FIELDS, CUSTOM_FIELDS_SKIPPED_ENUM, GET_TASK_RESPONSE

ACCESS_TOKEN = "xxxxxxx"
WORKSPACE = "test.testcase.com"

TARGET_WORKSSPACE_RESPONSE = {
    "gid": 12345,
    "name": WORKSPACE,
    "resource_type": "workspace",
}

NON_TARGET_WORKSPACE_RESPONSE = {
    "gid": "123456",
    "name": "Eng",
    "resource_type": "workspace",
}


class TestAsanaBase(TestCase):
    def setUp(self):

        self.workspace_response = (
            NON_TARGET_WORKSPACE_RESPONSE,
            TARGET_WORKSSPACE_RESPONSE,
        )

        self.user_response = {
            "gid": 12345,
            "email": "test@sonder.com",
            "name": "test",
            "photo": {
                "image_21x21": (
                    "https://s3.amazonaws.com/profile_photos/"
                    "1127226885541827.q5BjtIKYQIEIzzNVGzHw_21x21.png"
                ),
                "image_27x27": (
                    "https://s3.amazonaws.com/profile_photos/"
                    "1127226885541827.q5BjtIKYQIEIzzNVGzHw_27x27.png"
                ),
                "image_36x36": (
                    "https://s3.amazonaws.com/profile_photos/"
                    "1127226885541827.q5BjtIKYQIEIzzNVGzHw_36x36.png"
                ),
                "image_60x60": (
                    "https://s3.amazonaws.com/profile_photos/"
                    "1127226885541827.q5BjtIKYQIEIzzNVGzHw_60x60.png"
                ),
                "image_128x128": (
                    "https://s3.amazonaws.com/profile_photos/"
                    "1127226885541827.q5BjtIKYQIEIzzNVGzHw_128x128.png"
                ),
            },
            "resource_type": "user",
            "workspaces": self.workspace_response,
        }

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_init_client(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        hook = AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)
        mock_client.assert_called_once_with(ACCESS_TOKEN)

        self.assertDictEqual(hook._workspace, TARGET_WORKSSPACE_RESPONSE)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_init_client_raises_exception_when_no_matching_workspace_exists(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        workspace_response = [NON_TARGET_WORKSPACE_RESPONSE]
        client.workspaces.find_all.return_value = iter(workspace_response)

        with self.assertRaises(StopIteration):
            AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)

    # temporarily disable this test as it complains the following:
    # lib/python3.7/site-packages/snowflake/connector/ssl_wrap_socket.py:84: AttributeError:
    # 'SSLSocket' object has no attribute 'connection'
    def test_init_client_bad_credentials(self):
        with self.assertRaises(NoAuthorizationError):
            AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_project_in_map(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        hook = AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)

        project_name = "Data Engineering"
        project_id = AsanaBase.project_name_to_id_map[project_name]

        hook.get_tasks_by_project(project_name=project_name)
        client.tasks.find_all.assert_called_once_with(params={"project": project_id})

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_project_not_in_map(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        client.projects.find_by_workspace.return_value = [{"name": "Testing", "id": 12345689}]

        hook = AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)

        project_name = "Testing"

        hook.get_tasks_by_project(project_name=project_name)
        client.tasks.find_all.assert_called_once_with(params={"project": 12345689})
        client.projects.find_by_workspace.assert_called_once_with(workspace=12345)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_project_raises_exception_if_project_does_not_exist(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        client.projects.find_by_workspace.return_value = [{"name": "Testing", "id": 12345689}]

        hook = AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)

        project_name = "ProjectDoesNotExist"

        with self.assertRaises(NameError):
            hook.get_tasks_by_project(project_name=project_name)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_custom_fields(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        gid = 1234
        custom_field_ids = [1121126701493376]
        params = {"param": "param"}
        client.tasks.find_by_id.return_value = GET_TASK_RESPONSE["data"]

        hook = AsanaBase(access_token_env=ACCESS_TOKEN, workspace=WORKSPACE)

        task_custom_fields = hook.get_task_custom_fields(
            gid=gid, custom_field_ids=custom_field_ids, params=params
        )

        client.tasks.find_by_id.assert_called_once_with(gid, params)
        expected_response = [
            {
                "created_by": {
                    "gid": "386418980099518",
                    "name": "Liam Dickson",
                    "resource_type": "user",
                },
                "enabled": True,
                "enum_options": [
                    {
                        "color": "red",
                        "enabled": True,
                        "gid": "1121126701493377",
                        "name": "P0",
                        "resource_type": "enum_option",
                    },
                    {
                        "color": "yellow-orange",
                        "enabled": True,
                        "gid": "1121126701493378",
                        "name": "P1",
                        "resource_type": "enum_option",
                    },
                    {
                        "color": "yellow",
                        "enabled": True,
                        "gid": "1121126701493379",
                        "name": "P2",
                        "resource_type": "enum_option",
                    },
                    {
                        "color": "yellow-green",
                        "enabled": True,
                        "gid": "1156076379922132",
                        "name": "P3",
                        "resource_type": "enum_option",
                    },
                ],
                "enum_value": {
                    "color": "red",
                    "enabled": True,
                    "gid": "1121126701493377",
                    "name": "P0",
                    "resource_type": "enum_option",
                },
                "gid": "1121126701493376",
                "name": "MRO Priority:",
                "resource_subtype": "enum",
                "resource_type": "custom_field",
                "type": "enum",
            }
        ]
        self.assertListEqual(expected_response, task_custom_fields)

    def test_parse_custom_fields_to_value_success(self):

        expected_custom_fields = {
            "sonder-gmail": "tuhin.ghosh@sonder.com",
            "firstname": "Tuhin",
            "lastname": "Ghosh",
            "team": "DS",
            "default-role": "DATA",
        }

        parsed_custom_fields = AsanaBase.parse_custom_field_to_value(CUSTOM_FIELDS)
        self.assertDictEqual(parsed_custom_fields, expected_custom_fields)

    def test_parse_custom_fields_to_value_skipped_enum(self):

        expected_custom_fields = {
            "sonder-gmail": None,
            "firstname": None,
            "lastname": None,
            "team": None,
            "default-role": None,
            "Completion Date": "2019-11-08",
        }

        parsed_custom_fields = AsanaBase.parse_custom_field_to_value(CUSTOM_FIELDS_SKIPPED_ENUM)

        self.assertDictEqual(expected_custom_fields, parsed_custom_fields)
