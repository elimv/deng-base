from unittest import TestCase, mock
from dengbase.asana_base import AsanaBase
from asana.error import NoAuthorizationError


class TestAsanaBase(TestCase):
    def setUp(self):
        self.access_token = "xxxxxxx"
        self.workspace = "test.testcase.com"

        self.workspace_response = (
            {"gid": "123456", "name": "Eng", "resource_type": "workspace"},
            {
                "gid": 12345,
                "name": self.workspace,
                "resource_type": "workspace",
            },
        )

        self.user_response = {
            "gid": 12345,
            "email": "test@sonder.com",
            "name": "test",
            "photo": {
                "image_21x21": "https://s3.amazonaws.com/profile_photos/1127226885541827.q5BjtIKYQIEIzzNVGzHw_21x21.png",
                "image_27x27": "https://s3.amazonaws.com/profile_photos/1127226885541827.q5BjtIKYQIEIzzNVGzHw_27x27.png",
                "image_36x36": "https://s3.amazonaws.com/profile_photos/1127226885541827.q5BjtIKYQIEIzzNVGzHw_36x36.png",
                "image_60x60": "https://s3.amazonaws.com/profile_photos/1127226885541827.q5BjtIKYQIEIzzNVGzHw_60x60.png",
                "image_128x128": "https://s3.amazonaws.com/profile_photos/1127226885541827.q5BjtIKYQIEIzzNVGzHw_128x128.png",
            },
            "resource_type": "user",
            "workspaces": [
                {
                    "gid": 12345,
                    "name": self.workspace,
                    "resource_type": "workspace",
                },
                {
                    "gid": 123456,
                    "name": "Eng",
                    "resource_type": "workspace",
                },
            ],
        }

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_init_client(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        hook = AsanaBase(access_token_env=self.access_token, workspace=self.workspace)
        mock_client.assert_called_once_with(self.access_token)
        self.assertDictEqual(hook._workspace, self.workspace_response[1])

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_init_client_no_workspace(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter([self.workspace_response[0]])

        with self.assertRaises(StopIteration):
            AsanaBase(access_token_env=self.access_token, workspace=self.workspace)

    def test_init_client_bad_credentials(self):
        with self.assertRaises(NoAuthorizationError):
            AsanaBase(access_token_env=self.access_token, workspace=self.workspace)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_project_in_map(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        hook = AsanaBase(access_token_env=self.access_token, workspace=self.workspace)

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

        client.projects.find_by_workspace.return_value = [
            {"name": "Testing", "id": 12345689}
        ]

        hook = AsanaBase(access_token_env=self.access_token, workspace=self.workspace)

        project_name = "Testing"

        hook.get_tasks_by_project(project_name=project_name)
        client.tasks.find_all.assert_called_once_with(params={"project": 12345689})
        client.projects.find_by_workspace.assert_called_once_with(workspace=12345)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_project_does_not_exist(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        client.projects.find_by_workspace.return_value = [
            {"name": "Testing", "id": 12345689}
        ]

        hook = AsanaBase(access_token_env=self.access_token, workspace=self.workspace)

        project_name = "ProjectDoesNotExist"

        with self.assertRaises(NameError):
            hook.get_tasks_by_project(project_name=project_name)

    @mock.patch("dengbase.asana_base.asana.Client.access_token")
    def test_get_task_by_custom_fields(self, mock_client):
        client = mock.MagicMock()
        mock_client.return_value = client

        client.workspaces.find_all.return_value = iter(self.workspace_response)
        client.users.me.return_value = self.user_response

        get_task_response = {
            "gid": "12345",
            "resource_type": "task",
            "name": "Buy catnip",
            "approval_status": "pending",
            "assignee_status": "upcoming",
            "completed": False,
            "completed_at": "2012-02-22T02:06:58.147Z",
            "completed_by": {
                "gid": "12345",
                "resource_type": "user",
                "name": "Greg Sanchez",
            },
            "created_at": "2012-02-22T02:06:58.147Z",
            "dependencies": [{"gid": "12345", "resource_type": "task"}],
            "dependents": [{"gid": "12345", "resource_type": "task"}],
            "due_at": "2019-09-15T02:06:58.147Z",
            "due_on": "2019-09-15",
            "external": {"data": "A blob of information", "gid": "my_gid"},
            "hearted": True,
            "hearts": [
                {
                    "gid": "12345",
                    "user": {
                        "gid": "12345",
                        "resource_type": "user",
                        "name": "Greg Sanchez",
                    },
                }
            ],
            "html_notes": "<body>Mittens <em>really</em> likes the stuff from Humboldt.</body>",
            "is_rendered_as_separator": False,
            "liked": True,
            "likes": [
                {
                    "gid": "12345",
                    "user": {
                        "gid": "12345",
                        "resource_type": "user",
                        "name": "Greg Sanchez",
                    },
                }
            ],
            "memberships": [
                {
                    "project": {
                        "gid": "12345",
                        "resource_type": "project",
                        "name": "Stuff to buy",
                    },
                    "section": {
                        "gid": "12345",
                        "resource_type": "section",
                        "name": "Next Actions",
                    },
                }
            ],
            "modified_at": "2012-02-22T02:06:58.147Z",
            "notes": "Mittens really likes the stuff from Humboldt.",
            "num_hearts": 5,
            "num_likes": 5,
            "num_subtasks": 3,
            "resource_subtype": "default_task",
            "start_on": "2019-09-14",
            "assignee": {
                "gid": "12345",
                "resource_type": "user",
                "name": "Greg Sanchez",
            },
            "custom_fields": [
                {
                    "gid": "12345",
                    "resource_type": "custom_field",
                    "currency_code": "EUR",
                    "custom_label": "gold pieces",
                    "custom_label_position": "suffix",
                    "description": "Development team priority",
                    "enabled": True,
                    "enum_options": [
                        {
                            "gid": "12345",
                            "resource_type": "enum_option",
                            "color": "blue",
                            "enabled": True,
                            "name": "Low",
                        }
                    ],
                    "enum_value": {
                        "gid": "12345",
                        "resource_type": "enum_option",
                        "color": "blue",
                        "enabled": True,
                        "name": "Low",
                    },
                    "format": "custom",
                    "has_notifications_enabled": True,
                    "is_global_to_workspace": True,
                    "name": "Status",
                    "number_value": 5.2,
                    "precision": 2,
                    "resource_subtype": "text",
                    "text_value": "Some Value",
                    "type": "text",
                },
                {
                    "gid": "123456",
                    "resource_type": "custom_field",
                    "currency_code": "EUR",
                    "custom_label": "gold pieces",
                    "custom_label_position": "suffix",
                    "description": "Development team priority",
                    "enabled": True,
                    "enum_options": [
                        {
                            "gid": "12345",
                            "resource_type": "enum_option",
                            "color": "blue",
                            "enabled": True,
                            "name": "Low",
                        }
                    ],
                    "enum_value": {
                        "gid": "12345",
                        "resource_type": "enum_option",
                        "color": "blue",
                        "enabled": True,
                        "name": "Low",
                    },
                    "format": "custom",
                    "has_notifications_enabled": True,
                    "is_global_to_workspace": True,
                    "name": "Status",
                    "number_value": 5.2,
                    "precision": 2,
                    "resource_subtype": "text",
                    "text_value": "Some Value",
                    "type": "text",
                },
            ],
            "followers": [
                {"gid": "12345", "resource_type": "user", "name": "Greg Sanchez"}
            ],
            "parent": {"gid": "12345", "resource_type": "task", "name": "Bug Task"},
            "permalink_url": "https://app.asana.com/0/resource/123456789/list",
            "projects": [
                {"gid": "12345", "resource_type": "project", "name": "Stuff to buy"}
            ],
            "tags": [{"gid": "59746", "name": "Grade A"}],
            "workspace": {
                "gid": "12345",
                "resource_type": "workspace",
                "name": "My Company Workspace",
            },
        }

        gid = 12345
        custom_field_ids = [12345]
        params = {"param": "param"}
        client.tasks.find_by_id.return_value = get_task_response

        hook = AsanaBase(access_token_env=self.access_token, workspace=self.workspace)

        task_custom_fields = hook.get_task_custom_fields(
            gid=gid, custom_field_ids=custom_field_ids, params=params
        )

        client.tasks.find_by_id.assert_called_once_with(gid, params)

        expected_response = [
            {
                "gid": "12345",
                "resource_type": "custom_field",
                "currency_code": "EUR",
                "custom_label": "gold pieces",
                "custom_label_position": "suffix",
                "description": "Development team priority",
                "enabled": True,
                "enum_options": [
                    {
                        "gid": "12345",
                        "resource_type": "enum_option",
                        "color": "blue",
                        "enabled": True,
                        "name": "Low",
                    }
                ],
                "enum_value": {
                    "gid": "12345",
                    "resource_type": "enum_option",
                    "color": "blue",
                    "enabled": True,
                    "name": "Low",
                },
                "format": "custom",
                "has_notifications_enabled": True,
                "is_global_to_workspace": True,
                "name": "Status",
                "number_value": 5.2,
                "precision": 2,
                "resource_subtype": "text",
                "text_value": "Some Value",
                "type": "text",
            }
        ]

        self.assertListEqual(expected_response, task_custom_fields)

    def test_parse_custom_fields_to_value_success(self):
        custom_fields = [
            {
                "gid": "1134349199788709",
                "enabled": True,
                "name": "sonder-gmail",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": "tuhin.ghosh@sonder.com",
                "type": "text",
            },
            {
                "gid": "1134349199788712",
                "enabled": True,
                "name": "firstname",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": "Tuhin",
                "type": "text",
            },
            {
                "gid": "1134349199788715",
                "enabled": True,
                "name": "lastname",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": "Ghosh",
                "type": "text",
            },
            {
                "gid": "1134349199788739",
                "enabled": True,
                "enum_options": [
                    {
                        "gid": "1134349199788740",
                        "color": "green",
                        "enabled": True,
                        "name": "IA",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788741",
                        "color": "red",
                        "enabled": True,
                        "name": "YM",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788742",
                        "color": "orange",
                        "enabled": True,
                        "name": "DS",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788743",
                        "color": "yellow-orange",
                        "enabled": True,
                        "name": "DEng",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788744",
                        "color": "yellow",
                        "enabled": True,
                        "name": "Eng",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788745",
                        "color": "yellow-green",
                        "enabled": True,
                        "name": "BI",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788746",
                        "color": "blue-green",
                        "enabled": True,
                        "name": "Business Operations",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788747",
                        "color": "aqua",
                        "enabled": True,
                        "name": "People",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788748",
                        "color": "blue",
                        "enabled": True,
                        "name": "Other ",
                        "resource_type": "enum_option",
                    },
                ],
                "enum_value": {
                    "gid": "1134349199788742",
                    "color": "orange",
                    "enabled": True,
                    "name": "DS",
                    "resource_type": "enum_option",
                },
                "name": "team",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "enum",
                "resource_type": "custom_field",
                "type": "enum",
            },
            {
                "gid": "1134349199788719",
                "enabled": True,
                "enum_options": [
                    {
                        "gid": "1134349199788720",
                        "color": "green",
                        "enabled": True,
                        "name": "INVESTMENT_ANALYSIS",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788721",
                        "color": "red",
                        "enabled": True,
                        "name": "BI_TEAM",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788722",
                        "color": "orange",
                        "enabled": True,
                        "name": "ENGINEERING",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788723",
                        "color": "yellow-orange",
                        "enabled": True,
                        "name": "DATA",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788724",
                        "color": "yellow",
                        "enabled": True,
                        "name": "BUSINESS_OPS",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788725",
                        "color": "yellow-green",
                        "enabled": True,
                        "name": "YIELD_MANAGEMENT",
                        "resource_type": "enum_option",
                    },
                ],
                "enum_value": {
                    "gid": "1134349199788723",
                    "color": "yellow-orange",
                    "enabled": True,
                    "name": "DATA",
                    "resource_type": "enum_option",
                },
                "name": "default-role",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "enum",
                "resource_type": "custom_field",
                "type": "enum",
            },
        ]
        expected_custom_fields = {
            "sonder-gmail": "tuhin.ghosh@sonder.com",
            "firstname": "Tuhin",
            "lastname": "Ghosh",
            "team": "DS",
            "default-role": "DATA",
        }

        parsed_custom_fields = AsanaBase.parse_custom_field_to_value(custom_fields)
        self.assertDictEqual(parsed_custom_fields, expected_custom_fields)

    def test_parse_custom_fields_to_value_skipped_enum(self):
        custom_fields = [
            {
                "gid": "1134349199788709",
                "enabled": True,
                "name": "sonder-gmail",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": None,
                "type": "text",
            },
            {
                "gid": "1134349199788712",
                "enabled": True,
                "name": "firstname",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": None,
                "type": "text",
            },
            {
                "gid": "1134349199788715",
                "enabled": True,
                "name": "lastname",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": None,
                "type": "text",
            },
            {
                "gid": "1134349199788739",
                "enabled": True,
                "enum_options": [
                    {
                        "gid": "1134349199788740",
                        "color": "green",
                        "enabled": True,
                        "name": "IA",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788741",
                        "color": "red",
                        "enabled": True,
                        "name": "YM",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788742",
                        "color": "orange",
                        "enabled": True,
                        "name": "DS",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788743",
                        "color": "yellow-orange",
                        "enabled": True,
                        "name": "DEng",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788744",
                        "color": "yellow",
                        "enabled": True,
                        "name": "Eng",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788745",
                        "color": "yellow-green",
                        "enabled": True,
                        "name": "BI",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788746",
                        "color": "blue-green",
                        "enabled": True,
                        "name": "Business Operations",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788747",
                        "color": "aqua",
                        "enabled": True,
                        "name": "People",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788748",
                        "color": "blue",
                        "enabled": True,
                        "name": "Other ",
                        "resource_type": "enum_option",
                    },
                ],
                "enum_value": None,
                "name": "team",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "enum",
                "resource_type": "custom_field",
                "type": "enum",
            },
            {
                "gid": "1134349199788719",
                "enabled": True,
                "enum_options": [
                    {
                        "gid": "1134349199788720",
                        "color": "green",
                        "enabled": True,
                        "name": "INVESTMENT_ANALYSIS",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788721",
                        "color": "red",
                        "enabled": True,
                        "name": "BI_TEAM",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788722",
                        "color": "orange",
                        "enabled": True,
                        "name": "ENGINEERING",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788723",
                        "color": "yellow-orange",
                        "enabled": True,
                        "name": "DATA",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788724",
                        "color": "yellow",
                        "enabled": True,
                        "name": "BUSINESS_OPS",
                        "resource_type": "enum_option",
                    },
                    {
                        "gid": "1134349199788725",
                        "color": "yellow-green",
                        "enabled": True,
                        "name": "YIELD_MANAGEMENT",
                        "resource_type": "enum_option",
                    },
                ],
                "enum_value": None,
                "name": "default-role",
                "created_by": {
                    "gid": "1167863032016063",
                    "name": "Prabal Tiwaree",
                    "resource_type": "user",
                },
                "resource_subtype": "enum",
                "resource_type": "custom_field",
                "type": "enum",
            },
            {
                "gid": "608506147389430",
                "enabled": False,
                "name": "Completion Date",
                "created_by": {
                    "gid": "1146882296569990",
                    "name": "Eli Bailey",
                    "resource_type": "user",
                },
                "resource_subtype": "text",
                "resource_type": "custom_field",
                "text_value": "2019-11-08",
                "type": "text",
            },
        ]

        expected_custom_fields = {
            "sonder-gmail": None,
            "firstname": None,
            "lastname": None,
            "team": None,
            "default-role": None,
            "Completion Date": "2019-11-08",
        }

        parsed_custom_fields = AsanaBase.parse_custom_field_to_value(custom_fields)

        self.assertDictEqual(expected_custom_fields, parsed_custom_fields)
