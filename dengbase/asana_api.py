import re

import requests

from dengbase.base import Base


REQUEST_LIMT = 50


class Asana:
    """Base class for interfacing with Asana"""

    API_BASE_URL = "https://app.asana.com/api/1.0"
    SONDER_GID = "14435158881936"  # onesonder

    def __init__(self, access_token):
        self.base = Base("asana")
        self.gv = self.base.config
        self.log = self.base.logger

        personal_access_token = access_token
        self.url = Asana.API_BASE_URL
        self.headers = {
            "authorization": "Bearer " + personal_access_token,
            "content-type": "application/json",
            "cache-control": "no-cache",
        }

    def typeahead(self, query_string):
        """use typeahead for searching"""
        url = self.url + "/workspaces/%s/typeahead?" % Asana.SONDER_GID
        url = url + query_string
        response = requests.request("GET", url, headers=self.headers)
        # print(response.json)
        return response.json()

    def get_project(self, project_gid):
        """get project details"""
        url = self.url + "/projects/%s" % project_gid
        response = requests.request("GET", url, headers=self.headers)
        # print(response.json)
        return response.json()

    def get_tasks(self, project_gid):
        """get list of tasks"""
        url = self.url + "/projects/%s/tasks" % project_gid
        response = requests.request("GET", url, headers=self.headers)
        # print(response.json)
        return response.json()

    def get_task(self, task_gid):
        """get record for single task"""
        url = self.url + "/tasks/%s" % task_gid
        response = requests.request("GET", url, headers=self.headers)
        # print(response.json)
        return response.json()

    def get_stories(self, task_gid):
        """get stories for single task"""
        url = self.url + "/tasks/%s/stories" % task_gid

        stories = []
        params = {"limit": REQUEST_LIMT}

        while True:
            response = requests.request("GET", url, headers=self.headers, params=params)
            response.raise_for_status()

            try:
                data = response.json()["data"]
            except KeyError:
                raise ValueError("Invalid response received")
            else:
                stories.extend(data)

            # sometimes next_page returns none in the response
            # if there are no more responses

            next_page = response.json().get("next_page")

            if next_page:
                offset_token = next_page["offset"]
                params.update({"offset": offset_token})
            else:
                break

        stories_response = {"data": stories}
        return stories_response

    def tasks_search(self, query_string):
        """search asana tasks"""
        url = self.url + "/workspaces/%s/tasks/search?%s" % (
            Asana.SONDER_GID,
            query_string,
        )
        response = requests.request("GET", url, headers=self.headers)
        # print(response.json)
        return response.json()

    @staticmethod
    def ret_cleansed_name(name):
        """convert to usable name based on typical rules for table or field names"""
        regex = re.compile("[^a-zA-Z0-9]")
        new_name = regex.sub("_", name.lower())
        # replace protected keywords
        if new_name == "date":  # protected keyword
            return "date_dt"
        else:
            return new_name

    def ret_task_fields(self, task_gid, task_data_fields=None):
        """return as hash list of fields"""
        task = self.get_task(task_gid)
        # print(task)
        values = {"gid": task_gid}
        if task_data_fields:
            for data_field in task_data_fields:
                cleansed_field = (
                    str(task["data"][data_field]).replace('"', "").replace("'", "")
                )
                values.update({data_field: cleansed_field})
        for field in task["data"]["custom_fields"]:
            field_name = self.ret_cleansed_name(field["name"].lower())
            if field is None:
                values[field_name] = ""
            elif "enum_value" in field.keys():
                if field["enum_value"] is None:
                    values[field_name] = ""
                else:
                    if field["enum_value"]["name"] is None:
                        values[field_name] = ""
                    else:
                        values[field_name] = (
                            field["enum_value"]["name"]
                            .replace('"', "")
                            .replace("'", "")
                        )
            elif "text_value" in field.keys():
                if field["text_value"] is None:
                    values[field_name] = ""
                else:
                    values[field_name] = (
                        field["text_value"].replace('"', "").replace("'", "")
                    )
            else:
                values[field_name] = ""
            if values[field_name] is None:
                values[field_name] = ""
        return values

    def ret_comments(self, task_gid):
        """return all comments in task as list of hashes"""
        stories = self.get_stories(task_gid)
        comments = []
        for story in stories["data"]:
            comment = {}
            if story["type"] == "comment":
                comment["created_at"] = story["created_at"]
                comment["created_by"] = story["created_by"]["name"]
                comment["text"] = story["text"]
                comments.append(comment)
        return comments

    def add_comment(self, task_gid, comment):
        """add a comment to the task"""
        url = self.url + "/tasks/%s/stories" % task_gid
        payload = '{"data": {"text": "%s"}}' % comment.replace('"', "").strip("\n")
        # print(payload)
        response = requests.request("POST", url, data=payload, headers=self.headers)
        # print(response.json())
        return response.json()

    def complete_task(self, task_gid):
        """set task status to completed"""
        url = self.url + "/tasks/%s" % task_gid
        payload = '{"data": {"completed": true}}'
        response = requests.request("PUT", url, data=payload, headers=self.headers)
        # response = requests.request("PUT", url, headers=self.headers)
        print(response.json())
        return response.json()
