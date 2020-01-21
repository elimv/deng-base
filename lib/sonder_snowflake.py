from base import Base
import re
import os
import csv
import json
import pandas as pd
import snowflake.connector
from jinja2 import Template
from datetime import datetime
import sqlalchemy
from snowflake.sqlalchemy import URL
from sqlalchemy import text


class SonderSnowflake:
    """Base class for interfacing with Snowflake"""
    def __init__(self,
                 user=None,
                 account=None,
                 role=None,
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
            self.password = os.getenv("SNOWFLAKE_PASSWORD")

        # use password for connecting
        self.log.info('User: ' + self.user)
        self.log.info('Default user: ' + self.gv['default_user'])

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
            raise e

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
        self.log.info(sql)
        self.execute(sql)

    def truncate_table(self, table_schema):
        sql = """
        truncate table
            {database}.{schema}.{tablename}
        """.format(database=table_schema['database'],
                   schema=table_schema['schema'],
                   tablename=table_schema['tablename'])
        self.execute(sql)

    def insert_from_df(self, df, schema, if_exists=None):
        """
        df.to_sql only works with sqlalchemy and since we use
        snowflake.connector, had to create a connection using
        sqlalchemy just for this function.
        Didn't update SonderSnowflake to sqlalchemy instead of
        snowflake.connector because sqlalchemy doesn't have a cursor
        and some downstream jobs leverage cursor from SonderSnowflake
        """
        engine = sqlalchemy.create_engine(
            URL(account=self.account,
                user=self.user,
                password=self.password,
                database=self.database,
                warehouse=self.warehouse,
                role=self.role,
                cache_column_metadata=True))
        df.to_sql(schema['tablename'],
                  con=engine,
                  index=False,
                  schema=schema['schema'],
                  if_exists=if_exists)
        self.log.info("Inserted df to %s.%s.%s", schema['database'],
                      schema['schema'], schema['tablename'])
        engine.dispose()

    def insert(self, table_schema, insert_sql):
        sql = """
        insert into {database}.{schema}.{tablename} (
        {insert_sql}
        )
        """.format(insert_sql=insert_sql,
                   database=table_schema['database'],
                   schema=table_schema['schema'],
                   tablename=table_schema['tablename'])
        self.execute(sql)

    def query_to_df(self, query, **kwargs):
        return pd.read_sql_query(query, self.ctx, **kwargs)

    def create_file_format(self,
                           format_name,
                           file_type='CSV',
                           compression='GZIP',
                           escape_unenclosed_field='NONE',
                           escape='NONE',
                           field_delimeter=',',
                           encoding='UTF-8',
                           date_format='AUTO',
                           time_format='AUTO',
                           skip_header=1,
                           trim_space=True,
                           field_optionally_enclosed_by='\\042',
                           optional_string):
        format_query = """
            CREATE FILE FORMAT IF NOT EXISTS {format_name}
            TYPE = {file_type}
            COMPRESSION='{compression}
            ESCAPE_UNENCLOSED_FIELD = {escape_unenclosed_field}
            ESCAPE = {escape}
            FIELD_DELIMITER ={field_delimeter}
            ENCODING={encoding}
            DATE_FORMAT={date_format}
            TIME_FORMAT={time_format}
            SKIP_HEADER={skip_header}
            TRIM_SPACE={trim_space}
            FIELD_OPTIONALLY_ENCLOSED_BY={ield_optionally_enclosed_by}
            {optional_string}
            """.format(format_name=format_name,
                       file_type=file_type,
                       compression=compression,
                       escape_unenclosed_field=escape_unenclosed_field,
                       escape=escape,
                       field_delimeter=field_delimeter,
                       encoding=encoding,
                       date_format=date_format,
                       time_format=time_format,
                       skip_header=skip_header,
                       trim_space=trim_space,
                       field_optionally_enclosed_by=field_optionally_enclosed_by
                       optional_string=optional_string
                )
        self.execute(format_query)

    def query_to_csv(self,
                     table_schema,
                     s3_location='data_staging/query_to_csv',
                     aws_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
                     aws_secret_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
                     aws_session_token=os.getenv('AWS_SESSION_TOKEN'),
                     file_format=create_file_format(default)):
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
            credentials=(aws_key_id={aws_key_id} aws_secret_key={aws_secret_key} aws_token='{aws_session_token}' aws_token='{aws_session_token}')
            file_format = ({file_format})
            single=true
            overwrite=true;
        """.format(s3_key=s3_key,
                   select_query=select_query,
                   aws_key_id=aws_key_id,
                   aws_secret_key=aws_secret_key,
                   aws_session_token=aws_session_token,
                   file_format=file_format)
        self.execute(unload_query)

    def load_csv_from_s3(self,
                         table_schema,
                         s3_bucket,
                         s3_key,
                         aws_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
                         aws_secret_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
                         aws_session_token=os.getenv('AWS_SESSION_TOKEN'),
                         file_format=create_file_format(default, compression='NONE')):
        load_query = """
        copy into {database}.{schema}.{tablename}
        from 's3://{s3_bucket}/{s3_key}'
        credentials=(aws_key_id='{aws_key_id}' aws_secret_key='{aws_secret_key}' aws_token='{aws_session_token}')
        file_format=({file_format})
        """.format(database=table_schema['database'],
                   schema=table_schema['schema'],
                   tablename=table_schema['tablename'],
                   s3_key=s3_key,
                   s3_bucket=s3_bucket,
                   aws_key_id=aws_key_id,
                   aws_secret_key=aws_secret_key,
                   aws_session_token=aws_session_token,
                   file_format=file_format
                   )
        self.log.info(load_query)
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

    def output_to_csv(self, sql, output_file, quote_mode="QUOTE_MINIMAL"):
        """output sql query results to csv"""
        m = re.search(r'(.*);$', sql, re.M | re.S)
        if m:
            sql = m.group(1)
        rows = self.ret_query(sql)
        if len(rows) == 0:
            ### touch empty file and return
            os.system("touch " + output_file)
            return
        with open(output_file, "w+") as f:
            ### output header
            header = ""
            for key, value in rows[0].items():
                header = header + "," + key
            f.write(header[1:] + "\n")
            if quote_mode == "QUOTE_ALL":
                quoting = csv.QUOTE_ALL
            elif quote_mode == "QUOTE_MINIMAL":
                quoting = csv.QUOTE_MINIMAL
            elif quote_mode == "QUOTE_NONNUMERIC":
                quoting = csv.QUOTE_NONNUMERIC
            else:
                quoting = csv.QUOTE_NONE
            csvw = csv.writer(f,
                              delimiter=',',
                              lineterminator='\n',
                              quoting=quoting)
            for row in rows:
                new_row = []
                for key, val in row.items():
                    new_row.append(val)
                csvw.writerow(new_row)

    def ret_table_metadata(self, database, schema, table):
        """return metadata about table"""
        sql = "show tables like '%s' in schema %s.%s" % (table, database,
                                                         schema)
        self.log.info(sql)
        rows = self.ret_query(sql)
        if len(rows) > 0:
            sql = "describe table %s.%s.%s" % (database, schema, table)
            # self.log.info(sql)
            rows = self.ret_query(sql)
        return rows

    def create_snowflake_account(self, firstname, lastname, login, role):
        firstname = firstname.upper().strip()
        lastname = lastname.upper().strip()
        #username = f'{firstname}_{lastname}'
        username = '{}_{}'.format(firstname, lastname)
        login = login.upper()
        #displayname = f'{firstname} {lastname}'
        displayname = '{} {}'.format(firstname, lastname)
        success = False
        """
        Check if the username already exists
        """
        query = 'USE ROLE ACCOUNTADMIN'
        self.execute(query)
        #query = f"""SHOW USERS like '{username}'"""
        query = """SHOW USERS like '{}'""".format(username)
        rows = self.ret_query(query)
        if len(rows) > 0:
            self.log.error(
                'Username {} already exists! Skipping account creation!'.format(username)
            )
            #TODO:Also compare sonder-gmail, and if that doesn't exist, then create account with username_{suffix}
        else:
            self.log.info('Creating a new account for {}!'.format(username))
            # query = f'''CREATE USER "{username}" PASSWORD = null LOGIN_NAME = "{login}"
            # DISPLAY_NAME = "{displayname}" FIRST_NAME = "{firstname}" LAST_NAME = "{lastname}"
            # EMAIL = "{login}" DEFAULT_ROLE = "{role}"
            # MUST_CHANGE_PASSWORD = FALSE
            # '''
            query = '''CREATE USER "{}" PASSWORD = null LOGIN_NAME = "{}"
                                        DISPLAY_NAME = "{}" FIRST_NAME = "{}" LAST_NAME = "{}"
                                        EMAIL = "{}" DEFAULT_ROLE = "{}"
                                        MUST_CHANGE_PASSWORD = FALSE
                                        '''.format(username, login, displayname, firstname, lastname, login, role)
            try:
                self.execute(query)
                self.log.info('Created a new account for {}!'.format(username))
            except:
                self.log.error(
                    'Could not create a new account for {}!'.format(username))
                return success
        #query = f'''GRANT ROLE "{role}" TO USER "{username}"'''
        query = '''GRANT ROLE "{}" TO USER "{}"'''.format(role, username)
        try:
            self.execute(query)
            self.log.info('Granted role {} to {}!'.format(role, username))
        except:
            self.log.error('Could not grant role {} to {}!'.format(role, username))
            return success
        success = True
        return success

    def list_tables(self, schema='public'):
        schema_upper = schema.upper()
        query = """
        select table_name
        from information_schema.tables
        where table_schema = '{schema_upper}'
        """.format(schema_upper=schema_upper)
        res = self.execute(query)
        if res:
            tables = [row[0] for row in res]
        else:
            tables = []
        return tables

    def close(self):
        """destructor"""
        self.cs.close()
        self.ctx.close()
