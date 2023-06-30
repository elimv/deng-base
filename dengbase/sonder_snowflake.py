import csv
import os
import pandas as pd
import snowflake.connector
import sqlalchemy
from datetime import datetime
from jinja2 import Template
from snowflake.connector.connection import DEFAULT_AUTHENTICATOR
from snowflake.sqlalchemy import URL
from textwrap import dedent
from typing import Any, Dict, List, Optional, Tuple, Union

from dengbase.base import BaseHook

DEFAULT_FILE_FORMAT = """
            TYPE = CSV
            ESCAPE_UNENCLOSED_FIELD = NONE
            ESCAPE = NONE
            FIELD_DELIMITER = ','
            ENCODING = 'UTF-8'
            """

DEFAULT_ADDITIONAL_FILE_FORMAT = """
            SKIP_HEADER=1
            TRIM_SPACE=TRUE
            FIELD_OPTIONALLY_ENCLOSED_BY='\\042'
            """


class SonderSnowflake(BaseHook):

    """Base class for interfacing with Snowflake"""

    def __init__(
        self,
        user=None,
        account=None,
        role=None,
        warehouse=None,
        database=None,
        schema=None,
        password=None,
        context=None,
        authenticator=DEFAULT_AUTHENTICATOR,
        query_tag=None,
    ):
        super().__init__(context=context)

        self.user = user
        self.account = account
        self.role = role
        self.warehouse = warehouse
        self.database = database
        self.schema = schema
        self.password = password
        self.authenticator = authenticator
        if query_tag is not None:
            self.query_tag = query_tag
        else:
            self.query_tag = os.environ.get("DENGBASE__SNOWFLAKE_QUERY_TAG", None)

        self._ctx = None
        self._cs = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    @property
    def cs(self):
        if self._cs is None:
            cs = self.ctx.cursor()
            self._cs = cs
        elif self._cs.is_closed():
            cs = self.ctx.cursor()
            self._cs = cs
        else:
            cs = self._cs
        return cs

    def _get_new_connection(self):
        additional_kwargs = {}

        if self.query_tag is not None:
            additional_kwargs["session_parameters"] = {"QUERY_TAG": self.query_tag}

        return snowflake.connector.connect(
            user=self.user,
            password=self.password,
            account=self.account,
            role=self.role,
            warehouse=self.warehouse,
            database=self.database,
            schema=self.schema,
            authenticator=self.authenticator,
            autocommit=True,
            **additional_kwargs,
        )

    @property
    def ctx(self):
        if self._ctx is None:
            ctx = self._get_new_connection()
            self._ctx = ctx
        elif self._ctx.is_closed():
            ctx = self._get_new_connection()
            self._ctx = ctx
        else:
            ctx = self._ctx
        return ctx

    def execute(self, sql, sql_params=None):
        if sql_params is None:
            sql_params = {}
        try:
            return self.cs.execute(sql, sql_params)
        except Exception as e:
            self.log.error(e)
            raise e

    def create_table(self, table_schema, env, if_not_exists=True):
        sql = Template(
            """
        create table {% if if_not_exists %}if not exists{% endif %}
        {{ database }}{{env}}.{{ schema }}.{{ tablename }} ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %}, {% endif %}{% endfor %}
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
        self.log.info(sql)
        self.execute(sql)

    def truncate_table(self, table_schema):
        sql = """
        truncate table
            {database}.{schema}.{tablename}
        """.format(
            database=table_schema["database"],
            schema=table_schema["schema"],
            tablename=table_schema["tablename"],
        )
        self.execute(sql)

    def insert_from_df(
        self,
        df: pd.DataFrame,
        schema: Dict[str, str],
        if_exists: Optional[str] = None,
        method: Optional[str] = None,
        override_database: bool = False,
    ):
        """
        df.to_sql only works with sqlalchemy and since we use
        snowflake.connector, had to create a connection using
        sqlalchemy just for this function.
        Didn't update SonderSnowflake to sqlalchemy instead of
        snowflake.connector because sqlalchemy doesn't have a cursor
        and some downstream jobs leverage cursor from SonderSnowflake
        """
        database = self.database
        if override_database:
            database = schema["database"]

        engine = sqlalchemy.create_engine(
            URL(
                account=self.account,
                user=self.user,
                password=self.password,
                database=database,
                warehouse=self.warehouse,
                role=self.role,
                cache_column_metadata=True,
            )
        )
        try:
            df.to_sql(
                schema["tablename"],
                con=engine,
                index=False,
                schema=schema["schema"],
                if_exists=if_exists,
                method=method,
            )
            self.log.info(
                "Inserted df to %s.%s.%s",
                database,
                schema["schema"],
                schema["tablename"],
            )
        finally:
            engine.dispose()

    def insert(self, table_schema, insert_sql):
        sql = """
        insert into {database}.{schema}.{tablename} (
        {insert_sql}
        )
        """.format(
            insert_sql=insert_sql,
            database=table_schema["database"],
            schema=table_schema["schema"],
            tablename=table_schema["tablename"],
        )
        self.execute(sql)

    def query_to_df(self, query, column_name_tolower=False, **kwargs):
        df = pd.read_sql_query(query, self.ctx, **kwargs)

        if column_name_tolower:
            columns_lower = {c: c.lower() for c in df.columns}
            df.rename(columns=columns_lower, inplace=True)

        return df

    def query_to_csv(
        self,
        table_schema,
        s3_location="data_staging/query_to_csv",
        aws_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        aws_session_token=os.getenv("AWS_SESSION_TOKEN"),
        file_format=DEFAULT_FILE_FORMAT,
        compression="COMPRESSION = 'GZIP'",
    ):
        execution_ts = str(datetime.now().timestamp())
        execution_date = datetime.now().strftime("%Y-%m-%d")
        s3_key = "{}/{}/{}_{}.gz".format(
            s3_location, execution_date, table_schema["tablename"], execution_ts
        )
        select_query = Template(
            """
        select ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %}, {% endif %}{% endfor %}
        )
        from {{ database }}.{{ schema }}.{{ tablename }}
        """
        ).render(
            database=table_schema["database"],
            schema=table_schema["schema"],
            tablename=table_schema["tablename"],
            columns=table_schema["columns"],
        )
        unload_query = """
            copy into {s3_key}
            from (
                {select_query}
            )
            credentials=(
                aws_key_id={aws_key_id}
                aws_secret_key={aws_secret_key}
                aws_token='{aws_session_token}'
            )
            file_format = ({file_format}
                           {compression})
            single=true
            overwrite=true;
        """.format(
            s3_key=s3_key,
            select_query=select_query,
            aws_key_id=aws_key_id,
            aws_secret_key=aws_secret_key,
            aws_session_token=aws_session_token,
            file_format=file_format,
            compression=compression,
        )
        self.execute(unload_query)

    def load_csv_from_s3(
        self,
        table_schema,
        s3_bucket,
        s3_key,
        date_format="AUTO",
        time_format="AUTO",
        compression="NONE",
        aws_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        aws_session_token=os.getenv("AWS_SESSION_TOKEN"),
        file_format=DEFAULT_FILE_FORMAT,
        addl_file_format=DEFAULT_ADDITIONAL_FILE_FORMAT,
        storage_integration_name: Optional[str] = None,
    ):

        if aws_key_id is not None or aws_secret_key is not None or aws_session_token is not None:
            aws_credentials = dedent(
                """
                credentials=(
                    aws_key_id=%(aws_key_id)s
                    aws_secret_key=%(aws_secret_key)s
                    aws_token=%(aws_session_token)s
                )
                 """
            )

        elif storage_integration_name is not None:
            # NOTE: IDENTIFIER({storage_integration_name}) doesn't work and must remain unquoted
            aws_credentials = f"STORAGE_INTEGRATION = {storage_integration_name}"
        else:
            raise ValueError("Either AWS keys or a storage integration needs to be specified")

        database = table_schema["database"]
        schema = table_schema["schema"]
        tablename = table_schema["tablename"]

        database_schema_path = f"{database}.{schema}.{tablename}"
        s3_path = f"s3://{s3_bucket}/{s3_key}"

        load_query = f"""
        copy into identifier(%(database_schema_path)s)
        from %(s3_path)s
        {aws_credentials}
        file_format=(   {file_format}
                        COMPRESSION=%(compression)s
                        DATE_FORMAT=%(date_format)s
                        TIME_FORMAT=%(time_format)s
                        {addl_file_format}
                    )
        """

        query_params = {
            "database_schema_path": database_schema_path,
            "s3_path": s3_path,
            "aws_key_id": aws_key_id,
            "aws_secret_key": aws_secret_key,
            "aws_session_token": aws_session_token,
            "storage_integration_name": storage_integration_name,
            "compression": compression,
            "date_format": date_format,
            "time_format": time_format,
        }

        self.execute(load_query, query_params)

    def ret_query(
        self,
        sql: str,
        params: Optional[Union[List, Tuple]] = None,
        column_name_tolower: bool = False,
    ) -> List[Dict[str, Any]]:
        """Execute a query and return all rows as list of dictionaries

        :param sql: The SQL command to execute
        :param params: Any additional query parameters to bind to `sql`,
            the SQL command being executed
        :param column_name_tolower: If True, convert all column names to lower case, if not
            leave the column names as they are returned by Snowflake.

        :return: A list of dictionaries, one for each row in the result set. They keys of
            the dictionaries are the names of the columns and the values are the values
            in the database.
        """
        cur = self.ctx.cursor(snowflake.connector.DictCursor)
        try:
            cur.execute(sql, params=params)
            rows = []
            for rec in cur:
                if column_name_tolower:
                    rec = {key.lower(): value for key, value in rec.items()}
                rows.append(rec)
        finally:
            cur.close()
        return rows

    def output_to_csv(self, sql: str, output_file: str, quote_mode="QUOTE_MINIMAL") -> None:
        """output sql query results to csv"""
        df = self.query_to_df(sql)
        quoting = getattr(csv, quote_mode, csv.QUOTE_NONE)
        df.to_csv(output_file, quoting=quoting)

    def ret_table_metadata(self, database, schema, table):
        """return metadata about table"""
        sql = "show tables like '%s' in schema %s.%s" % (table, database, schema)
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
        # username = f'{firstname}_{lastname}'
        username = "{}_{}".format(firstname, lastname)
        login = login.upper()
        # displayname = f'{firstname} {lastname}'
        displayname = "{} {}".format(firstname, lastname)
        success = False
        """
        Check if the username already exists
        """
        query = "USE ROLE ACCOUNTADMIN"
        self.execute(query)
        # query = f"""SHOW USERS like '{username}'"""
        query = """SHOW USERS like '{}'""".format(username)
        rows = self.ret_query(query)
        if len(rows) > 0:
            self.log.error(
                "Username {} already exists! Skipping account creation!".format(username)
            )
            # TODO: Also compare sonder-gmail, and if that doesn't exist,
            #       then create account with username_{suffix}
        else:
            self.log.info("Creating a new account for {}!".format(username))
            # query = f'''CREATE USER "{username}" PASSWORD = null LOGIN_NAME = "{login}"
            # DISPLAY_NAME = "{displayname}" FIRST_NAME = "{firstname}" LAST_NAME = "{lastname}"
            # EMAIL = "{login}" DEFAULT_ROLE = "{role}"
            # MUST_CHANGE_PASSWORD = FALSE
            # '''
            query = """CREATE USER "{}" PASSWORD = null LOGIN_NAME = "{}"
                                        DISPLAY_NAME = "{}" FIRST_NAME = "{}" LAST_NAME = "{}"
                                        EMAIL = "{}" DEFAULT_ROLE = "{}"
                                        MUST_CHANGE_PASSWORD = FALSE
                                        """.format(
                username, login, displayname, firstname, lastname, login, role
            )
            try:
                self.execute(query)
                self.log.info("Created a new account for {}!".format(username))
            except Exception as exc:
                self.log.error(
                    f"Could not create a new account for {username}! Exception: {str(exc)}"
                )
                return success
        # query = f'''GRANT ROLE "{role}" TO USER "{username}"'''
        try:
            self.grant_snowflake_privileges(login, role)
        except Exception as exc:
            self.log.error(f"Could not grant role {role} to {login}! Exception: {str(exc)}")
            return success
        success = True
        return success

    def grant_snowflake_privileges(
        self, login: str, role: str, set_default_role_flag: bool = False
    ) -> None:
        query = '''GRANT ROLE "{}"  TO USER "{}"'''.format(role, login.upper())
        self.log.info(query)
        self.execute(query)

        # Set default role only if flag is set True
        if set_default_role_flag:
            query_default = '''ALTER USER "{}"  set default_role = "{}"'''.format(
                login.upper(), role
            )
            self.log.info(query_default)
            self.execute(query_default)

    def list_tables(self, schema="public", database=None):
        schema_upper = schema.upper()
        query = """
        select table_name
        from {database}.information_schema.tables
        where table_schema = '{schema_upper}'
        """.format(
            database=database or self.database, schema_upper=schema_upper
        )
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
