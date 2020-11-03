import os
from unittest import TestCase, mock

import boto3
from botocore.credentials import ReadOnlyCredentials
from dengbase.aws.aws_hook import AwsHook
from moto import mock_dynamodb2, mock_emr, mock_iam, mock_sts


class TestAwsHook(TestCase):
    @mock_iam
    def test_expand_role(self):
        conn = boto3.client("iam", region_name="us-east-1")
        conn.create_role(RoleName="test-role", AssumeRolePolicyDocument="test-policy")
        hook = AwsHook(
            aws_access_key_id="xxx",
            aws_secret_access_key="xxx",
            region_name="us-east-1",
        )

        arn = hook.expand_role("test-role")
        expect_arn = conn.get_role(RoleName="test-role").get("Role").get("Arn")
        self.assertEqual(arn, expect_arn)

    @mock.patch("dengbase.aws.aws_hook.AwsHook.get_credentials")
    def test_set_environ_vars_from_credentials(self, mock_credentials):
        mock_credentials.return_value = ReadOnlyCredentials(
            "access_key", "secret_key", "token"
        )
        expected_dict = {
            "AWS_ACCESS_KEY_ID": "access_key",
            "AWS_SECRET_ACCESS_KEY": "secret_key",
            "AWS_SESSION_TOKEN": "token",
            "AWS_DEFAULT_REGION": "us-east-1",
        }
        AwsHook(region_name="us-east-1")
        self.assertDictContainsSubset(expected_dict, os.environ)

    @mock_sts
    def test_get_caller_identity(self):
        conn = boto3.client("sts")
        identity = conn.get_caller_identity()
        hook_identity = AwsHook(
            aws_access_key_id="access-token", aws_secret_access_key="secret-key"
        ).get_caller_identity()

        self.assertDictEqual(identity, hook_identity)

    @mock_emr
    def test_get_client_type(self):
        client = boto3.client("emr", region_name="us-east-1")
        client_from_hook = AwsHook(
            aws_access_key_id="access-token",
            aws_secret_access_key="secret-key",
        ).get_client_type("emr", region_name="us-east-1")

        self.assertEqual(client.list_clusters(), client_from_hook.list_clusters())

    @mock_dynamodb2
    def test_get_resource_type(self):
        resource_from_hook = AwsHook(
            aws_access_key_id="access-token",
            aws_secret_access_key="secret-key",
        ).get_resource_type("dynamodb", region_name="us-east-1")

        table = resource_from_hook.create_table(  # pylint: disable=no-member
            TableName="test_airflow",
            KeySchema=[
                {"AttributeName": "id", "KeyType": "HASH"},
            ],
            AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
            ProvisionedThroughput={"ReadCapacityUnits": 10, "WriteCapacityUnits": 10},
        )

        table.meta.client.get_waiter("table_exists").wait(TableName="test_airflow")

        self.assertEqual(table.item_count, 0)

    @mock_dynamodb2
    def test_get_session(self):
        hook = AwsHook(
            aws_access_key_id="access-token",
            aws_secret_access_key="secret-key",
        )
        session_from_hook = hook.get_session(region_name="us-east-1")
        resource_from_session = session_from_hook.resource("dynamodb")
        table = resource_from_session.create_table(
            TableName="test_airflow",
            KeySchema=[
                {"AttributeName": "id", "KeyType": "HASH"},
            ],
            AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
            ProvisionedThroughput={"ReadCapacityUnits": 10, "WriteCapacityUnits": 10},
        )

        table.meta.client.get_waiter("table_exists").wait(TableName="test_airflow")

        self.assertEqual(table.item_count, 0)

    @mock.patch("dengbase.aws.aws_hook.boto3.session.Session")
    def test_get_credentials(self, mocked_session):
        frozen_credentials = (
            "access-key",
            "secret-key",
            "session-token",
        )

        mocked_session().get_credentials().get_frozen_credentials.return_value = (
            frozen_credentials
        )

        AwsHook(region_name="us-east-1")

        mocked_session.assert_called_with(
            aws_access_key_id=None,
            aws_secret_access_key=None,
            aws_session_token=None,
            region_name="us-east-1",
        )
