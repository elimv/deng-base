import json
import os
import pytest
import responses
import tenacity
from unittest import mock

from dengbase.ingestion.connector.stella_connector import (
    StellaConnector,
    convert_map_to_array,
    fix_qa_data,
)


@responses.activate
@mock.patch.dict(os.environ, {"STELLA_API_KEY": "Api_Key", "STELLA_SECRET": "Stella_secret"})
def test_retrieve_data(raw_stella_survey_data):

    connector = StellaConnector()
    connector.authenticate()

    responses.add(
        responses.GET,
        "https://api.stellaconnect.net/v2/data",
        json=raw_stella_survey_data,
        status=200,
    )
    responses.add(responses.GET, "https://api.stellaconnect.net/v2/data", json=[], status=200)

    file_name = connector.retrieve_data(
        "response", "https://api.stellaconnect.net/v2/data", {"after": "0"}, None
    )

    with open(file_name, "r") as f:
        data = json.load(f)

    os.remove(file_name)

    assert len(data) == 2
    assert data[0]["uuid"] == "234da7d5-5d27-412c-88cc-5a97c6b28266"
    assert data[1]["uuid"] == "6349f92f-a469-4bf6-a1ec-92aca3174da0"


@responses.activate
@mock.patch.dict(os.environ, {"STELLA_API_KEY": "Api_Key", "STELLA_SECRET": "Stella_secret"})
def test_retrieve_data_no_params(raw_stella_survey_data, mocker):
    mocker.patch(
        "dengbase.ingestion.connector.stella_connector.StellaConnector._get_max_sequence_id",
        return_value=26414749626674,
    )

    connector = StellaConnector()
    connector.authenticate()

    responses.add(responses.GET, "https://api.stellaconnect.net/v2/data", json=[], status=200)

    file_name = connector.retrieve_data("response", "https://api.stellaconnect.net/v2/data", {}, {})

    with open(file_name, "r") as f:
        data = json.load(f)

    os.remove(file_name)

    assert len(data) == 0


@mock.patch.dict(
    os.environ,
    {"STELLA_API_KEY": "Api_Key", "STELLA_SECRET": "Stella_secret", "DESTINATION_DATABASE": "dwh"},
)
def test_get_max_sequence_id(mocker):

    connector = StellaConnector()
    connector.authenticate()

    mocker.patch(
        "dengbase.ingestion.connector.stella_connector.SonderSnowflake.ret_query",
        return_value=[{"MAX_SEQUENCE_ID": "12345"}],
    )

    sequence_id = connector._get_max_sequence_id("table")
    assert sequence_id == "12345"


def test_convert_map_to_array_non_zero_selected_options(raw_stella_survey_data):
    convert_map_to_array("agent_star_rating", raw_stella_survey_data[0]["answers"])

    assert raw_stella_survey_data[0]["answers"]["agent_star_rating"][
        "dif_selected_options_list"
    ] == [{"integer_value": 5, "option_id": 19586, "option_text": "5"}]


def test_convert_map_to_array_zero_selected_options(raw_stella_survey_data):

    convert_map_to_array("agent_star_rating", raw_stella_survey_data[1]["answers"])
    assert (
        raw_stella_survey_data[1]["answers"]["agent_star_rating"]["dif_selected_options_list"] == []
    )


@responses.activate
@mock.patch.dict(os.environ, {"STELLA_API_KEY": "Api_Key", "STELLA_SECRET": "Stella_secret"})
def test_get_good_response_from_remote_server(raw_stella_survey_data):

    connector = StellaConnector()
    responses.add(
        responses.GET,
        "https://api.stellaconnect.net/v2/data1",
        json=raw_stella_survey_data,
        status=200,
    )

    resp = connector.get_response_from_remote_server(
        "https://api.stellaconnect.net/v2/data1", {}, None
    )

    assert len(resp.json()) == 2
    assert resp.json()[0]["uuid"] == "234da7d5-5d27-412c-88cc-5a97c6b28266"
    assert resp.json()[1]["uuid"] == "6349f92f-a469-4bf6-a1ec-92aca3174da0"


@responses.activate
@mock.patch.dict(os.environ, {"STELLA_API_KEY": "Api_Key", "STELLA_SECRET": "Stella_secret"})
def test_http_error_from_remote_server(raw_stella_survey_data):

    connector = StellaConnector()
    responses.add(
        responses.GET,
        "https://api.stellaconnect.net/v2/data",
        json=raw_stella_survey_data,
        status=404,
    )

    with pytest.raises(tenacity.RetryError):
        connector.get_response_from_remote_server(
            "https://api.stellaconnect.net/v2/data", {"after": "0"}, None
        )


def test_fix_qa_data(raw_stella_qa_data):

    fix_qa_data(raw_stella_qa_data[0])

    assert raw_stella_qa_data[0]["dif_questions_list"] == [
        {
            "question_text": "Convey Empathy",
            "selected_options": {
                "123": {
                    "option_text": "Still " "Developing",
                    "score": 2.0,
                    "selected_option_key": "123",
                }
            },
            "dif_selected_options_list": [
                {"option_text": "Still " "Developing", "score": 2.0, "selected_option_key": "123"}
            ],
        },
        {
            "question_text": "Engage Personably",
            "selected_options": {
                "456": {
                    "option_text": "Still " "Developing",
                    "score": 2.0,
                    "selected_option_key": "456",
                }
            },
            "dif_selected_options_list": [
                {"option_text": "Still " "Developing", "score": 2.0, "selected_option_key": "456"}
            ],
        },
    ]
