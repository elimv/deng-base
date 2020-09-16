import boto3
from dengbase.aws import Aws


class Dms(Aws):
    """ Wrapper for commonly used Dms tasks"""

    def __init__(self, aws_access_key_id=None, aws_secret_access_key=None, aws_default_region=None):
        Aws.__init__(self, aws_access_key_id, aws_secret_access_key, aws_default_region)
        self.client = boto3.client(service_name="dms", region_name=self.aws_default_region,
                                   aws_access_key_id=self.aws_access_key_id,
                                   aws_secret_access_key=self.aws_secret_access_key)

    def describe_replication_tasks(self, task_list, filter_name="replication-task-arn"):
        """Returns information about replication tasks for your account in the current region"""
        response = self.client.describe_replication_tasks(
            Filters=[
                {
                    'Name': filter_name,
                    'Values': [task_list]
                },
            ]
        )
        return response

    def start_replication_task(self, task_arn, task_type):
        response = self.client.start_replication_task(
            ReplicationTaskArn=task_arn,
            StartReplicationTaskType=task_type
        )
        return response

    def describe_table_stats(self, replication_task_arn):
        """Returns information about tables in replication task"""
        response = self.client.describe_table_statistics(ReplicationTaskArn=replication_task_arn)
        return response
