from io import StringIO
import os
import tempfile
from unittest import TestCase, mock

from dengbase.aws.s3_hook import S3Hook
import boto3
from moto import mock_s3


class TestS3Hook(TestCase):
    def test_parse_s3_url(self):
        s3_uri = "s3://bucket/path/to_file_key.csv"
        bucket_name, key = S3Hook.parse_s3_url(s3_uri)
        self.assertTupleEqual((bucket_name, key), ("bucket", "path/to_file_key.csv"))

    def test_parse_s3_url_no_path(self):
        s3_uri = "s3://bucket"
        bucket_name, key = S3Hook.parse_s3_url(s3_uri)
        self.assertTupleEqual((bucket_name, key), ("bucket", ""))

    def test_bad_s3_url(self):
        s3_uri = "randomstring"
        with self.assertRaises(Exception):
            S3Hook.parse_s3_url(s3_uri)

    @mock_s3
    def test_check_for_bucket(self):

        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        self.assertTrue(hook.check_for_bucket("bucket"))
        self.assertFalse(hook.check_for_bucket("not-exist-bucket"))

    @mock_s3
    def test_get_bucket_is_bucket_type(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        self.assertEqual(bucket.name, "bucket")

    @mock_s3
    def test_create_bucket_default_region(self):

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        hook.create_bucket("bucket", "us-east-1")

        bucket = hook.get_bucket("bucket")
        region = bucket.meta.client.get_bucket_location(Bucket="bucket")[
            "LocationConstraint"
        ]
        # https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetBucketLocation.html#API_GetBucketLocation_ResponseSyntax
        self.assertEqual(region, None)

    @mock_s3
    def test_create_bucket_diff_region(self):

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        hook.create_bucket("bucket", "ca-central-1")

        bucket = hook.get_bucket("bucket")
        region = bucket.meta.client.get_bucket_location(Bucket="bucket")[
            "LocationConstraint"
        ]
        self.assertEqual(region, "ca-central-1")

    @mock_s3
    def test_check_for_prefix(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="a", Body=b"a")
        bucket.put_object(Key="dir/b", Body=b"b")

        self.assertTrue(
            hook.check_for_prefix(bucket_name="bucket", prefix="dir/", delimiter="/")
        )
        self.assertFalse(
            hook.check_for_prefix(
                bucket_name="bucket", prefix="fakedir/", delimiter="/"
            )
        )

    @mock_s3
    def test_list_prefixes(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="a", Body=b"a")
        bucket.put_object(Key="dir/b", Body=b"b")

        self.assertIsNone(hook.list_prefixes("bucket", prefix="non-existent/"))
        self.assertListEqual(hook.list_prefixes("bucket", delimiter="/"), ["dir/"])

    @mock_s3
    def test_list_prefixes_paged(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")

        keys = ["%s/b" % i for i in range(2)]
        dirs = ["%s/" % i for i in range(2)]

        for key in keys:
            bucket.put_object(Key=key, Body=b"a")

        self.assertListEqual(
            sorted(dirs), hook.list_prefixes("bucket", delimiter="/", page_size=1)
        )

    @mock_s3
    def test_list_keys(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="a", Body=b"a")
        bucket.put_object(Key="dir/b", Body=b"b")

        self.assertListEqual(hook.list_keys("bucket", prefix="non-existent/"), [])
        self.assertListEqual(hook.list_keys("bucket"), ["a", "dir/b"])
        self.assertListEqual(hook.list_keys("bucket", delimiter="/"), ["a"])
        self.assertListEqual(hook.list_keys("bucket", prefix="dir/"), ["dir/b"])

    @mock_s3
    def test_list_keys_paged(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")

        keys = [str(i) for i in range(2)]
        for key in keys:
            bucket.put_object(Key=key, Body=b"a")

        self.assertListEqual(
            sorted(keys), sorted(hook.list_keys("bucket", delimiter="/", page_size=1))
        )

    @mock_s3
    def test_check_for_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="a", Body=b"a")

        self.assertTrue(hook.check_for_key(key="a", bucket_name="bucket"))
        self.assertFalse(hook.check_for_key(key="b", bucket_name="bucket"))

    @mock_s3
    def test_get_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="a", Body=b"a")

        self.assertEqual(hook.get_key("a", "bucket").key, "a")
        self.assertEqual(hook.get_key("s3://bucket/a").key, "a")

    @mock_s3
    def test_ready_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="a", Body=b"Cont\xC3\xA9nt")

        self.assertEqual(hook.read_key("a", "bucket"), "Contént")

    @mock_s3
    @mock.patch("dengbase.aws.s3_hook.AwsHook.get_client_type")
    def test_select_key(self, mock_get_client_type):

        mock_get_client_type.return_value.select_object_content.return_value = {
            "Payload": [{"Records": {"Payload": b"Cont\xC3\xA9nt"}}]
        }
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        self.assertEqual(hook.select_key("my_key", "bucket"), "Contént")

    @mock_s3
    def test_check_for_wildcard_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="abc", Body=b"a")
        bucket.put_object(Key="a/b", Body=b"a")

        self.assertTrue(hook.check_for_wildcard_key("a*", "bucket"))
        self.assertTrue(hook.check_for_wildcard_key("abc", "bucket"))
        self.assertTrue(hook.check_for_wildcard_key("s3://bucket//a*"))
        self.assertTrue(hook.check_for_wildcard_key("s3://bucket//abc"))

        self.assertFalse(hook.check_for_wildcard_key("a", "bucket"))
        self.assertFalse(hook.check_for_wildcard_key("b", "bucket"))
        self.assertFalse(hook.check_for_wildcard_key("s3://bucket/a"))
        self.assertFalse(hook.check_for_wildcard_key("s3://bucket/b"))

    @mock_s3
    def test_get_for_wildcard_key(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        bucket = hook.get_bucket("bucket")
        bucket.put_object(Key="abc", Body=b"a")
        bucket.put_object(Key="a/b", Body=b"a")

        self.assertEqual(hook.get_wildcard_key("a*", "bucket").key, "a/b")
        self.assertEqual(
            hook.get_wildcard_key("a*", "bucket", delimiter="/").key, "abc"
        )
        self.assertEqual(
            hook.get_wildcard_key("abc", "bucket", delimiter="/").key, "abc"
        )
        self.assertEqual(
            hook.get_wildcard_key("s3://{}/a*".format("bucket")).key, "a/b"
        )
        self.assertEqual(
            hook.get_wildcard_key("s3://{}/a*".format("bucket"), delimiter="/").key,
            "abc",
        )
        self.assertEqual(
            hook.get_wildcard_key("s3://{}/abc".format("bucket"), delimiter="/").key,
            "abc",
        )

        self.assertIsNone(hook.get_wildcard_key("a", "bucket"))
        self.assertIsNone(hook.get_wildcard_key("b", "bucket"))
        self.assertIsNone(hook.get_wildcard_key("s3://bucket/a"))
        self.assertIsNone(hook.get_wildcard_key("s3://bucket/b"))

    @mock_s3
    def test_load_string(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        hook.load_string("Contént", "my_key", "bucket")

        resource = boto3.resource("s3").Object("bucket", "my_key")
        self.assertEqual(resource.get()["Body"].read(), b"Cont\xC3\xA9nt")
        response = boto3.client("s3").get_object_acl(
            Bucket="bucket", Key="my_key", RequestPayer="requester"
        )
        self.assertEqual(response["Grants"][0]["Permission"], "FULL_CONTROL")

    @mock_s3
    def test_load_bytes(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        hook.load_bytes(b"Content", "my_key", "bucket")

        resource = boto3.resource("s3").Object("bucket", "my_key")
        self.assertEqual(resource.get()["Body"].read(), b"Content")
        response = boto3.client("s3").get_object_acl(
            Bucket="bucket", Key="my_key", RequestPayer="requester"
        )
        self.assertEqual(response["Grants"][0]["Permission"], "FULL_CONTROL")

    @mock_s3
    def test_load_fileobj(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        with tempfile.TemporaryFile() as temp_file:
            temp_file.write(b"Content")
            temp_file.seek(0)
            hook.load_file_obj(temp_file, "my_key", "bucket")
            resource = boto3.resource("s3").Object("bucket", "my_key")
            self.assertEqual(resource.get()["Body"].read(), b"Content")
            response = boto3.client("s3").get_object_acl(
                Bucket="bucket", Key="my_key", RequestPayer="requester"
            )
            self.assertEqual(response["Grants"][0]["Permission"], "FULL_CONTROL")

    @mock_s3
    def test_load_file_gzip(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            temp_file.write(b"Content")
            temp_file.seek(0)
            hook.load_file(temp_file.name, "my_key", "bucket")
            resource = boto3.resource("s3").Object(
                "bucket", "my_key"
            )  # pylint: disable=no-member
            self.assertEqual(resource.get()["Body"].read(), b"Content")
            os.unlink(temp_file.name)
            response = boto3.client("s3").get_object_acl(
                Bucket="bucket", Key="my_key", RequestPayer="requester"
            )
            self.assertEqual(response["Grants"][0]["Permission"], "FULL_CONTROL")

    @mock.patch("dengbase.aws.s3_hook.S3Hook.get_conn")
    def test_download_file_str(self, mock_get_conn):

        mock_client = mock.MagicMock()
        mock_get_conn.return_value = mock_client

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        with mock.patch(
            "dengbase.aws.s3_hook.open", mock.mock_open(), create=True
        ) as mocked_file_obj:
            hook.download_file("bucket", "key", "file_name")

            mocked_file_obj.assert_called_once_with("file_name", "wb")
            mock_client.download_fileobj.assert_called_once_with(
                "bucket", "key", mocked_file_obj.return_value
            )

    @mock.patch("dengbase.aws.s3_hook.S3Hook.get_conn")
    def test_download_file_io(self, mock_get_conn):

        mock_client = mock.MagicMock()
        mock_get_conn.return_value = mock_client

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")

        sio = StringIO()

        hook.download_file("bucket", "key", sio)
        mock_client.download_fileobj.assert_called_once_with("bucket", "key", sio)

    @mock_s3
    def test_copy_object(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        client.create_bucket(Bucket="dest-bucket")

        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        with tempfile.NamedTemporaryFile() as temp_file:
            temp_file.write(b"Content")
            temp_file.seek(0)
            hook.load_file_obj(temp_file, "key", "bucket")
            hook.copy_object(
                source_bucket_key="key",
                dest_bucket_key="dest-key",
                source_bucket_name="bucket",
                dest_bucket_name="dest-bucket",
            )
            self.assertTrue(
                hook.check_for_key(key="dest-key", bucket_name="dest-bucket")
            )

    @mock_s3
    def test_delete_single_object(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        hook.load_string("Contént", "my_key", "bucket")

        self.assertTrue(hook.check_for_key(key="my_key", bucket_name="bucket"))

        hook.delete_objects(bucket="bucket", keys="my_key")
        self.assertFalse(hook.check_for_key(key="my_key", bucket_name="bucket"))

    @mock_s3
    def test_delete_multiple_objects(self):
        client = boto3.client("s3")
        client.create_bucket(Bucket="bucket")
        hook = S3Hook(aws_access_key_id="access-key", aws_secret_access_key="secretkey")
        hook.load_string("Contént", "my_key", "bucket")
        hook.load_string("Contént", "another_key", "bucket")

        hook.delete_objects(bucket="bucket", keys=["my_key", "another_key"])
        self.assertFalse(hook.check_for_key(key="my_key", bucket_name="bucket"))
        self.assertFalse(hook.check_for_key(key="another_key", bucket_name="bucket"))
