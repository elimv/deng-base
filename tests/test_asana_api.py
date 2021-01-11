import json
from copy import deepcopy
from typing import Any, Dict
from unittest.mock import MagicMock

import pytest
from dengbase.asana_api import Asana, REQUEST_LIMT

from tests.resources.asana import (
    GET_COMMENT_THREAD,
    GET_STORIES_RESPONSE,
    GET_TASK_RESPONSE,
    PAGINATION_RESPONSE,
)

SONDER_GID = Asana.SONDER_GID
BASE_URL = Asana.API_BASE_URL
ACCESS_TOKEN = "xxxxx"
AUTH_HEADERS = {
    "authorization": f"Bearer {ACCESS_TOKEN}",
    "content-type": "application/json",
    "cache-control": "no-cache",
}

BASE_CONFIG = {}


@pytest.fixture
def mocked_request(mocker):
    mocked_request = mocker.patch("dengbase.asana_api.requests.request")
    return mocked_request


def create_pagination_response(is_paginated: bool, response_content):
    if is_paginated:
        pagination_blob = {"next_page": PAGINATION_RESPONSE}
    else:
        pagination_blob = {"next_page": None}

    response_content_copy = deepcopy(response_content)
    paginated_response = {**response_content_copy, **pagination_blob}

    response = MagicMock()
    response.status_code = 200
    response.json.return_value = paginated_response
    return response


def setup_mocked_request_stories(mocked_request, paginated_response_count: int = 5):
    paginated_response = create_pagination_response(
        is_paginated=True, response_content=GET_STORIES_RESPONSE
    )
    successful_response = create_pagination_response(
        is_paginated=False, response_content=GET_STORIES_RESPONSE
    )

    side_effects = [paginated_response] * paginated_response_count + [
        successful_response
    ]

    mocked_request.side_effect = side_effects


@pytest.fixture(autouse=True)
def setup_environment(mocker, monkeypatch, mocked_request):
    mocker.patch("dengbase.asana_api.Base.logger")
    monkeypatch.setenv("CONFIG_ENV", "dev")


@pytest.fixture
def asana_hook(setup_environment):
    asana = Asana(access_token=ACCESS_TOKEN)
    return asana


def test_auth_token(asana_hook):
    assert AUTH_HEADERS == asana_hook.headers


def test_type_ahead(asana_hook, mocked_request):
    query = "query"
    asana_hook.typeahead(query_string=query)

    request_type = "GET"
    expected_url = f"{BASE_URL}/workspaces/{SONDER_GID}/typeahead?{query}"
    mocked_request.assert_called_once_with(
        request_type, expected_url, headers=AUTH_HEADERS
    )


def test_get_project(asana_hook, mocked_request):
    asana_hook.get_project(project_gid=1)

    request_type = "GET"
    expected_url = f"{BASE_URL}/projects/1"
    mocked_request.assert_called_once_with(
        request_type, expected_url, headers=AUTH_HEADERS
    )


def test_get_tasks(asana_hook, mocked_request):
    asana_hook.get_tasks(project_gid=1)

    request_type = "GET"
    expected_url = f"{BASE_URL}/projects/1/tasks"
    mocked_request.assert_called_once_with(
        request_type, expected_url, headers=AUTH_HEADERS
    )


def test_get_stories(asana_hook, mocked_request):
    PAGINATED_RESPONSE_COUNT = 0
    PARAMS = {"limit": REQUEST_LIMT}

    setup_mocked_request_stories(
        mocked_request=mocked_request,
        paginated_response_count=PAGINATED_RESPONSE_COUNT,
    )
    request_type = "GET"
    expected_url = f"{BASE_URL}/tasks/1/stories"

    asana_hook.get_stories(task_gid=1)
    mocked_request.assert_called_once_with(
        request_type, expected_url, headers=AUTH_HEADERS, params=PARAMS
    )


def test_get_stories_paginated(asana_hook, mocked_request):
    PAGINATED_RESPONSE_COUNT = 5
    TOTAL_CALLS = PAGINATED_RESPONSE_COUNT + 1

    setup_mocked_request_stories(
        mocked_request=mocked_request,
        paginated_response_count=PAGINATED_RESPONSE_COUNT,
    )

    asana_hook.get_stories(task_gid=1)
    assert mocked_request.call_count == TOTAL_CALLS


def test_tasks_search(asana_hook, mocked_request):
    query = "query"
    asana_hook.tasks_search(query_string=query)

    request_type = "GET"
    expected_url = f"{BASE_URL}/workspaces/{SONDER_GID}/tasks/search?{query}"
    mocked_request.assert_called_once_with(
        request_type, expected_url, headers=AUTH_HEADERS
    )


def test_add_comment(asana_hook, mocked_request):
    comment = "comment"
    asana_hook.add_comment(task_gid=1, comment=comment)

    request_type = "POST"
    expected_url = f"{BASE_URL}/tasks/1/stories"
    payload = {"data": {"text": comment}}
    payload = json.dumps(payload)
    mocked_request.assert_called_once_with(
        request_type, expected_url, data=payload, headers=AUTH_HEADERS
    )


def test_add_comment_with_quotes_and_new_lines(asana_hook, mocked_request):

    comment = """a multi line comment
with new lines and\" quotes and ends with a new line
"""

    asana_hook.add_comment(task_gid=1, comment=comment)

    request_type = "POST"
    expected_url = f"{BASE_URL}/tasks/1/stories"
    expected_payload = (
        '{"data": {"text": "a multi line comment\n'
        'with new lines and quotes and ends with a new line"}}'
    )

    mocked_request.assert_called_once_with(
        request_type, expected_url, data=expected_payload, headers=AUTH_HEADERS
    )


def test_complete_comment(asana_hook, mocked_request):
    asana_hook.complete_task(task_gid=1)

    request_type = "PUT"
    expected_url = f"{BASE_URL}/tasks/1"
    payload = {"data": {"completed": True}}
    payload = json.dumps(payload)
    mocked_request.assert_called_once_with(
        request_type, expected_url, data=payload, headers=AUTH_HEADERS
    )


def test_ret_cleansed_name_protected(asana_hook):
    name = "date"
    expected = "date_dt"
    assert asana_hook.ret_cleansed_name(name) == expected


def test_ret_cleansed_name(asana_hook):
    name = "Test_String-query"
    expected = "test_string_query"
    assert asana_hook.ret_cleansed_name(name) == expected


def test_ret_comments(asana_hook, mocker):
    mocker.patch(
        "dengbase.asana_api.Asana.get_stories", return_value=GET_STORIES_RESPONSE
    )

    expected_parsed_comments = GET_COMMENT_THREAD
    assert asana_hook.ret_comments(1) == expected_parsed_comments


def test_return_task_fields(asana_hook, mocker):
    mocker.patch("dengbase.asana_api.Asana.get_task", return_value=GET_TASK_RESPONSE)
    parsed_response = {
        "gid": 1234,
        "est__effort": "",
        "mro_priority_": "P0",
        "_priority_": "",
    }

    assert asana_hook.ret_task_fields(1234) == parsed_response


def test_return_task_fields_name(asana_hook, mocker):
    mocker.patch("dengbase.asana_api.Asana.get_task", return_value=GET_TASK_RESPONSE)
    parsed_response = {
        "gid": 1234,
        "name": "Adding OR to Google Tag Manager",
        "est__effort": "",
        "mro_priority_": "P0",
        "_priority_": "",
    }

    assert (
        asana_hook.ret_task_fields(1234, task_data_fields=["name"]) == parsed_response
    )


def test_return_task_fields_missing_key(asana_hook, mocker):
    mocker.patch("dengbase.asana_api.Asana.get_task", return_value=GET_TASK_RESPONSE)
    with pytest.raises(KeyError):
        asana_hook.ret_task_fields(1234, task_data_fields=["fake_field"])
