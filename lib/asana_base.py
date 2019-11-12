from abc import ABC, abstractmethod
import asana
from logger import logger
import os


class AsanaBase:
    # TODO: Not sure if this dictionary should live here in the long term
    project_name_to_id_map = {
        'Data Engineering': 1120245603832266,
        'Snowflake Access Requests': 1134349199788706
    }

    def __init__(self, access_token_env, workspace='sonder.com'):
        try:
            self._client = asana.Client.access_token(access_token_env)
            self._me = self._client.users.me()
            logger.info(
                f"Initializing Asana base class for user {self._me['name']}")
            workspaces = self._client.workspaces.find_all()
            self._workspace = next(w for w in workspaces
                                   if w['name'] == workspace)
            logger.info(
                f'Asana client initialized for workspace {self._workspace["name"]}'
            )
        except Exception as e:
            logger.error('Error reading Asana Personal Access Token variable!')
            logger.error(e.args)

    @property
    def client(self):
        return self._client

    def get_tasks_by_project(self, project_name, **params):
        project_id = None
        logger.info('Getting tasks by project')
        if AsanaBase.project_name_to_id_map.get(project_name):
            logger.info(
                f'Found project {project_name} already stored in project_name_to_id_map'
            )
            project_id = AsanaBase.project_name_to_id_map.get(project_name)
        else:
            logger.warning(
                f'Did not find project {project_name} stored in project_name_to_id_map!'
            )
            logger.info(
                f'Retrieving projects from workspace {self._workspace["name"]}'
            )
            # - TODO: Pass in team name to speed it up?
            projects = self._client.projects.find_by_workspace(
                workspace=self._workspace["id"])
            for project in projects:
                if project['name'] == project_name:
                    project_id = project['id']
                    logger.info(
                        f"Found {project_name} in workspace! Its project id is {project_id}! "
                    )
            if not project_id:
                raise NameError(f'Project {project_name} does not exist!')
        try:
            params['project'] = project_id
            tasks = self._client.tasks.find_all(params=params)
        except Exception as e:
            logger.error(
                f'Error finding tasks for project {project_name} and project id {project_id}'
            )
            logger.error(e.args)
            raise
        return tasks

    def get_task_custom_fields(self,
                               gid,
                               custom_field_ids=[],
                               params={},
                               **options):
        try:
            task = self._client.tasks.find_by_id(gid, params, **options)
            logger.info(f'Obtaining custom fields for task gid {gid}')
        except Exception as e:
            logger.error(f'Error finding tasks for gid {gid}')
            logger.error(e.args)
            raise
        print("********************")
        print(task)
        print(type(task))

        if 'custom_fields' in task:
            custom_fields = task['custom_fields']
            custom_fields = [
                c for c in custom_fields if c['id'] in custom_field_ids
            ]
            return custom_fields
        else:
            print("CUSTOM FIELDS ARE MISSING FOR above TASK")
        print("********************")
        return None

    @staticmethod
    def parse_custom_field_to_value(custom_fields):
        custom_field_to_value = {}
        for custom_field in custom_fields:
            if custom_field[
                    'type'] == 'text':  # text based custom field option
                custom_field_to_value[
                    custom_field['name']] = custom_field["text_value"]
            elif custom_field[
                    'type'] == 'enum':  # dropdown custom field option
                custom_field_to_value[
                    custom_field['name']] = custom_field["enum_value"]["name"]
            else:
                logger.warning(
                    "Custom field of type neither text nor enum found for following!"
                )
                print_(json.dumps(custom_field, indent=4))
        return custom_field_to_value
