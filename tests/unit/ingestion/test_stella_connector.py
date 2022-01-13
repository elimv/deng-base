# import json
# import os
# import pathlib
# import yaml
# from datetime import datetime
# from freezegun import freeze_time
# from unittest import TestCase, mock

# from dengbase.ingestion.connector.base_connector import extract_data
from dengbase.ingestion.connector.stella_connector import convert_map_to_array

# from dengbase.ingestion.endpoint import PipelineExecutionAttribute
# from dengbase.ingestion.format.web import WebApiConfig
# from dengbase.ingestion.webapi_endpoint import WebApiEndPoint


def test_convert_map_to_array(raw_stella_survey_data, mocker):

    mocker.patch(
        "dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute",
        return_value=raw_stella_survey_data,
    )

    convert_map_to_array("agent_star_rating", raw_stella_survey_data[0]["answers"])

    assert raw_stella_survey_data[0]["answers"]["agent_star_rating"][
        "dif_selected_options_list"
    ] == [{"integer_value": 5, "option_id": 19586, "option_text": "5"}]

    convert_map_to_array("agent_star_rating", raw_stella_survey_data[1]["answers"])
    assert (
        raw_stella_survey_data[1]["answers"]["agent_star_rating"]["dif_selected_options_list"] == []
    )


def test_fix_qa_data(raw_stella_survey_data, mocker):
    pass
