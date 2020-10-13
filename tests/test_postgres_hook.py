from unittest import TestCase, mock

import pandas as pd
from dengbase.postgres_hook import PostgresHook
from psycopg2 import (
    DatabaseError,
    DataError,
    InternalError,
    OperationalError,
    ProgrammingError,
)

DEFAULT_ENV = {}
DEFAULT_BASE_CONFIG = {}

PG2_ERRORS = (
    DatabaseError,
    DataError,
    InternalError,
    OperationalError,
    ProgrammingError,
)


class TestPostgresHook(TestCase):
    def setUp(self):
        base_config_patch = mock.patch(
            "dengbase.postgres_hook.Base.config", DEFAULT_BASE_CONFIG
        )
        self.base_config_patcher = base_config_patch.start()

        base_logger_patch = mock.patch("dengbase.postgres_hook.Base.logger")
        self.base_logger_patcher = base_logger_patch.start()

        self.env_patcher = mock.patch("dengbase.postgres_hook.os.environ", DEFAULT_ENV)
        self.env_patcher.start()

        self.hook = PostgresHook(
            schema="schema",
            host="host",
            login="login",
            password="password",
            port="5000",
        )

    def tearDown(self):
        self.base_logger_patcher.stop()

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
        base_config_patch = mock.patch(
            "dengbase.postgres_hook.Base.config", DEFAULT_BASE_CONFIG
        )
        self.base_config_patcher = base_config_patch.start()

        base_logger_patch = mock.patch("dengbase.postgres_hook.Base.logger")
        self.base_logger_patcher = base_logger_patch.start()

        self.env_patcher = mock.patch("dengbase.postgres_hook.os.environ", DEFAULT_ENV)
        self.env_patcher.start()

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

    def tearDown(self):
        self.base_logger_patcher.stop()

    def test_execute_success(self):
        sql = "sql"
        self.hook.execute(sql)
        self.engine.execute.assert_called_once_with(sql)

    def test_execute_success_commit(self):
        sql = "sql"
        self.hook.execute(sql, commit=True)
        self.engine.execute.assert_called_once_with(f"{sql};COMMIT;")

    def test_execute_error(self):
        sql = "sql"

        for error in PG2_ERRORS:
            self.engine.execute.side_effect = error("an error")

            with self.assertRaises(error):
                self.hook.execute(sql)

        self.assertEqual(self.hook.log.error.call_count, len(PG2_ERRORS))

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
            self.assertEqual(m.call_args[0], (filename, "r+"))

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

    # def test_create_table_exists(self):
    #     schema = {
    #         "database": "database",
    #         "schema": "schema",
    #         "tablename": "tablename",
    #         "columns": [["letters", "varchar(128)"], ["numbers", "bigint"]],
    #     }

    #     env = "staging"

    #     sql = """
    #     create table databasestaging.schema.tablename if
    #         (
    #             letters varchar(128),
    #             numbers bigint
    #         )
    #     """

    #     self.hook.create_table(schema, env, True)
    #     self.engine.execute.assert_called_once_with(sql)

    # def test_create_table_not_exist(self):
    #     schema = {
    #         "database": "database",
    #         "schema": "schema",
    #         "tablename": "tablename",
    #         "columns": [["letters", "varchar(128)"], ["numbers", "bigint"]],
    #     }

    #     env = "staging"

    #     sql = """
    #     create table databasestaging.schema.tablename
    #     (letters varchar(128), numbers bigint)
    #     """
    #     self.hook.create_table(schema, env, False)
    #     self.engine.execute.assert_called_once_with(sql)

    def test_vacuum(self):
        sql = "sql"

        self.hook._vacuum(sql)
        self.engine.raw_connection.assert_called_once()
        self.cur.execute.assert_called_once_with(sql)

    def test_dipose(self):
        self.hook.dispose()
        self.engine.dispose.assert_called_once()
