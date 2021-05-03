import pandas as pd
from psycopg2 import DatabaseError, DataError, InternalError, OperationalError, ProgrammingError
from unittest import TestCase, mock

from dengbase.postgres_hook import PostgresHook

PG2_ERRORS = (
    DatabaseError,
    DataError,
    InternalError,
    OperationalError,
    ProgrammingError,
)

# BASE_CONFIG = {}


class TestPostgresHook(TestCase):
    def setUp(self):
        self.hook = PostgresHook(
            schema="schema",
            host="host",
            login="login",
            password="password",
            port="5000",
        )

    def test_url(self):
        url = "postgresql://login:password@host:5000/schema"
        self.assertEqual(self.hook.url, url)

    @mock.patch("dengbase.postgres_hook.sqlalchemy")
    def test_get_db_engine_url(self, mocked_sql_alchemy):
        url = self.hook.url
        default_connect_args = {
            "keepalives": 1,
            "keepalives_idle": 60,
            "keepalives_interval": 60,
        }
        self.hook.get_db_engine(url)
        mocked_sql_alchemy.create_engine.assert_called_once_with(
            url, connect_args=default_connect_args
        )


class TestPatchedPostgresHook(TestCase):
    def setUp(self):

        self.engine = engine = mock.MagicMock()

        self.conn = mock.MagicMock()
        self.cur = mock.MagicMock()

        self.engine.raw_connection.return_value = self.conn
        self.conn.cursor.return_value = self.cur

        class PatchedPostgresHook(PostgresHook):
            def get_db_engine(self, url, **kwargs):
                return engine

        self.hook = PatchedPostgresHook(
            schema="schema",
            host="host",
            login="login",
            password="password",
            port="5000",
        )

    def test_execute_success(self):
        sql = "sql"
        self.hook.execute(sql)
        self.engine.execute.assert_called_once_with(sql)

    def test_execute_success_commit(self):
        sql = "sql"
        self.hook.execute(sql, commit=True)
        self.engine.execute.assert_called_once_with(f"{sql};COMMIT;")

    @mock.patch("dengbase.postgres_hook.PostgresHook.log")
    def test_execute_error(self, mocked_log):
        sql = "sql"

        for error in PG2_ERRORS:
            self.engine.execute.side_effect = error("an error")

            with self.assertRaises(error):
                self.hook.execute(sql)

        self.assertEqual(mocked_log.error.call_count, len(PG2_ERRORS))

    def test_copy_expert(self):
        m = mock.mock_open(read_data="foo")
        with mock.patch("dengbase.postgres_hook.open", m):
            sql = "sql"
            filename = "filename"

            self.cur.fetchall.return_value = None

            self.assertEqual(None, self.hook.copy_expert(sql, filename, open=m))

            assert self.conn.close.call_count == 1
            assert self.cur.close.call_count == 1
            assert self.conn.commit.call_count == 1
            self.cur.copy_expert.assert_called_once_with(sql, m.return_value)
            m.assert_called_with(filename, "r+")

    def test_df_to_table(self):
        data = {"letters": ["a", "b"], "numbers": [1, 2]}
        df = pd.DataFrame(data)

        database = "database"
        schema = "schema"
        table_name = "table_name"

        columns = [["letters", "varchar(128)"], ["numbers", "bigint"]]

        with mock.patch("dengbase.postgres_hook.pd.DataFrame.to_sql") as mock_sql:
            self.hook.df_to_table(
                df=df,
                database=database,
                schema=schema,
                table_name=table_name,
                columns=columns,
            )

            mock_sql.assert_called_once_with(
                name=table_name,
                con=self.engine,
                if_exists="append",
                schema=schema,
                index=False,
            )

    def test_prepare_df_for_write_success(self):
        data = {"letters": ["a", "b"], "numbers": [1, 2]}
        df = pd.DataFrame(data)
        columns = [["letters", "varchar(128)"], ["numbers", "bigint"]]

        resulting_df = self.hook._prepare_df_for_write(df, columns)

        pd.testing.assert_frame_equal(df, resulting_df)

    def test_prepare_df_for_write_wrong_df_column_order(self):
        data = {
            "letters": ["a", "b"],
            "numbers": [1, 2],
        }
        df = pd.DataFrame(data)
        columns = [["numbers", "bigint"], ["letters", "varchar(128)"]]

        resulting_df = self.hook._prepare_df_for_write(df, columns)

        with self.assertRaises(AssertionError):
            pd.testing.assert_frame_equal(df, resulting_df)

        self.assertEqual(["numbers", "letters"], list(resulting_df.columns))

    def test_prepare_df_for_write_wrong_df_column_def_order(self):
        data = {
            "numbers": [1, 2],
            "letters": ["a", "b"],
        }
        df = pd.DataFrame(data)
        columns = [["letters", "varchar(128)"], ["numbers", "bigint"]]

        resulting_df = self.hook._prepare_df_for_write(df, columns)

        with self.assertRaises(AssertionError):
            pd.testing.assert_frame_equal(df, resulting_df)

        self.assertEqual(["letters", "numbers"], list(resulting_df.columns))

    def test_query_to_df(self):
        sql = "sql"

        with mock.patch("dengbase.postgres_hook.pd.read_sql_query") as mock_read:
            self.hook.query_to_df(query=sql)
            mock_read.assert_called_once_with(sql, self.engine)

    @mock.patch("dengbase.postgres_hook.PostgresHook.execute")
    def test_create_table_exists(self, mock_execute):
        schema = {
            "database": "database",
            "schema": "schema",
            "tablename": "tablename",
            "columns": [["letters", "varchar(128)"], ["numbers", "bigint"]],
        }

        env = "staging"

        expected_sql = """
        create table if not exists
        databasestaging.schema.tablename (
            letters varchar(128),
            numbers bigint
        )
        """

        self.hook.create_table(table_schema=schema, env=env, if_not_exists=True)
        mock_execute.assert_called_once_with(expected_sql)

    @mock.patch("dengbase.postgres_hook.PostgresHook.execute")
    def test_create_table_not_exists(self, mock_execute):
        schema = {
            "database": "database",
            "schema": "schema",
            "tablename": "tablename",
            "columns": [["letters", "varchar(128)"], ["numbers", "bigint"]],
        }

        env = "staging"

        expected_sql = """
        create table
        databasestaging.schema.tablename (
            letters varchar(128),
            numbers bigint
        )
        """

        self.hook.create_table(table_schema=schema, env=env, if_not_exists=False)
        mock_execute.assert_called_once_with(expected_sql)

    def test_vacuum(self):
        sql = "sql"

        self.hook._vacuum(sql)
        self.engine.raw_connection.assert_called_once()
        self.cur.execute.assert_called_once_with(sql)

    def test_dipose(self):
        self.hook.dispose()
        self.engine.dispose.assert_called_once()

    def test_query_successful_with_params(self):
        sql = "sql"
        query_params = {"param_1": 1, "param_2": 2}
        self.hook.query(query=sql, query_params=query_params)

        assert self.conn.close.call_count == 1
        assert self.cur.close.call_count == 1
        assert self.cur.fetchall.call_count == 1

        self.cur.execute.assert_called_once_with(sql, query_params)

    def test_query_successful_without_params(self):
        sql = "sql"
        self.hook.query(query=sql)

        assert self.conn.close.call_count == 1
        assert self.cur.close.call_count == 1
        assert self.cur.fetchall.call_count == 1

        self.cur.execute.assert_called_once_with(sql)

    def test_fetch_first_successful_with_params(self):
        sql = "sql"
        query_params = {"param_1": 1, "param_2": 2}
        self.hook.query(query=sql, query_params=query_params)

        assert self.conn.close.call_count == 1
        assert self.cur.close.call_count == 1
        assert self.cur.fetchall.call_count == 1

        self.cur.execute.assert_called_once_with(sql, query_params)

    def test_fetch_first_successful_without_params(self):
        sql = "sql"
        self.cur.fetchone.return_value = ("ix_0", "ix_1", "ix_2")
        result = self.hook.fetch_first(query=sql)

        assert result == "ix_0"

        assert self.conn.close.call_count == 1
        assert self.cur.close.call_count == 1
        assert self.cur.fetchone.call_count == 1

        self.cur.execute.assert_called_once_with(sql)

    def test_query_error(self):
        self.cur.execute.side_effect = ProgrammingError

        sql = "sql"

        with self.assertRaises(ProgrammingError):
            self.hook.query(sql)

        assert self.conn.close.call_count == 1
        assert self.cur.close.call_count == 1
        assert self.conn.rollback.call_count == 1

    def test_fetch_first_error(self):
        self.cur.execute.side_effect = ProgrammingError

        sql = "sql"

        with self.assertRaises(ProgrammingError):
            self.hook.query(sql)

        assert self.conn.close.call_count == 1
        assert self.cur.close.call_count == 1
        assert self.conn.rollback.call_count == 1
