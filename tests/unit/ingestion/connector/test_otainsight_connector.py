import json
import os
import responses
from collections import defaultdict
from functools import partial
from unittest import mock

from dengbase.ingestion.connector.otainsight_connector import OtaInsightConnector


@responses.activate
@mock.patch.dict(os.environ, {"OTAINSIGHT_TOKEN": "mock_token"})
def test_retrieve_data(otainsight_hotels_data):

    connector = OtaInsightConnector()

    responses.add(
        responses.GET,
        "https://api.otainsight.com/v3/hotels",
        json=otainsight_hotels_data["hotels"],
        status=200,
    )

    file_name = connector.retrieve_data(
        "response", "https://api.otainsight.com/v3/hotels", {"page": "1", "per_page": "100"}, {}
    )

    with open(file_name, "r") as f:
        data = json.load(f)

    os.remove(file_name)
    assert data[0]["id"] == 3236315
    assert data[1]["id"] == 2992505


@responses.activate
@mock.patch.dict(os.environ, {"OTAINSIGHT_TOKEN": "mock_token"})
def test_resolve_dependent_data(otainsight_hotels_data, otainsight_rates_data):

    connector = OtaInsightConnector()

    defaultlist = partial(defaultdict, list)
    data_cache: defaultdict = defaultdict(defaultlist)

    responses.add(
        responses.GET,
        "https://api.otainsight.com/v3/hotels",
        json=otainsight_hotels_data["hotels"],
        status=200,
    )

    file_name = connector.retrieve_data(
        "response", "https://api.otainsight.com/v3/hotels", {"page": "1", "per_page": "100"}, {}
    )

    data_cache["hotels"]["root"].append(file_name)
    resolved_data, keys = connector.resolve_dependent_data(
        ["hotels"], data_cache, {"hotels": "subscription_id"}, "rates"
    )

    assert resolved_data == [
        {"field": {"hotels_subscription_id": 145150}},
        {"field": {"hotels_subscription_id": 145157}},
    ]
    assert keys == ["hotels_subscription_id"]

    resolved_data, keys = connector.resolve_dependent_data(
        ["hotels"], data_cache, {"hotels": "subscription_id"}, "marketinsight"
    )

    assert resolved_data == [{"field": {"hotels_subscription_id": 145150}}]
    assert keys == ["hotels_subscription_id"]
