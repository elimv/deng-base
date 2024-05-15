import os
import tempfile
from functools import lru_cache
from importlib import import_module
from jinja2 import Template
from textwrap import dedent
from typing import Dict, Set, Tuple

from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.ingestion.format.snowflake import SnowflakeConfig
from dengbase.ingestion.handler.base_handler import BaseHandler
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util


class SnowflakeEndPoint(EndPoint):

    """
    Implementation of snowflake endpoint. Currently it supports bulk copy
    ( snowflake command: copy into ) of text files into snowflake staging tables. The file format,
    file type configuration is specified in the main config file. Currently
    it only supports external s3 stage, which assumes the files exist in s3 only.
    """

    ENDPOINT_NAME = "snowflake"

    def __init__(
        self,
        pipeline_config: Dict[str, Dict],
        pipeline_attr: PipelineExecutionAttribute,
        endpoint_type: str,
    ):
        # snowflake user name and passwords are passed as map params:
        self.logger = Util.get_logger("SnowflakeEndPoint")
        self.user_name = os.environ["SNOWFLAKE_USER"]
        self.password = os.environ["SNOWFLAKE_PASSWORD"]
        self.role = os.environ.get("SNOWFLAKE_ROLE", "DATA")
        self.warehouse = os.environ.get("SNOWFLAKE_WAREHOUSE", "DATA")
        self.account = os.environ.get("SNOWFLAKE_ACCOUNT", "yq44389.us-east-1")

        self.config = {}

        for key, each_config in pipeline_config["data_items"].items():
            self.config[key] = SnowflakeConfig(key, each_config, endpoint_type)

        self.utc_now = pipeline_attr.utc_now
        self.aws_creds = AwsHook().get_credentials(region_name="us-east-1")
        self.data_item_set: Set[str] = set()
        self.env = pipeline_attr.environment
        self.config_file_base_dir = pipeline_attr.config_file_abs_dir
        self.s3hook = S3Hook()

    @lru_cache()
    def get_snowflake(self):
        return SonderSnowflake(
            user=self.user_name,
            role=self.role,
            warehouse=self.warehouse,
            password=self.password,
            account=self.account,
        )

    @lru_cache()
    def get_aws_creds(self):
        return AwsHook().get_credentials(region_name="us-east-1")

    def set_up(self) -> None:
        self.snowflake = self.get_snowflake()
        self.aws_creds = self.get_aws_creds()

    def dump_data(self, data_item_name: str, data_location_uri: str) -> None:
        """
        Stores data in snowflake
        :param data_item_name:
        :param uri: location of the data file, typiclly an S3 location in the form of bucket/key
        :return:
        """
        self.logger.info(f"data_item_name = {data_item_name}")
        targets = self._get_data_item_def(data_item_name)

        self.logger.info(f"target = {targets}")

        for target_config in targets.get_targets():

            # for these required attributes, we can just use "[]" into the dict
            snowflake_schema = target_config["schema"]
            table_name = target_config["table_name"]
            file_format = target_config["format"]
            format_options = target_config["format_options"]

            # Now get schema
            # schema file is not required, but optional, so use get
            schema_file_path = target_config.get("schema_file")
            if schema_file_path:
                schema_file_path = os.path.join(self.config_file_base_dir, schema_file_path)

            handler_dict = {
                "csv": "dengbase.ingestion.handler.csv_handler.CsvHandler",
                "json": "dengbase.ingestion.handler.json_handler.JsonHandler",
                "excel": "dengbase.ingestion.handler.excel_handler.ExcelHandler",
            }

            if file_format not in handler_dict:
                raise ValueError("Only json, excel or csv data is supported for ingestion")

            handler_class_name = handler_dict[file_format]

            module_import_path, class_import_name = handler_class_name.rsplit(".", maxsplit=1)
            module = import_module(module_import_path)
            handler = getattr(module, class_import_name)(
                self.s3hook, data_item_name, schema_file_path, self.utc_now, target_config
            )

            # create a temporary stage
            stage_name = self._create_temporary_snowflake_stage(
                data_item_name, data_location_uri, handler
            )

            db_name, schema_name = snowflake_schema.split(".")

            db_name, schema_name = self._decorate_db_schema_name(db_name, schema_name)

            handler.infer_schema(data_location_uri)

            table_columns = handler.create_db_columns()
            table_schema = {
                "database": db_name,
                "schema": schema_name,
                "tablename": table_name,
                "columns": table_columns,
            }

            handler.create_table(table_schema, self.snowflake)
            handler.rename_columns(table_schema, self.snowflake)
            handler.match_table_schema_with_data(table_schema, self.snowflake)

            (source_bucket_name, source_prefix) = self.s3hook.parse_s3_url(data_location_uri)
            keys = self.s3hook.list_keys(bucket_name=source_bucket_name, prefix=source_prefix)
            are_keys_valid = True if keys else False
            for key in keys:
                are_keys_valid = False if len(keys) == 1 and key == (source_prefix + "/") else True

            # If the is_truncate_required flag is set to true and if a valid the key is present
            # i.e the keys returned are not as same as the source_prefix
            # in the specific prefix then truncate the data in the table
            # before loading/copying data from the csv file
            if (are_keys_valid) and (target_config.get("is_truncate_required")):
                handler.truncate_table(table_schema, self.snowflake)
            handler.copy_data(
                stage_name, self.snowflake, format_options, f"{db_name}.{schema_name}"
            )

            # If we need to do any clean up, do it here:
            # TODO: refactor this. Remove configuration of arbitrary sql statements. Will need to
            #  test against deloitte's data.
            if target_config.get("db_clean_up_query"):
                query_template = Template(target_config.get("db_clean_up_query"))
                query = query_template.render(
                    fq_table_name=f"{table_schema['database']}."
                    f"{table_schema['schema']}."
                    f"{table_schema['tablename']}"
                )

                self.snowflake.execute(query)

    def _get_temp_storage_file(self, mode="w+t", suffix=None, prefix=None, directory=None):
        fd = tempfile.NamedTemporaryFile(
            mode=mode, suffix=suffix, prefix=prefix, dir=directory, delete=False
        )
        return fd

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:

        """
        Currently only support delimiter as format options.
        """
        for item, config in self.config.items():
            df = self.snowflake.query_to_df(config.query, column_name_tolower=True)

            with self._get_temp_storage_file(suffix=".csv", prefix=item) as file_to_write:
                df.to_csv(
                    file_to_write,
                    quoting=config.quoting_option,
                    sep=config.delimiter,
                    index=config.write_index,
                )

            target.dump_data(item, file_to_write.name)

    def _create_temporary_snowflake_stage(
        self, data_item_name: str, uri: str, handler: BaseHandler
    ) -> str:

        db_and_schema, file_type, format_options = handler.get_data_config_for_snowflake()

        if db_and_schema:
            options_str = [f"""{key} = {val}""" for key, val in format_options.items()]

            db_name, schema_name = db_and_schema.split(".")

            db_name, schema_name = self._decorate_db_schema_name(db_name, schema_name)

            stage_name = f"{db_name}.{schema_name}.{data_item_name}_stage"
            create_stage_sql = dedent(
                f"""
                create or replace temporary stage  {stage_name}
                url = '{uri}'
                credentials=(aws_key_id='{self.aws_creds[0]}' aws_secret_key='{self.aws_creds[1]}',
                aws_token='{self.aws_creds[2]}')
                file_format = ( type = {file_type}, {','.join(options_str)})"""
            )
            self.logger.info(create_stage_sql)
            self.snowflake.execute(create_stage_sql)
            return stage_name
        else:
            raise ValueError("Database and schema name must be specified")

    def _get_data_item_def(self, data_item_name: str):

        if data_item_name in self.config:
            return self.config[data_item_name]

        raise ValueError(f"{data_item_name} does not exist in master config")

    def _decorate_db_schema_name(self, db_name: str, schema_name: str) -> Tuple[str, str]:

        if self.env != "production":
            return f"{db_name}_{self.env}", schema_name

        return db_name, schema_name

    def clean_up(self) -> None:
        pass
