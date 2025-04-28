import base64
import boto3
import gnupg
import pytest
import tempfile
from moto import mock_secretsmanager

from dengbase.aws.secrets_manager import SecretsManager
from dengbase.gpg_decryptor import GpgEncryptionHandler


@pytest.fixture
def gpg_key_pair():
    with tempfile.TemporaryDirectory() as temp_dir:
        gpg = gnupg.GPG(gnupghome=temp_dir)

        key_input = gpg.gen_key_input(
            key_type="RSA", key_length=2048, name_email="test@example.com", no_protection=True
        )
        key = gpg.gen_key(key_input)

        public_key = gpg.export_keys(key.fingerprint, expect_passphrase=False)
        private_key = private_key = gpg.export_keys(
            keyids=key.fingerprint, secret=True, expect_passphrase=False
        )

        yield public_key, private_key


@mock_secretsmanager
def test_integration_with_secrets_manager(gpg_key_pair):
    public_key, private_key = gpg_key_pair

    original_data = "This is a secret message"
    secret_name = "test/gpg/private-key"

    client = boto3.client("secretsmanager", region_name="us-east-1")

    string_bytes = private_key.encode()
    base64_bytes = base64.b64encode(string_bytes)
    base64_string = base64_bytes.decode()

    client.create_secret(Name=secret_name, SecretString=base64_string)

    with tempfile.TemporaryDirectory() as temp_dir:
        encrypt_gpg = gnupg.GPG(gnupghome=temp_dir)
        encrypt_gpg.import_keys(public_key)

        encrypted_data = encrypt_gpg.encrypt(
            original_data, recipients=["test@example.com"], always_trust=True
        )

        assert encrypted_data.ok, "Encryption failed"

        secrets_manager = SecretsManager()
        secret_encoded = secrets_manager.get_secret(secret_name)
        private_key_decoded = base64.b64decode(secret_encoded).decode()

        gpg_handler = GpgEncryptionHandler()
        decrypted_data = gpg_handler.decrypt_data(
            encrypted_data=str(encrypted_data), private_key=private_key_decoded
        )

        assert decrypted_data == original_data
