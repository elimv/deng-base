import gnupg
import os
import shutil
import tempfile
from contextlib import contextmanager


class GpgEncryptionHandler:
    @contextmanager
    def _setup_gpg_context(self):
        temp_dir = tempfile.mkdtemp(prefix="gpg_")
        gpg = gnupg.GPG(gnupghome=temp_dir)

        try:
            yield gpg
        finally:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

    def decrypt_data(self, encrypted_data: str, private_key: str) -> str:
        with self._setup_gpg_context() as gpg:
            import_result = gpg.import_keys(private_key)
            if not import_result.fingerprints:
                raise ValueError("Failed to import private key")

            decrypted_data = gpg.decrypt(encrypted_data)
            if not decrypted_data.ok:
                raise ValueError(f"Decryption failed: {decrypted_data.status}")

        return str(decrypted_data)
