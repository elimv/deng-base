from datetime import datetime
from itertools import cycle
from unittest import TestCase, mock

from dengbase.aws.athena import Athena

BASE_CONFIG = {
    "aws_default_region": "us-east-1",
    "athena_output_location": "s3://aws-athena-query-results-123456890-us-east-1/"
    "{{YYYY}}/{{MM}}/{{DD}}/{{HH}}",
}


class TestAthena(TestCase):
    def setUp(self):
        self.base_patch = mock.patch("dengbase.aws.aws.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = mock.MagicMock()

        self.date_patch = mock.patch("dengbase.aws.athena.datetime.datetime")
        self.patched_date = self.date_patch.start()
        self.patched_date.utcnow.return_value = datetime(2020, 12, 30, 00)

    def tearDown(self):
        self.base_patch.stop()
        self.date_patch.stop()

    def test_init_hook(self):

        hook = Athena()

        self.assertListEqual(hook.today, ["2020", "12", "30", "00"])
        expected_output_location = (
            "s3://aws-athena-query-results-123456890-us-east-1/2020/12/30/00"
        )
        self.assertEqual(hook.athena_output_location, expected_output_location)

    @mock.patch("dengbase.aws.athena.boto3.client")
    def test_start_query(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = Athena()
        hook.start_query(database="database", sql="sql")

        mock_client.start_query_execution.called_once_with(
            QueryString="sql",
            QueryExecutionContext={"Database": "database"},
            ResultConfiguration={
                "OutputLocation": hook.athena_output_location,
                "EncryptionConfiguration": {"EncryptionOption": "SSE_S3"},
            },
        )

    @mock.patch("dengbase.aws.athena.boto3.client")
    def test_ret_query_execution(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = Athena()
        hook.ret_query_execution(query_execution_id="query_execution_id")

        mock_client.get_query_execution.called_once_with(
            QueryExecutionId="query_execution_id"
        )

    @mock.patch("dengbase.aws.athena.boto3.client")
    def test_ret_next_query_result(self, mock_aws_client):
        mock_client = mock.MagicMock()
        mock_aws_client.return_value = mock_client

        hook = Athena()
        hook.ret_next_query_result(
            query_execution_id="query_execution_id", next_token=None
        )

        mock_client.get_query_results.called_once_with(
            QueryExecutionId="query_execution_id",
            MaxResults=Athena.DEFAULT_QUERY_MAX_RESULTS,
        )

        hook.ret_next_query_result(
            query_execution_id="query_execution_id", next_token="next-token"
        )
        mock_client.get_query_results.called_once_with(
            QueryExecutionId="query_execution_id",
            NextToken="next-token",
            MaxResults=Athena.DEFAULT_QUERY_MAX_RESULTS,
        )

    @mock.patch("dengbase.aws.athena.time.sleep")
    @mock.patch("dengbase.aws.athena.Athena.start_query")
    @mock.patch("dengbase.aws.athena.Athena.ret_query_execution")
    @mock.patch("dengbase.aws.athena.Athena.ret_next_query_result")
    def test_ret_fast_query_success(
        self,
        mock_ret_next_query_result,
        mock_ret_query_execution,
        mock_start_query,
        mock_sleep,
    ):

        mock_start_query.return_value = "execution-id"

        query_execution_side_effects = [
            {
                "QueryExecution": {"Status": {"State": "QUEUED"}},
            },
            {
                "QueryExecution": {"Status": {"State": "RUNNING"}},
            },
            {
                "QueryExecution": {"Status": {"State": "SUCCEEDED"}},
            },
        ]
        mock_ret_query_execution.side_effect = query_execution_side_effects
        mock_ret_next_query_result.return_value = {"ResultSet": {"Rows": "rows"}}

        hook = Athena()
        results = hook.ret_fast_query(database="database", sql="sql")

        mock_start_query.assert_called_once_with("database", "sql")
        mock_ret_query_execution.assert_called_with("execution-id")
        self.assertEqual(mock_ret_query_execution.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)
        self.assertEqual(results, "rows")

    @mock.patch("dengbase.aws.athena.time.sleep")
    @mock.patch("dengbase.aws.athena.Athena.start_query")
    @mock.patch("dengbase.aws.athena.Athena.ret_query_execution")
    @mock.patch("dengbase.aws.athena.Athena.ret_next_query_result")
    def test_ret_fast_query_failed(
        self,
        mock_ret_next_query_result,
        mock_ret_query_execution,
        mock_start_query,
        mock_sleep,
    ):

        mock_start_query.return_value = "execution-id"

        query_execution_side_effects = [
            {
                "QueryExecution": {"Status": {"State": "QUEUED"}},
            },
            {
                "QueryExecution": {"Status": {"State": "RUNNING"}},
            },
            {
                "QueryExecution": {"Status": {"State": "FAILED"}},
            },
        ]
        mock_ret_query_execution.side_effect = query_execution_side_effects
        mock_ret_next_query_result.return_value = {"ResultSet": {"Rows": "rows"}}

        hook = Athena()
        results = hook.ret_fast_query(database="database", sql="sql")

        mock_start_query.assert_called_once_with("database", "sql")
        mock_ret_query_execution.assert_called_with("execution-id")
        self.assertEqual(mock_ret_query_execution.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)
        self.assertEqual(mock_ret_next_query_result.call_count, 0)
        self.assertIsNone(results)

    @mock.patch("dengbase.aws.athena.time.sleep")
    @mock.patch("dengbase.aws.athena.Athena.start_query")
    @mock.patch("dengbase.aws.athena.Athena.ret_query_execution")
    @mock.patch("dengbase.aws.athena.Athena.ret_next_query_result")
    def test_ret_fast_query_timed_out(
        self,
        mock_ret_next_query_result,
        mock_ret_query_execution,
        mock_start_query,
        mock_sleep,
    ):

        mock_start_query.return_value = "execution-id"

        queued_status = [
            {
                "QueryExecution": {"Status": {"State": "QUEUED"}},
            }
        ]

        query_execution_side_effects = cycle(queued_status)
        mock_ret_query_execution.side_effect = query_execution_side_effects
        mock_ret_next_query_result.return_value = {"ResultSet": {"Rows": "rows"}}

        hook = Athena()
        results = hook.ret_fast_query(database="database", sql="sql")
        time_out_limit = Athena.FAST_QUERY_LIMIT_SECONDS

        self.assertAlmostEqual(
            mock_sleep.call_count, (time_out_limit / Athena.SLEEP_DURATION) + 1
        )
        self.assertAlmostEqual(
            mock_ret_query_execution.call_count,
            (time_out_limit / Athena.SLEEP_DURATION) + 1,
        )
        self.assertEqual(mock_ret_next_query_result.call_count, 0)
        self.assertIsNone(results)
