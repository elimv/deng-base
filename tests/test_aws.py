from unittest import TestCase, mock

from dengbase.aws.aws import Aws

BASE_CONFIG = {"aws_default_region": "us-east-1"}


class TestAws(TestCase):
    def setUp(self):
        self.base_patch = mock.patch("dengbase.aws.aws.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = mock.MagicMock()

    def tearDown(self):
        self.base_patch.stop()

    def test_init(self):
        Aws(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        self.patched_base.called_with("aws")

    def test_export_env_vars(self):
        hook = Aws(aws_access_key_id="access-key", aws_secret_access_key="secret-key")
        expected = (
            "export AWS_ACCESS_KEY_ID=access-key;\n"
            "export SECRET_ACCESS_KEY=secret-key;\n"
            "export AWS_DEFAULT_REGION=us-east-1;\n"
            "export AWS_SESSION_TOKEN=None;\n"
        )
        self.assertEqual(expected, hook.ret_aws_env_vars())
