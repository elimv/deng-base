import os
import psycopg2
import pandas as pd
from base import Base
import psycopg2.extras
import psycopg2.extensions
from jinja2 import Template
from contextlib import closing


class PostgresHook():
    """
    Interact with Postgres.
    You can specify ssl parameters in the extra field of your connection
    as ``{"sslmode": "require", "sslcert": "/path/to/cert.pem", etc}``.
    Also you can choose cursor as ``{"cursor": "dictcursor"}``. Refer to the
    psycopg2.extras for more details.
    Note: For Redshift, use keepalives_idle in the extra connection parameters
    and set it to less than 300 seconds.
    Note: For AWS IAM authentication, use iam in the extra connection parameters
    and set it to true. Leave the password field empty. This will use the
    "aws_default" connection to get the temporary token unless you override
    in extras.
    extras example: ``{"iam":true, "aws_conn_id":"my_aws_conn"}``
    For Redshift, also use redshift in the extra connection parameters and
    set it to true. The cluster-identifier is extracted from the beginning of
    the host field, so is optional. It can however be overridden in the extra field.
    extras example: ``{"iam":true, "redshift":true, "cluster-identifier": "my_cluster_id"}``
    """
    supports_autocommit = True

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
        self.conn = psycopg2.connect(**conn_args)

    def execute(self, sql):
        try:
            return self.conn.cursor().execute(sql)
        except Exception as e:
            self.log.error(e)

    def get_conn(self):
        conn_args = dict(host=self.host,
                         user=self.login,
                         password=self.password,
                         dbname=self.schema,
                         port=self.port)
        self.conn = psycopg2.connect(**conn_args)
        return self.conn

    def query_to_df(self, query, **kwargs):
        return pd.read_sql_query(query, self.conn, **kwargs)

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
            with closing(self.get_conn()) as conn:
                with closing(conn.cursor()) as cur:
                    cur.copy_expert(sql, file)
                    file.truncate(file.tell())
                    conn.commit()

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

    def bulk_load(self, table, tmp_file):
        """
        Loads a tab-delimited file into a database table
        """
        self.copy_expert("COPY {table} FROM STDIN".format(table=table),
                         tmp_file)

    def bulk_dump(self, table, tmp_file):
        """
        Dumps a database table into a tab-delimited file
        """
        self.copy_expert("COPY {table} TO STDOUT".format(table=table),
                         tmp_file)
