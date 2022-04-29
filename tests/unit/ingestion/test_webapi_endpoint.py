import json
import os
import pathlib
import responses
import yaml
from datetime import datetime
from freezegun import freeze_time
from unittest import TestCase, mock

from dengbase.ingestion.connector.base_connector import extract_data
from dengbase.ingestion.endpoint import PipelineExecutionAttribute
from dengbase.ingestion.format.web import WebApiConfig
from dengbase.ingestion.webapi_endpoint import WebApiEndPoint
from tests.unit.ingestion.dummy_end_point import DummyTarget


@responses.activate
@mock.patch.dict(os.environ, {"OTAINSIGHT_TOKEN": "mock_token"})
@freeze_time("2021-03-04")
def test_build_data_cache(otainsight_hotels_data, otainsight_rates_data):

    path = pathlib.Path(__file__).parent

    with open(os.path.join(path, "config/otainsight_to_s3.yaml"), "r") as f:
        config = yaml.safe_load(f)

    utcnow = datetime.utcnow()
    webapi = WebApiEndPoint(config, PipelineExecutionAttribute(utcnow, "", "dev", "uuid"), "source")

    responses.add(
        responses.GET,
        "https://api.otainsight.com/v3/hotels",
        json=otainsight_hotels_data,
        status=200,
    )

    responses.add(
        responses.GET,
        "https://api.otainsight.com/v3/rates/",
        json=otainsight_rates_data,
        status=200,
    )

    dummy = DummyTarget()
    webapi.collect_data_and_transfer_to(dummy)

    assert len(webapi.data_cache["rates"][145157]) == 48
    assert len(webapi.data_cache["rates"][145150]) == 48

    for key in webapi.data_cache["rates"]:
        [os.remove(path) for path in webapi.data_cache["rates"][key]]

    for key in webapi.data_cache["hotels"]:
        [os.remove(path) for path in webapi.data_cache["hotels"][key]]


class TestProcoreEndpoint(TestCase):
    @mock.patch.dict(
        os.environ,
        {
            "PROCORE_CLIENT_ID": "test_client_id",
            "PROCORE_CLIENT_SECRET": "test_secret",
            "COMPANY_ID": "test_company_id",
        },
    )
    @freeze_time("2021-03-04")
    def setUp(self):

        path = pathlib.Path(__file__).parent

        with open(os.path.join(path, "config/procore_s3_test.yaml"), "r") as f:
            self.config = yaml.safe_load(f)

        self.utcnow = datetime.utcnow()
        self.procore = WebApiEndPoint(
            self.config, PipelineExecutionAttribute(self.utcnow, "", "dev", "uuid"), "source"
        )

    def test_build_dependency_api_endpoint(self):

        # data_str = """[{ "company": {
        #                     "id": 562949953425320,
        #                     "name": "Sonder" },
        #                   "id": 562949953431498,
        #                   "country_code": "US"},
        #                   {  "company": {
        #                         "id": 562949953425320,
        #                         "name": "Sonder" },
        #                      "id": 562949953510984,
        #                      "country_code": "US"}]
        #           """

        data_str = """[
        {"field": {"project_list_id": 562949953431498}},
        {"field": {"project_list_id": 562949953510984}}
        ]
        """

        data = json.loads(data_str)
        apis = self.procore._build_dependent_api_endpoint(
            data,
            WebApiConfig(
                "project_details",
                self.config["data_items"]["project_details"],
                "source",
            ),
        )

        api_list = list(apis)

        self.assertTrue(
            api_list[0][1] == "https://api.procore.com/rest/v1.0/projects/562949953431498",
            f"failed test {api_list[0][0]}",
        )
        self.assertTrue(
            api_list[1][1] == "https://api.procore.com/rest/v1.0/projects/562949953510984",
            f"failed test {api_list[1][0]}",
        )

    def test_build_dependency(self):

        parent_of_project_dates = self.procore.dependency.predecessors("project_dates")

        self.assertTrue(parent_of_project_dates, "project_list")

    def test_extract_data(self):

        data_json = """{
              "company": {
                "id": 562949953425320,
                "name": "Sonder"
              },
              "display_name": "AAA - ABCD123 - Test Project",
              "estimated_value": "0.0",
              "id": 100,
              "latitude": 40.0229732
             }"""

        data = json.loads(data_json)
        extracted_item = extract_data(data, "id")
        self.assertTrue(extracted_item == 100, "failed extracting id from data")

        extracted_item = extract_data(data, "company.id")
        self.assertTrue(
            extracted_item == 562949953425320,
            f"failed extracting company.id from data. Extracted_data => {extracted_item}",
        )

        array_data_json = """[{
              "company": {
                "id": 562949953425320,
                "name": "Sonder"
              },
              "display_name": "AAA - ABCD123 - Test Project",
              "estimated_value": "0.0",
              "id": 100,
              "latitude": 40.0229732
             },
             {
              "company": {
                "id": 562949953425320,
                "name": "Sonder"
              },
              "display_name": "AAA - ABCD123 - Test Project",
              "estimated_value": "0.0",
              "id": 200,
              "latitude": 40.0229732
             }]
            """

        data = json.loads(array_data_json)
        extracted_item = [extract_data(i, "id") for i in data]
        self.assertListEqual(
            [100, 200],
            extracted_item,
            f"Failed to extract id from list. Extracted_item => {extracted_item}",
        )
