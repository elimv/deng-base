import os
import pathlib
import pytest
import yaml
from datetime import datetime
from freezegun import freeze_time
from moto import mock_s3
from unittest import mock

import dengbase.sftp_hook
from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import PipelineExecutionAttribute
from dengbase.ingestion.s3_endpoint import S3EndPoint
from dengbase.ingestion.sftp_endpoint import SFTPEndPoint


@pytest.fixture()
def sftp_to_s3_config():
    path = pathlib.Path(__file__).parent

    with open(os.path.join(path, "config/sftp_to_s3_full.yaml"), "r") as f:
        sftp_to_s3_config = yaml.safe_load(f)

    return sftp_to_s3_config


@pytest.fixture()
def sftp_to_s3_required_config():
    path = pathlib.Path(__file__).parent

    with open(os.path.join(path, "config/sftp_to_s3_required_only.yaml"), "r") as f:
        sftp_to_s3_required_config = yaml.safe_load(f)

    return sftp_to_s3_required_config


@pytest.fixture()
def s3_to_sftp_config():
    path = pathlib.Path(__file__).parent

    with open(os.path.join(path, "config/s3_to_sftp_test.yaml"), "r") as f:
        s3_to_sftp_config = yaml.safe_load(f)

    return s3_to_sftp_config


@pytest.fixture
@freeze_time("2024-05-04")
def sftp_source_endpoint(monkeypatch, sftp_to_s3_config):

    monkeypatch.setattr(
        os,
        "environ",
        {
            "SFTP_REMOTE_HOST": "127.0.0.1",
            "SFTP_REMOTE_USERNAME": "username",
            "SFTP_REMOTE_PASSWORD": "password",
            "SFTP_PRIVATE_KEY": "",
        },
    )

    utcnow = datetime.utcnow()
    sftp_source = SFTPEndPoint(
        sftp_to_s3_config, PipelineExecutionAttribute(utcnow, "", "dev", "uuid"), "source"
    )
    sftp_source.set_up()

    return sftp_source


@pytest.fixture
@freeze_time("2024-05-04")
def sftp_source_endpoint_required_only(monkeypatch, sftp_to_s3_required_config):

    monkeypatch.setattr(
        os,
        "environ",
        {
            "SFTP_REMOTE_HOST": "127.0.0.1",
            "SFTP_REMOTE_USERNAME": "username",
            "SFTP_REMOTE_PASSWORD": "password",
            "SFTP_PRIVATE_KEY": "",
        },
    )

    utcnow = datetime.utcnow()
    sftp_source = SFTPEndPoint(
        sftp_to_s3_required_config, PipelineExecutionAttribute(utcnow, "", "dev", "uuid"), "source"
    )
    sftp_source.set_up()

    return sftp_source


@pytest.fixture
@freeze_time("2024-05-04")
@mock_s3
def s3_target_endpoint(sftp_to_s3_config):
    utcnow = datetime.utcnow()
    s3_target_endpoint = S3EndPoint(
        sftp_to_s3_config, PipelineExecutionAttribute(utcnow, "", "dev", "uuid"), "target"
    )
    s3_target_endpoint.set_up()

    return s3_target_endpoint


@pytest.fixture
@freeze_time("2024-05-04")
def sftp_target_endpoint(monkeypatch, s3_to_sftp_config):

    monkeypatch.setattr(
        os,
        "environ",
        {
            "SFTP_REMOTE_HOST": "127.0.0.1",
            "SFTP_REMOTE_USERNAME": "username",
            "SFTP_REMOTE_PASSWORD": "password",
            "SFTP_PRIVATE_KEY": "",
        },
    )

    utcnow = datetime.utcnow()
    sftp_target = SFTPEndPoint(
        s3_to_sftp_config, PipelineExecutionAttribute(utcnow, "", "dev", "uuid"), "target"
    )
    sftp_target.set_up()

    return sftp_target


@pytest.fixture
@freeze_time("2024-05-04")
def s3_source_endpoint(s3_to_sftp_config):
    utcnow = datetime.utcnow()
    s3_source_endpoint = S3EndPoint(
        s3_to_sftp_config, PipelineExecutionAttribute(utcnow, "", "dev", "uuid"), "source"
    )
    s3_source_endpoint.set_up()

    return s3_source_endpoint


def test_sftp_source_endpoint(sftp_source_endpoint):
    assert sftp_source_endpoint.get_hook().ssh_hook.remote_host == "127.0.0.1"


@mock_s3
def test_sftp_collect_data(sftp_source_endpoint, s3_target_endpoint, mocker):

    path = pathlib.Path(__file__).parent.absolute()
    # listed_files = ["abc_1.csv", "abc_2.csv"]
    listed_files = ["abc_1.csv"]

    def list_dir(self_param, remote_dir_name):
        return listed_files

    def copy(self_param, host, file_name, remote_file_name, operation, confirm=False):
        return os.path.join(path, f"data/{file_name}")

    # mock out the sftp ops
    mocker.patch("dengbase.ingestion.sftp_endpoint.SFTPHook.list_dir", list_dir)
    mocker.patch("dengbase.ingestion.sftp_endpoint.SFTPHook.copy", copy)

    local_hook = S3Hook(
        aws_access_key_id="access-key",
        aws_secret_access_key="secretkey",
        aws_session_token="token",
        region_name="us-sfo1-1",
    )

    bucket_name = "sonder-datalake-development"
    local_hook.create_bucket(bucket_name, "us-sfo1-1")

    with mock.patch.object(
        dengbase.sftp_hook.SFTPHook, "rename", return_value=None
    ) as mocked_function:
        sftp_source_endpoint.collect_data_and_transfer_to(s3_target_endpoint)

    mocked_function.assert_called_once()


@mock_s3
def test_sftp_collect_data_required_only(
    sftp_source_endpoint_required_only, s3_target_endpoint, mocker
):

    path = pathlib.Path(__file__).parent.absolute()
    listed_files = ["abc_1.csv"]

    def list_dir(self_param, remote_dir_name):
        return listed_files

    def copy(self_param, host, file_name, remote_file_name, operation, confirm=False):
        return os.path.join(path, f"data/{file_name}")

    # mock out the sftp ops
    mocker.patch("dengbase.ingestion.sftp_endpoint.SFTPHook.list_dir", list_dir)
    mocker.patch("dengbase.ingestion.sftp_endpoint.SFTPHook.copy", copy)

    local_hook = S3Hook(
        aws_access_key_id="access-key",
        aws_secret_access_key="secretkey",
        aws_session_token="token",
        region_name="us-sfo1-1",
    )

    bucket_name = "sonder-datalake-development"
    local_hook.create_bucket(bucket_name, "us-sfo1-1")

    with mock.patch.object(
        dengbase.sftp_hook.SFTPHook, "rename", return_value=None
    ) as mocked_function:
        sftp_source_endpoint_required_only.collect_data_and_transfer_to(s3_target_endpoint)

    mocked_function.assert_not_called()


@mock_s3
def test_dump_data_to_sftp(s3_source_endpoint, sftp_target_endpoint, mocker):
    path = pathlib.Path(__file__).parent.absolute()

    data_item_name = "monthly"

    # mock out the sftp ops
    def copy(
        self_param,
        local_filepath,
        remote_filepath,
        create_intermediate_dirs,
        operation,
        confirm=False,
    ):
        return local_file_path

    mocker.patch("dengbase.ingestion.sftp_endpoint.SFTPHook.copy", copy)

    # set up file on mock S3
    local_hook = S3Hook(
        aws_access_key_id="access-key",
        aws_secret_access_key="secretkey",
        aws_session_token="token",
        region_name="us-sfo1-1",
    )

    bucket_name = "sonder-datalake-development"
    local_hook.create_bucket(bucket_name, "us-sfo1-1")
    key = s3_source_endpoint.config[data_item_name].prefix

    local_file_path = os.path.join(path, "data/abc_1.csv")
    local_hook.load_file(
        local_file_path,
        key,
        bucket_name="sonder-datalake-development",
    )

    s3_source_endpoint.collect_data_and_transfer_to(sftp_target_endpoint)

    os.remove("test_file_2024-05-04.csv")


@freeze_time("2024-05-04")
def test_expand_file_name(sftp_source_endpoint):

    file_template = "test_file_{{datetime.strftime('%Y-%m-%d')}}"
    file_name = sftp_source_endpoint._expand_filename(file_template)

    assert file_name == "test_file_2024-05-04"


def test_get_remote_path(sftp_source_endpoint):
    remote_path = sftp_source_endpoint._get_remote_path("directory_name", "file_name")
    assert remote_path == "directory_name/file_name"
