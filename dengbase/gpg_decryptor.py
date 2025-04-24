import base64
import gnupg
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from dengbase.aws.secrets_manager import SecretsManager


class GpgDecryptor:
    def __init__(self, secret_name: str):
        self.secret_name = secret_name
        self.secrets_manager = SecretsManager()

    @contextmanager
    def _setup_gpg_context(self):
        temp_dir = tempfile.mkdtemp(prefix="gpg_")
        gpg = gnupg.GPG(gnupghome=temp_dir)

        try:
            encoded_key = self.secrets_manager.get_secret(self.secret_name)
            decoded_key = base64.b64decode(encoded_key).decode("utf-8")

            import_result = gpg.import_keys(decoded_key)
            if not import_result.fingerprints:
                raise ValueError("Failed to import private key")

            yield gpg

        finally:
            import shutil

            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

    def decrypt_file(self, input_path: str) -> str:
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")

        output_path = str(input_path).replace(".gpg", "")

        with self._setup_gpg_context() as gpg:
            with open(path, "rb") as f:
                status = gpg.decrypt_file(
                    fileobj_or_path=f,
                    output=output_path,
                )

            if not status.ok:
                raise ValueError(f"Decryption failed: {status.status}")

            return output_path
