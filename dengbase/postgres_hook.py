import os
import pandas as pd
import sqlalchemy
from jinja2 import Template
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from typing import Any, Dict, Optional, Tuple

from dengbase.base import BaseHook


class PostgresHook(BaseHook):
    def __init__(self, login=None, password=None, host=None, port=None, schema=None, context=None):
        super().__init__(context=context)

        self.schema = schema
        self.host = host
        self.login = login
        self.password = password
        self.port = port

        self._conn = None

    @property
    def conn(self):
        if self._conn is None:
            conn = self.get_db_engine(self.url)
            self._conn = conn
        else:
            conn = self._conn
        return conn

    @property
    def url(self):
        return f"postgresql://{self.login}:{self.password}@{self.host}:{self.port}/{self.schema}"

    def _prepare_df_for_write(self, df, columns):
        target_columns = columns
        # Ensure we have all of the right columns
        for col in target_columns:
            if col[0] not in df.columns:
                raise ValueError("Dataframe missing column %s", col[0])
        # Ensure column ordering is appropriate
        df = df.loc[:, [col[0] for col in target_columns]]
        return df

    def get_db_engine(self, url, **kwargs):
        """SQLAlchemy engine from db alias

        :param url: url string
        :param kwargs: kwargs for sqlalchemy.create_engine
        :return: sqlalchemy engine
        """
        return sqlalchemy.create_engine(
            url,
            connect_args={
                "keepalives": 1,
                "keepalives_idle": 60,
                "keepalives_interval": 60,
            },
            **kwargs,
        )

    def execute(self, sql, commit=False):
        try:
            if commit:
                sql = sql + ";COMMIT;"
            return self.conn.execute(sql)
        except Exception as e:
            self.log.error(e)
            raise e

    def query(
        self,
        query: str,
        query_params: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Tuple[Any]]:
        """[]

        Args:
            query (str): [raw sql]
            query_params (Optional[Dict[str, Any]], optional): [raw sql params]. Defaults to None.

        Raises:
            e: [bubbles up exception up the callstack]

        Returns:
            [type]: [fetched results]
        """

        # raw connections managed by sqlalchelmy
        # has no context managers afaik
        try:
            conn = self.conn.raw_connection()
            cur = conn.cursor()

            if query_params:
                cur.execute(query, query_params)
            else:
                cur.execute(query)

            results = cur.fetchall()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            cur.close()
            conn.close()

        return results

    def fetch_first(self, query: str, query_params: Optional[Dict[str, Any]] = None) -> Any:
        """[fetches the first item within query results]

        Args:
            query (str): [raw sql]
            query_params (Optional[Dict[str, Any]], optional): [description]. Defaults to None.

        Raises:
            e: [bubbles up exception up the callstack]

        Returns:
            Any: [first result returned by the query]
        """

        # raw connections managed by sqlalchelmy
        # has no context managers afaik
        try:
            conn = self.conn.raw_connection()
            cur = conn.cursor()

            if query_params:
                cur.execute(query, query_params)
            else:
                cur.execute(query)

            results = cur.fetchone()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            cur.close()
            conn.close()

        return results[0]

    def copy_expert(self, sql, filename, open=open):
        """
        Executes SQL using psycopg2 copy_expert method.
        Necessary to execute COPY command without access to a superuser.
        Note: if this method is called with a "COPY FROM" statement and
        the specified input file does not exist, it creates an empty
        file and no data is loaded, but the operation succeeds.
        So if users want to be aware when the input file does not exist,
        they have to check its existence by themselves.
        """
        if not os.path.isfile(filename):
            with open(filename, "w"):
                pass

        with open(filename, "r+") as file:
            connection = self.conn.raw_connection()
            cur = connection.cursor()
            cur.copy_expert(sql, file)
            connection.commit()
            cur.close()
            connection.close()

    def df_to_table(self, df, database, schema, table_name, columns):
        df = self._prepare_df_for_write(df, columns)
        print("Writing dataframe to {}.{}.{}".format(database, schema, table_name))
        df.to_sql(
            name=table_name,
            con=self.conn,
            if_exists="append",
            schema=schema,
            index=False,
        )
        print("Success writing {}.{}.{}".format(database, schema, table_name))

    def query_to_df(self, query, **kwargs):
        return pd.read_sql_query(query, self.conn, **kwargs)

    def create_table(self, table_schema, env, if_not_exists=True):
        sql = Template(
            """
        create table{% if if_not_exists %} if not exists{% endif %}
        {{ database }}{{env}}.{{ schema }}.{{ tablename }} ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %},{% endif %}{% endfor %}
        )
        """
        ).render(
            database=table_schema["database"],
            env=env,
            schema=table_schema["schema"],
            tablename=table_schema["tablename"],
            columns=table_schema["columns"],
            if_not_exists=if_not_exists,
        )

        self.execute(sql)

    def _vacuum(self, sql_vacuum):
        connection = self.conn.raw_connection()
        connection.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = connection.cursor()
        cursor.execute(sql_vacuum)

    def dispose(self):
        self.conn.dispose()
