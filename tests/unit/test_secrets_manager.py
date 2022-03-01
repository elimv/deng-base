import base64
import boto3
from moto import mock_secretsmanager
from unittest import TestCase

from dengbase.aws.secrets_manager import SecretsManager


class TestSecretsManager(TestCase):
    @mock_secretsmanager
    def test_get_secret_str(self):
        client = boto3.client("secretsmanager", region_name="us-east-1")

        client.create_secret(Name="secret-id")
        client.put_secret_value(
            SecretId="secret-id",
            SecretString='{"username": "username", "password": "password"}',
        )

        hook = SecretsManager()
        secret = hook.get_secret(secret_name="secret-id")
        self.assertEqual(secret, '{"username": "username", "password": "password"}')

    @mock_secretsmanager
    def test_get_secret_binary(self):
        client = boto3.client("secretsmanager", region_name="us-east-1")
        client.create_secret(Name="secret-id")
        client.put_secret_value(
            SecretId="secret-id",
            SecretBinary=b'{"username": "username", "password": "password"}',
        )

        hook = SecretsManager()
        secret = hook.get_secret(secret_name="secret-id")
        self.assertEqual(
            secret,
            base64.b64decode('{"username": "username", "password": "password"})'),
        )
