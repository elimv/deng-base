import pandas as pd
from base import Base
from jinja2 import Template
import sqlalchemy
import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT


class PostgresHook():
    def __init__(self, *args, **kwargs):
        self.base = Base("snowflake")
        self.gv = self.base.config
        self.log = self.base.logger
        self.schema = kwargs.pop("schema", None)
        self.host = kwargs.pop("host", None)
        self.login = kwargs.pop("login", None)
        self.password = kwargs.pop("password", None)
        self.port = kwargs.pop("port", None)
        conn_args = dict(host=self.host,
                         user=self.login,
                         password=self.password,
                         dbname=self.schema,
                         port=self.port)
        postgres_url = "postgresql://{user}:{password}@{host}:{port}/{schema}".format(
            user=self.login,
            password=self.password,
            host=self.host,
            schema=self.schema,
            port=self.port)
        self.conn = self.get_db_engine(postgres_url)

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
        return sqlalchemy.create_engine(url,
                                        connect_args={
                                            "keepalives": 1,
                                            "keepalives_idle": 60,
                                            "keepalives_interval": 60
                                        },
                                        **kwargs)

    def execute(self, sql, commit=False):
        try:
            if commit:
                sql = sql + ";COMMIT;"
            return self.conn.execute(sql)
        except Exception as e:
            self.log.error(e)
            raise e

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
            with open(filename, 'w'):
                pass

        with open(filename, 'r+') as file:
            connection = self.conn.raw_connection()
            cur = connection.cursor()
            cur.copy_expert(sql, file)
            connection.commit()
            cur.close()
            connection.close()

    def df_to_table(self, df, database, schema, table_name, columns):
        df = self._prepare_df_for_write(df, columns)
        print("Writing dataframe to {}.{}.{}".format(database, schema,
                                                     table_name))
        df.to_sql(name=table_name,
                  con=self.conn,
                  if_exists='append',
                  schema=schema,
                  index=False)
        print("Success writing {}.{}.{}".format(database, schema, table_name))

    def query_to_df(self, query, **kwargs):
        return pd.read_sql_query(query, self.conn, **kwargs)

    def create_table(self, table_schema, env, if_not_exists=True):
        sql = Template("""
        create table {% if if_not_exists %}if not exists{% endif %}
        {{ database }}{{env}}.{{ schema }}.{{ tablename }} ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %}, {% endif %}{% endfor %}
        )
        """).render(database=table_schema['database'],
                    env=env,
                    schema=table_schema['schema'],
                    tablename=table_schema['tablename'],
                    columns=table_schema['columns'],
                    if_not_exists=if_not_exists)
        print(sql)
        self.execute(sql)

    def _vacuum(self, sql_vacuum):
        connection = self.conn.raw_connection()
        connection.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = connection.cursor()
        cursor.execute(sql_vacuum)


    def dispose(self):
        self.conn.dispose()