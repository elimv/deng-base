# import os
import os
from typing import Optional

from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake


def getAwsFromFile():
    aws_key = ""
    aws_secret = ""
    aws_session_token = ""

    if os.path.exists(os.path.expanduser("~/.aws/credentials")):
        credential_file = os.path.expanduser("~/.aws/credentials")

        with open(credential_file, "r") as f:
            default_found = False
            for c, line in enumerate(f):
                this_line = line.strip()
                if this_line == "[default]":
                    default_found = True
                elif default_found:
                    array = this_line.split(" = ")
                    if array[0].strip() == "aws_access_key_id":
                        aws_key = array[1].strip()
                    elif array[0].strip() == "aws_secret_access_key":
                        aws_secret = array[1].strip()
                    elif array[0].strip() == "aws_session_token":
                        aws_session_token = array[1].strip()

    return aws_key, aws_secret, aws_session_token


def get_s3():
    return S3Hook()


def get_snowflake(database: Optional[str] = None):
    return SonderSnowflake(
        user=os.environ.get("SNOWFLAKE_USER"),
        password=os.environ.get("SNOWFLAKE_PASSWORD"),
        role=os.environ.get("SNOWFLAKE_ROLE", "DATA"),
        database=os.environ.get("SNOWFLAKE_DATABASE", database),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "DATA"),
        account=os.environ.get("SNOWFLAKE_ACCOUNT", "yq44389.us-east-1"),
    )


def get_spark():
    if os.path.exists("/.dockerenv"):
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()
        ret = spark
    else:
        ret = spark

    return ret
