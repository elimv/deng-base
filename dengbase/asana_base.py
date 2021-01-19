import asana
import json

from dengbase.base import BaseHook


class AsanaBase(BaseHook):
    # TODO: Not sure if this dictionary should live here in the long term
    project_name_to_id_map = {
        "Data Engineering": 1120245603832266,
        "Snowflake Access Requests": 1134349199788706,
    }

    def __init__(self, access_token_env, workspace="sonder.com", context=None):
        super().__init__(context=context)

        self._client = asana.Client.access_token(access_token_env)
        self._me = self._client.users.me()
        self.log.info(f"Initializing Asana base class for user {self._me['name']}")
        workspaces = self._client.workspaces.find_all()
        self._workspace = next(w for w in workspaces if w["name"] == workspace)
        self.log.info(
            f'Asana client initialized for workspace {self._workspace["name"]}'
        )

    @property
    def client(self):
        return self._client

    @property
    def workspace_id(self):
        # in old code it was by id, I can't find any documentation for previous asana versions
        # I strongly believe it should have been gid
        try:
            workspace_id = self._workspace["id"]
        except KeyError:
            workspace_id = self._workspace["gid"]
        return workspace_id

    def get_tasks_by_project(self, project_name, **params):
        project_id = None
        self.log.info("Getting tasks by project")
        if AsanaBase.project_name_to_id_map.get(project_name):
            self.log.info(
                f"Found project {project_name} already stored in project_name_to_id_map"
            )
            project_id = AsanaBase.project_name_to_id_map.get(project_name)
        else:
            self.log.warning(
                f"Did not find project {project_name} stored in project_name_to_id_map!"
            )
            self.log.info(
                f'Retrieving projects from workspace {self._workspace["name"]}'
            )
            # - TODO: Pass in team name to speed it up?
            projects = self._client.projects.find_by_workspace(
                workspace=self.workspace_id
            )
            for project in projects:
                if project["name"] == project_name:

                    project_id = project["id"]
                    self.log.info(
                        f"Found {project_name} in workspace! Its project id is {project_id}! "
                    )
            if not project_id:
                raise NameError(f"Project {project_name} does not exist!")
        try:
            params["project"] = project_id
            tasks = self._client.tasks.find_all(params=params)
        except Exception as e:
            self.log.error(
                f"Error finding tasks for project {project_name} and project id {project_id}"
            )
            self.log.error(e.args)
            raise
        return tasks

    def get_task_custom_fields(
        self, gid, custom_field_ids=None, params=None, **options
    ):
        if custom_field_ids is None:
            custom_field_ids = []

        if params is None:
            params = {}

        try:
            task = self._client.tasks.find_by_id(gid, params, **options)
            self.log.info(f"Obtaining custom fields for task gid {gid}")
        except Exception as e:
            self.log.error(f"Error finding tasks for gid {gid}")
            self.log.error(e.args)
            self.log.error(e)
            raise

        custom_fields = task["custom_fields"]
        self.log.info(custom_fields)
        self.log.info(custom_field_ids)
        custom_fields = [c for c in custom_fields if int(c["gid"]) in custom_field_ids]
        return custom_fields

    @staticmethod
    def parse_custom_field_to_value(custom_fields):
        custom_field_to_value = {}
        for custom_field in custom_fields:
            if custom_field["type"] == "text":  # text based custom field option
                custom_field_to_value[custom_field["name"]] = custom_field["text_value"]
            elif custom_field["type"] == "enum":  # dropdown custom field option
                value = custom_field["enum_value"]
                # enum custom fields may not necessairly be filled out, i.e can be None
                if value is None:
                    custom_field_to_value[custom_field["name"]] = value
                else:
                    custom_field_to_value[custom_field["name"]] = value["name"]
            else:
                print(json.dumps(custom_field, indent=4))
        return custom_field_to_value
