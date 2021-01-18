from unittest import TestCase, mock

from dengbase.aws.dms import Dms

BASE_CONFIG = {"aws_default_region": "us-east-1"}


class TestDMS(TestCase):
    def setUp(self):
        self.base_patch = mock.patch("dengbase.aws.aws.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = mock.MagicMock()

    def tearDown(self):
        self.base_patch.stop()

    @mock.patch("dengbase.aws.dms.boto3.client")
    def test_describe_replication_tasks(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = Dms()

        hook.describe_replication_tasks(task_list=["bob"])
        mock_client.describe_replication_tasks.assert_called_once_with(
            Filters=[
                {"Name": "replication-task-arn", "Values": [["bob"]]},
            ]
        )

    @mock.patch("dengbase.aws.dms.boto3.client")
    def test_start_replication_task(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = Dms()

        hook.start_replication_task(task_type="task_type", task_arn="task_arn")
        mock_client.start_replication_task.assert_called_once_with(
            ReplicationTaskArn="task_arn", StartReplicationTaskType="task_type"
        )

    @mock.patch("dengbase.aws.dms.boto3.client")
    def test_describe_table_stats(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = Dms()

        hook.describe_table_stats(replication_task_arn="replication_task_arn")
        mock_client.describe_table_statistics.assert_called_once_with(
            ReplicationTaskArn="replication_task_arn"
        )
