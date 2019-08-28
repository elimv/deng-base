from base import Base
import sys
import os
import json
import snowflake.connector
from jinja2 import Template
from datetime import datetime
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from secrets_manager import SecretsManager


class SonderSnowflake:
    """Base class for interfacing with Snowflake"""

    def __init__(self,
                 user=None,
                 account=None,
                 role=None,
                 priv_key_info=None,
                 warehouse=None,
                 database=None,
                 schema=None,
                 password=None):
        self.base = Base("snowflake")
        self.gv = self.base.config
        self.log = self.base.logger
        if user is None:
            self.user = self.gv['default_user']
        else:
            self.user = user
        if account is None:
            self.account = self.gv['default_account']
        else:
            self.account = account
        if role is None:
            self.role = self.gv['default_role']
        else:
            self.role = role
        if warehouse is None:
            self.warehouse = self.gv['default_warehouse']
        else:
            self.warehouse = warehouse
        if database is None:
            self.database = self.gv['default_database']
        else:
            self.database = database
        if schema is None:
            self.schema = self.gv['default_schema']
        else:
            self.schema = schema

        self.password = password
        if self.password is None:
            # no password passed so implies use of key pair
            if priv_key_info is None:
                pk_info = eval(self.gv['default_priv_key_info'])
            else:
                # priv_key_info passed is a hash of values needed to use key pair for logging into snowflake
                pk_info = priv_key_info
            """set Snowflake connection"""
            # use key pair for connecting

            # get password from Secrets manager
            sm = SecretsManager(
                aws_access_key_id=os.environ['AWS_ACCESS_KEY_ID'],
                aws_secret_access_key=os.environ['AWS_SECRET_ACCESS_KEY'],
                aws_default_region=os.environ['AWS_DEFAULT_REGION'])
            secret = json.loads(
                sm.get_secret(pk_info['priv_key_aws_secret_name']))
            self.password = secret[self.user]

        # use password for connecting
        self.ctx = snowflake.connector.connect(user=self.user,
                                               password=self.password,
                                               account=self.account,
                                               warehouse=self.warehouse,
                                               database=self.database,
                                               schema=self.schema,
                                               autocommit=True)
        self.cs = self.ctx.cursor()

    def execute(self, sql):
        try:
            return self.cs.execute(sql)
        except Exception as e:
            self.log.error(e)

    def create_table(self, table_schema, env):
        sql = Template("""
        create table if not exists
        {{ database }}{{env}}.{{ schema }}.{{ tablename }} ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %}, {% endif %}{% endfor %}
        )
        """).render(database=table_schema['database'],
                    env=env,
                    schema=table_schema['schema'],
                    tablename=table_schema['tablename'],
                    columns=table_schema['columns'])
        self.execute(sql)

    def truncate_table(self, table_schema):
        sql = """
        truncate table
            {database}.{schema}.{tablenames}
        """.format(database=table_schema['database'],
                   schema=table_schema['schema'],
                   tablename=table_schema['tablename'])
        self.execute(sql)

    def insert(self, table_schema, insert_sql):
        sql = """
        insert into {database}.{schema}.{tablenames} (
        {insert_sql}
        )
        """.format(insert_sql=insert_sql,
                   database=table_schema['database'],
                   schema=table_schema['schema'],
                   tablename=table_schema['tablename'])
        self.execute(sql)

    def query_to_csv(self,
                     table_schema,
                     s3_location='data_staging/query_to_csv'):
        execution_ts = str(datetime.now().timestamp())
        execution_date = datetime.now().strftime("%Y-%m-%d")
        s3_key = "{}/{}/{}_{}.gz".format(s3_location, execution_date,
                                         tablename, execution_ts)
        select_query = Template("""
        select ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %}, {% endif %}{% endfor %}
        )
        from {{ database }}.{{ schema }}.{{ tablename }}
        """).render(database=table_schema['database'],
                    schema=table_schema['schema'],
                    tablename=table_schema['tablename'],
                    columns=table_schema['columns'])
        unload_query = """
            copy into {s3_key}
            from (
                {select_query}
            )
            credentials=(aws_key_id={aws_key_id} aws_secret_key={aws_secret_key})
            file_format = (
              TYPE ='csv'
              COMPRESSION='GZIP'
              ESCAPE_UNENCLOSED_FIELD = NONE
              ESCAPE = NONE
              FIELD_DELIMITER =","
              ENCODING='UTF-8'
            )
            single=true
            overwrite=true;
        """.format(s3_key=s3_key,
                   select_query=select_query,
                   aws_key_id=os.environ['AWS_ACCESS_KEY_ID'],
                   aws_secret_key=os.environ['AWS_SECRET_ACCESS_KEY'])
        self.execute(unload_query)

    def load_csv_from_s3(self,
                         table_schema,
                         s3_key,
                         date_format='AUTO',
                         time_format='AUTO'):
        load_query = """
        copy into {database}.{schema}.{tablenames}
        from {s3_key}
        credentials=(aws_key_id={aws_key_id} aws_secret_key={aws_secret_key})
        file_format=(
            TYPE ='csv'
            COMPRESSION=NONE
            ESCAPE_UNENCLOSED_FIELD = NONE
            ESCAPE = NONE
            FIELD_DELIMITER =","
            SKIP_HEADER=1
            DATE_FORMAT={date_format}
            TIME_FORMAT={time_format}
            TRIM_SPACE=True
            FIELD_OPTIONALLY_ENCLOSED_BY="\\042")
        """.format(database=table_schema['database'],
                   schema=table_schema['schema'],
                   tablename=table_schema['tablename'],
                   s3_key=s3_key,
                   aws_key_id=os.environ['AWS_ACCESS_KEY_ID'],
                   aws_secret_key=os.environ['AWS_SECRET_ACCESS_KEY'],
                   date_format=date_format,
                   time_format=time_format)
        self.execute(load_query)

    def ret_query(self, sql):
        """return all rows as list of dict"""
        cur = self.ctx.cursor(snowflake.connector.DictCursor)
        try:
            cur.execute(sql)
            rows = []
            for rec in cur:
                rows.append(rec)
        finally:
            cur.close()
        return rows

    def ret_table_metadata(self, database, schema, table):
        """return metadata about table"""
        sql = "show tables like '%s' in schema %s.%s" % (table, database, schema)
        print(sql)
        rows = self.ret_query(sql)
        if len(rows) > 0:
            sql = "describe table %s.%s.%s" % (database, schema, table)
            # print(sql)
            rows = self.ret_query(sql)
        return rows

    def close(self):
        """destructor"""
        self.cs.close()
        self.ctx.close()
