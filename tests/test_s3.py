import tempfile
from unittest import TestCase, mock

import boto3
from botocore.exceptions import ClientError
from dengbase.aws.s3 import S3
from moto import mock_s3

BASE_CONFIG = {"aws_default_region": "us-east-1"}


class TestS3(TestCase):
    def setUp(self):
        self.base_patch = mock.patch("dengbase.aws.aws.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = mock.MagicMock()

    def tearDown(self):
        self.base_patch.stop()

    @mock_s3
    def test_get_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        client.put_object(Bucket="bucket", Key="key", Body=b"Content")

        hook = S3()
        s3_obj = hook.get_key(bucket_name="bucket", key_name="key")

        self.assertEqual(s3_obj.key, "key")
        self.assertEqual(s3_obj.bucket_name, "bucket")

    @mock_s3
    def test_read_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        client.put_object(Bucket="bucket", Key="key", Body=b"Content")

        hook = S3()
        s3_content = hook.read_key(bucket_name="bucket", key_name="key")
        self.assertEqual(s3_content, "Content")

    @mock_s3
    def test_list_files(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        file_names = [f"key-{i}" for i in range(100)]
        for file_name in file_names:
            client.put_object(Bucket="bucket", Key=file_name, Body=b"Content")

        prefix_file_names = [f"prefix/key-{i}" for i in range(50)]
        for file_name in prefix_file_names:
            client.put_object(Bucket="bucket", Key=file_name, Body=b"Content")

        hook = S3()

        ret_file_names = hook.ret_list_files(bucket_name="bucket")
        self.assertEqual(len(ret_file_names), len(file_names) + len(prefix_file_names))

        ret_prefix_file_names = hook.ret_list_files(
            bucket_name="bucket", prefix="prefix/"
        )
        self.assertEqual(len(ret_prefix_file_names), len(prefix_file_names))

        ret_non_existant_prefix = hook.ret_list_files(
            bucket_name="bucket", prefix="non-existing-prefi§/"
        )
        self.assertEqual(len(ret_non_existant_prefix), 0)

    @mock.patch("dengbase.aws.s3.boto3.client")
    def test_download_file(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = S3()

        with mock.patch(
            "dengbase.aws.s3.open", mock.mock_open(), create=True
        ) as mocked_file_obj:
            hook.download_file("bucket", "key", "file_name")
            mocked_file_obj.assert_called_once_with("file_name", "wb")
            mock_client.download_fileobj.assert_called_once_with(
                "bucket", "key", mocked_file_obj.return_value
            )

    @mock_s3
    def test_put_object(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3()
        hook.put_object(data=b"Content", bucket_name="bucket", object_name="key")
        self.assertEqual(hook.get_key(bucket_name="bucket", key_name="key").key, "key")

    @mock_s3
    def test_delete_object(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        client.put_object(Bucket="bucket", Key="key", Body=b"Content")

        hook = S3()
        hook.delete_object(bucket_name="bucket", object_name="key")

        with self.assertRaises(ClientError):
            hook.get_key(bucket_name="bucket", key_name="key")

    @mock_s3
    def test_upload_file(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3()

        with tempfile.NamedTemporaryFile() as temp_file:
            temp_file.write(b"Content")
            temp_file.seek(0)
            hook.upload_file(
                bucket_name="bucket", object_name="key", upload_file=temp_file.name
            )

            self.assertEqual(
                hook.get_key(bucket_name="bucket", key_name="key").key, "key"
            )

    def test_is_valid_s3_path(self):
        self.assertTrue(S3.is_valid_s3_path("s3://bucket"))
        self.assertTrue(S3.is_valid_s3_path("s3://bucket/path/key"))
        self.assertTrue(S3.is_valid_s3_path("s3://bucket/"))
        self.assertTrue(S3.is_valid_s3_path("s3://bucket/path/"))

        self.assertFalse(S3.is_valid_s3_path("bad-name/"))
        self.assertFalse(S3.is_valid_s3_path("https://bucket/path/"))

    def test_ret_s3_bucket_and_folder(self):
        full_s3_path = "s3://bucket/path/subpath/file.csv"
        self.assertTupleEqual(
            ("bucket", "path/subpath/file.csv", "file.csv"),
            S3.ret_s3_bucket_and_folder(full_s3_path),
        )

        directory_path = "s3://bucket/path/subpath/anotherpath/"
        self.assertTupleEqual(
            ("bucket", "path/subpath/anotherpath/", "anotherpath"),
            S3.ret_s3_bucket_and_folder(directory_path),
        )

        bucket_path = "s3://bucket"
        self.assertTupleEqual(
            ("bucket", "", "bucket"),
            S3.ret_s3_bucket_and_folder(bucket_path),
        )

    @mock_s3
    def test_copy_object(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        client.put_object(Bucket="bucket", Key="key", Body=b"Content")

        hook = S3()

        hook.copy_object(
            bucket_name="bucket", old_object_key="key", new_object_key="new-key"
        )

        self.assertEqual(
            hook.get_key(bucket_name="bucket", key_name="new-key").key, "new-key"
        )

    @mock_s3
    def test_move_objects(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        client.create_bucket(Bucket="new-bucket")

        file_names = [f"key-{i}" for i in range(100)]
        for file_name in file_names:
            client.put_object(Bucket="bucket", Key=file_name, Body=b"Content")

        prefix_file_names = [f"prefix/key-{i}" for i in range(50)]
        for file_name in prefix_file_names:
            client.put_object(Bucket="bucket", Key=file_name, Body=b"Content")

        hook = S3()
        hook.move_objects("s3://bucket", "s3://new-bucket/path/")

        self.assertEqual(len(hook.ret_list_files(bucket_name="new-bucket")), 150)
        self.assertEqual(
            len(hook.ret_list_files(bucket_name="new-bucket", prefix="path/")), 150
        )
        self.assertEqual(
            len(hook.ret_list_files(bucket_name="new-bucket", prefix="path/prefix/")),
            50,
        )
