import base64
import os
import pytest
from unittest.mock import MagicMock, patch

from dengbase.gpg_decryptor import GpgDecryptor


@pytest.fixture
def mock_gpg():
    with patch("gnupg.GPG") as mock:
        gpg_instance = MagicMock()
        mock.return_value = gpg_instance

        # Mock successful key import
        import_result = MagicMock()
        import_result.fingerprints = ["TEST_FINGERPRINT"]
        gpg_instance.import_keys.return_value = import_result

        # Mock successful file decryption and write decrypted content
        def mock_decrypt_file(fileobj_or_path, output):
            # Simulate GPG writing decrypted content to the output file
            with open(output, "w") as f:
                f.write("decrypted content")
            decrypt_result = MagicMock()
            decrypt_result.ok = True
            return decrypt_result

        gpg_instance.decrypt_file.side_effect = mock_decrypt_file

        yield gpg_instance


@pytest.fixture
def mock_secrets_manager():
    with patch("dengbase.gpg_decryptor.SecretsManager") as mock:
        secrets_manager = MagicMock()
        mock.return_value = secrets_manager
        # Mock base64 encoded private key - properly encoded
        mock_key = "test private key data"
        encoded_key = base64.b64encode(mock_key.encode()).decode()
        secrets_manager.get_secret.return_value = encoded_key
        yield secrets_manager


def test_decrypt_file(tmp_path, mock_gpg, mock_secrets_manager):
    encrypted_file = tmp_path / "test.txt.gpg"
    encrypted_file.write_text("mock encrypted content")

    expected_output = str(encrypted_file).replace(".gpg", "")

    decryptor = GpgDecryptor(secret_name="test-secret")
    output_path = decryptor.decrypt_file(str(encrypted_file))

    assert output_path == expected_output

    mock_gpg.decrypt_file.assert_called_once()

    with open(output_path, "r") as f:
        decrypted_content = f.read()
    assert decrypted_content == "decrypted content"

    temp_dirs = [d for d in os.listdir("/tmp") if d.startswith("gpg_")]
    assert len(temp_dirs) == 0
