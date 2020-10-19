import datetime
import time

import boto3
from dengbase.aws.aws import Aws


class Athena(Aws):
    """ Wrapper for commonly used Athena tasks"""

    DEFAULT_QUERY_MAX_RESULTS = 1000
    FAST_QUERY_LIMIT_SECONDS = 3600
    SLEEP_DURATION = 2

    def __init__(
        self,
        aws_access_key_id=None,
        aws_secret_access_key=None,
        aws_default_region=None,
    ):
        Aws.__init__(self, aws_access_key_id, aws_secret_access_key, aws_default_region)
        self.client = boto3.client(
            service_name="athena",
            region_name=self.aws_default_region,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
        )
        self.today = datetime.datetime.utcnow().strftime("%Y-%m-%d-%H").split("-")
        self.athena_output_location = (
            self.gv["athena_output_location"]
            .replace("{{YYYY}}", self.today[0])
            .replace("{{MM}}", self.today[1])
            .replace("{{DD}}", self.today[2])
            .replace("{{HH}}", self.today[3])
        )

    def start_query(self, database, sql):
        """run sql query and return name of query"""
        response = self.client.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": database},
            ResultConfiguration={
                "OutputLocation": self.athena_output_location,
                "EncryptionConfiguration": {"EncryptionOption": "SSE_S3"},
            },
        )
        return response["QueryExecutionId"]

    def ret_query_execution(self, query_execution_id):
        """ return query execution status and metadata"""
        response = self.client.get_query_execution(QueryExecutionId=query_execution_id)
        return response

    def ret_next_query_result(
        self, query_execution_id, next_token=None, max_results=DEFAULT_QUERY_MAX_RESULTS
    ):
        """return next result of running sql in athena"""
        if next_token is None:
            response = self.client.get_query_results(
                QueryExecutionId=query_execution_id, MaxResults=max_results
            )
        else:
            response = self.client.get_query_results(
                QueryExecutionId=query_execution_id,
                NextToken=next_token,
                MaxResults=max_results,
            )
        return response

    def ret_fast_query(self, database, sql):
        """return results of query expected to not take too long"""
        query_execution_id = self.start_query(database, sql)
        elapsed_seconds = 0
        while True:
            response = self.ret_query_execution(query_execution_id)
            query_state = response["QueryExecution"]["Status"]["State"]
            if query_state == "SUCCEEDED":
                ### query has completed, return results
                result = self.ret_next_query_result(query_execution_id)
                return result["ResultSet"]["Rows"]
            elif query_state not in ["QUEUED", "RUNNING"]:
                ### query has either been cancelled or failed
                return None
            else:
                ### query is in RUNNING or QUEUED state
                time.sleep(self.SLEEP_DURATION)
                elapsed_seconds += self.SLEEP_DURATION
                if elapsed_seconds > Athena.FAST_QUERY_LIMIT_SECONDS:
                    return None
