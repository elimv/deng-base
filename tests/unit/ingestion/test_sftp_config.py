import copy
import csv
import pytest

from dengbase.ingestion.format.sftp import SftpConfig


@pytest.fixture
def sftp_target_config():
    return {"target": {"remote_directory_name": "remote_dir", "remote_file_name": "remote_file"}}


@pytest.fixture
def sftp_source_config():
    return {"source": {"remote_directory_name": "remote_dir", "pattern": "abc_[0-9].csv"}}


@pytest.fixture
def sftp_target_config_with_missing_required_item():
    return {"target": {"remote_directory_name": "remote_dir"}}


def test_sftp_source(sftp_source_config):
    sftp_config = SftpConfig(name="name", config=sftp_source_config, endpoint_type="source")

    assert sftp_config.name == "name"
    assert sftp_config._type == "source"
    assert sftp_config.remote_directory_name == "remote_dir"
    assert sftp_config.pattern == "abc_[0-9].csv"


def test_sftp_target(sftp_target_config):
    sftp_config = SftpConfig(name="name", config=sftp_target_config, endpoint_type="target")

    assert sftp_config.name == "name"
    assert sftp_config._type == "target"
    assert sftp_config.remote_directory_name == "remote_dir"
    assert sftp_config.remote_file_name == "remote_file"


def type_sftp_target_with_missing_required(sftp_target_config_with_missing_required_item):
    with pytest.raises(ValueError):
        SftpConfig(
            name="name",
            config=sftp_target_config_with_missing_required_item,
            endpoint_type="neither-source-nor-target",
        )
