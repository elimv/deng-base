from base import Base
import snowflake.connector
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from aws.secrets_manager import SecretsManager


class SonderSnowflake:
    """Base class for interfacing with Snowflake"""

    def __init__(self, user=None, account=None, priv_key_info=None,
                 warehouse=None, database=None, schema=None, password=None):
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
        if self.password is None:
            # use key pair for connecting

            # get passphrase from Secrets manager
            sm = SecretsManager(aws_access_key_id=pk_info['aws_access_key_id'], aws_secret_access_key=pk_info['aws_secret_access_key'], aws_default_region=pk_info['aws_default_region'])
            secret = eval(sm.get_secret(pk_info['priv_key_aws_secret_name']))
            passphrase = next(iter(secret.values()))

            # set connection via key pair
            with open(pk_info['priv_key_path'], "rb") as key:
                p_key = serialization.load_pem_private_key(
                    key.read(),
                    password=passphrase.encode(),
                    backend=default_backend()
                )

                pkb = p_key.private_bytes(
                    encoding=serialization.Encoding.DER,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption())

                self.ctx = snowflake.connector.connect(
                    user=self.user,
                    account=self.account,
                    private_key=pkb,
                    warehouse=self.warehouse,
                    database=self.database,
                    schema=self.schema
                )
        else:
            # use password for connecting
            self.ctx = snowflake.connector.connect(
                user=self.user,
                password=self.password,
                account=self.account,
                warehouse=self.warehouse,
                database=self.database,
                schema=self.schema
            )

    def __del__(self):
        """destructor"""
        self.ctx.close()




