import pytest
from typing import NamedTuple, Optional

from dengbase.ingestion.endpoint import PipelineExecutionAttribute
from dengbase.ingestion.snowflake_endpoint import SnowflakeEndPoint


@pytest.fixture
def pipeline_execution_attribute(time_now):
    return PipelineExecutionAttribute(
        utc_now=time_now,
        config_file_abs_dir="path",
        environment="testing",
        uuid="uuid",
    )


@pytest.fixture
def pipeline_config():
    configs = {
        "source": {"name": "s3"},
        "target": {"name": "snowflake"},
        "type": "ingestion",
        "skip": False,
        "data_items": {
            "data-item-name": {
                "source": {
                    "bucket": "bucket-name",
                    "prefix": "path/to/working/data-file",
                    "archive": "path/to/archive/data-file",
                    "suffix": "csv",
                },
                "target": [
                    {
                        "schema": "dwh.testing",
                        "format": "csv",
                        "table_name": "data-item-name",
                        "format_options": {
                            "EMPTY_FIELD_AS_NULL": True,
                            "SKIP_HEADER": 1,
                        },
                    }
                ],
            }
        },
    }
    return configs


@pytest.fixture
def set_up_aws_credentials(s3_connection):
    pass


@pytest.mark.usefixtures("set_up_aws_credentials", "snowflake_environment_variables")
@pytest.mark.parametrize("role,expected_role", [(None, "DATA"), ("ROLE-TO-USE", "ROLE-TO-USE")])
def test_snowflake_endpoint_target_establishes_connection_with_default_parameters(
    pipeline_config, pipeline_execution_attribute, role, expected_role, monkeypatch
):
    if role is None:
        monkeypatch.delenv("SNOWFLAKE_ROLE", raising=False)
    else:
        monkeypatch.setenv("SNOWFLAKE_ROLE", role)

    snowflake_endpoint = SnowflakeEndPoint(
        pipeline_config, pipeline_execution_attribute, endpoint_type="target"
    )

    sonder_snowflake = snowflake_endpoint.get_snowflake()

    assert sonder_snowflake.user == "test-snowflake-user"
    assert sonder_snowflake.password == "test-snowflake-password"
    assert sonder_snowflake.account == "yq44389.us-east-1"
    assert sonder_snowflake.role == expected_role
    assert sonder_snowflake.warehouse == "DATA"


class SnowflakeEnvVarConfig(NamedTuple):
    name: str
    attr: str
    value: Optional[str]
    expected: str


@pytest.mark.usefixtures("set_up_aws_credentials", "snowflake_environment_variables")
@pytest.mark.parametrize(
    "envvar",
    [
        SnowflakeEnvVarConfig("SNOWFLAKE_ROLE", "role", None, "DATA"),
        SnowflakeEnvVarConfig("SNOWFLAKE_ROLE", "role", "ROLE-TO-USE", "ROLE-TO-USE"),
        SnowflakeEnvVarConfig("SNOWFLAKE_WAREHOUSE", "warehouse", None, "DATA"),
        SnowflakeEnvVarConfig("SNOWFLAKE_WAREHOUSE", "warehouse", "WH-TO-USE", "WH-TO-USE"),
        SnowflakeEnvVarConfig("SNOWFLAKE_ACCOUNT", "account", None, "yq44389.us-east-1"),
        SnowflakeEnvVarConfig("SNOWFLAKE_ACCOUNT", "account", "ACCT-TO-USE", "ACCT-TO-USE"),
    ],
)
def test_snowflake_endpoint_target_establishes_connection_with_specified_parameters(
    pipeline_config,
    pipeline_execution_attribute,
    envvar,
    monkeypatch,
):

    if envvar.value is None:
        monkeypatch.delenv(envvar.name, raising=False)
    else:
        monkeypatch.setenv(envvar.name, envvar.value)

    snowflake_endpoint = SnowflakeEndPoint(
        pipeline_config, pipeline_execution_attribute, endpoint_type="target"
    )

    sonder_snowflake = snowflake_endpoint.get_snowflake()

    assert getattr(sonder_snowflake, envvar.attr) == envvar.expected
