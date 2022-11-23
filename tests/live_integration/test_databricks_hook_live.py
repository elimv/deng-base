# This test is disabled as we are no longer using databricks

""" import json
import os
import pytest
from botocore.exceptions import ClientError

from dengbase.aws.secrets_manager import SecretsManager
from dengbase.databricks_hook import DatabricksHook

DATABRICKS_HOST = "dbc-e73e91a3-52bb.cloud.databricks.com"

current_file_path = os.path.join(os.path.dirname(__file__))


@pytest.fixture
def DatabricksToken():
    sm = SecretsManager()
    try:
        raw_secrets = sm.get_secret("prod/ally/env")
        secrets = json.loads(raw_secrets)
        secret = secrets["DATABRICKS_TOKEN"]
    except ClientError:
        secret = os.environ["DATABRICKS_TOKEN"]
    finally:
        return secret


@pytest.fixture
def databricks(DatabricksToken):
    return DatabricksHook(databricks_host=DATABRICKS_HOST, databricks_token=DatabricksToken)


def test_upload_file(databricks):

    # upload file
    file_name = os.path.join(current_file_path, "data/datafile")

    remote_location = databricks.upload_file(
        file_name, "/FileStore/citest/datafile", overwrite=True
    )

    data = databricks.read_file("/FileStore/citest/datafile", chunk=1000)

    with open(file_name, "rb") as f:
        local_file_data = f.read()

    assert remote_location == "/FileStore/citest/datafile"
    assert data == local_file_data


def test_import_notebook(databricks):

    file_name = os.path.join(current_file_path, "data/testnotebook.ipynb")

    remote_location = databricks.import_notebook(file_name, "/citest/notebook", overwrite=True)

    data = databricks.export_notebook("/citest/notebook").decode("utf-8")
    downloaded_nb_json = json.loads(data)

    with open(file_name, "rb") as f:
        local_file_data = f.read().decode("utf-8")

    local_nb_json = json.loads(local_file_data)

    assert remote_location == "/citest/notebook"
    assert downloaded_nb_json["cells"][0]["source"] == local_nb_json["cells"][0]["source"]
"""
