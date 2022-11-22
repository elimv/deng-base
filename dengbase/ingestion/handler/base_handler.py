import json
import re
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional

from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util


class BaseHandler(ABC):
    def __init__(
        self,
        s3hook: S3Hook,
        data_item_name: str,
        schema_file_path: Optional[str],
        utc_now: datetime,
        data_item_config: Dict[str, Any],
    ):

        self.s3hook = s3hook
        self.schema_file_path = schema_file_path
        self.data_item_name = data_item_name
        self.data_item_config = data_item_config

        self.table_to_data_col_mapping: Dict[str, str] = {}
        self.preconfig_schema: Optional[Dict[str, Any]] = None

        self.table_name = self.data_item_config["table_name"]

        self.schema: Optional[Dict[str, Any]] = None
        self.renamed_column: List[Dict[str, str]] = []
        self.utc_now = utc_now

        self.logger = Util.get_logger(self.__class__.__name__)

        # read schema
        if self.schema_file_path:
            try:
                with open(self.schema_file_path, "r") as f:
                    self.preconfig_schema = json.load(f)
            except Exception as e:
                self.logger.error(f"schema file does not exist: {self.schema_file_path}")
                raise e

    @abstractmethod
    def _infer_schema(self, uri: str) -> Dict[str, Any]:
        pass

    def get_data_config_for_snowflake(self):
        return (
            self.data_item_config["schema"],
            self.data_item_config["format"],
            self.data_item_config["format_options"],
        )

    def infer_schema(self, uri: str) -> None:

        if self.preconfig_schema is None:
            try:
                self.logger.info("No custom schema specified, start inferring schema")
                self.schema = self._infer_schema(uri)
            except Exception as e:
                self.logger.info(f"Unable to infer schema from data: {e}")
                raise e
        else:
            self.schema = self.preconfig_schema["mapping"]
            # setting any column rename and addition to make create_table eaiser to read,
            # with minimum performance impact
            if "col_renamed" in self.preconfig_schema:
                self.renamed_column = self.preconfig_schema["col_renamed"]

    def rename_columns(self, table_schema: Dict[str, Any], snowflake: SonderSnowflake):

        existing_colset = self.get_existing_table_columns(table_schema, snowflake)

        alter_table_common = (
            f"alter table "
            f"{table_schema['database']}.{table_schema['schema']}."
            f"{table_schema['tablename']} "
        )

        # if any column needs to be renamed:
        for col_spec in self.renamed_column:
            self.logger.info(
                f"Looking for renamed column {col_spec['new_col'].upper()} in existing table"
            )
            if col_spec["new_col"].upper() not in existing_colset:

                if col_spec["old_col"].upper() not in existing_colset:
                    raise ValueError(
                        f"Unable to rename column from "
                        f"{col_spec['old_col'].upper()} => {col_spec['new_col'].upper()}, "
                        f"since {col_spec['old_col'].upper()} doesn't exist in current "
                        f"table columns"
                    )

                rename_col_sql = (
                    f"{alter_table_common} rename column"
                    f" {col_spec['old_col'].upper()} to {col_spec['new_col'].upper()}"
                )
                self.logger.info(
                    f"Rename column based on config file: {col_spec['old_col'].upper()} => "
                    f"{col_spec['new_col'].upper()}, {rename_col_sql}"
                )
                snowflake.execute(rename_col_sql)
            else:
                self.logger.info(f"New column {col_spec['new_col']} already exists in table")

    def get_existing_table_columns(self, table_schema: Dict[str, Any], snowflake: SonderSnowflake):

        database_name = table_schema["database"]
        schema = table_schema["schema"]
        table_name = table_schema["tablename"]

        sql = (
            f"select column_name from {database_name}.information_schema.columns "
            f"where table_name = '{table_name.upper()}' and table_schema = '{schema.upper()}'"
        )

        df = snowflake.query_to_df(sql)

        existing_colset = set()
        for index, row in df.iterrows():
            existing_colset.add(row["COLUMN_NAME"])

        return existing_colset

    def match_table_schema_with_data(
        self, table_schema: Dict[str, Any], snowflake: SonderSnowflake
    ) -> None:

        self.logger.info(f"Matching table columns in {table_schema['tablename']} with data")
        self.logger.info("Get existing column names from table")
        existing_colset = self.get_existing_table_columns(table_schema, snowflake)

        if not existing_colset:
            return

        new_colset = set()
        # in case new columns should be added to existing table,
        # create a name to type mapping for easy look up
        new_col_name_type = {}

        for each_column in table_schema["columns"]:
            col_name = each_column[0].upper()
            new_colset.add(col_name)
            new_col_name_type[col_name] = each_column[1]

        self.logger.info(f"Existing columns = {existing_colset}")
        self.logger.info(f"new column set = {new_colset}")

        new_columns_to_be_added = new_colset - existing_colset
        if len(new_columns_to_be_added) > 0:
            self.logger.info(
                f"These columns are in data file and will be inserted but not in table: "
                f"{new_columns_to_be_added}"
            )
            alter_table_common = (
                f"alter table {table_schema['database']}."
                f"{table_schema['schema']}.{table_schema['tablename']} "
            )
            for newcol in new_columns_to_be_added:
                add_col_sql = (
                    f"{alter_table_common} add column {str(newcol).upper()} "
                    f"{new_col_name_type[str(newcol)]}"
                )
                self.logger.info(
                    f"New column {str(newcol)} detected in data file or specified in "
                    f"configuration. Adding new col: {add_col_sql}"
                )
                snowflake.execute(add_col_sql)
        else:
            self.logger.info(
                "Existing table column set matches data schema or preconfigured schema"
            )

    def create_crawler_config(self, uri: str) -> Dict[str, Any]:

        if not uri.startswith("s3"):
            raise ValueError("Currently only S3 target is supported for Glue crawler")

        crawler_name = re.sub(r"s3://", "", uri)

        crawler_config: Dict[str, Any] = {}
        crawler_config["name"] = f"DIF_{crawler_name}"
        crawler_config["role"] = "AWSGlueServiceRole-asana"
        crawler_config["description"] = f"Data Ingestion Framework infer schema of files at {uri}"
        crawler_config["database"] = "dwh"
        crawler_config["schema_change_policy"] = {
            "UpdateBehavior": "UPDATE_IN_DATABASE",
            "DeleteBehavior": "DEPRECATE_IN_DATABASE",
        }
        crawler_config["configuration"] = (
            '{"Version": 1.0, "CrawlerOutput": {'
            '"Partitions": { "AddOrUpdateBehavior": "InheritFromTable" }}, '
            '"Grouping": {"TableGroupingPolicy": "CombineCompatibleSchemas"}}'
        )
        crawler_config["targets"] = {"S3Targets": []}
        crawler_config["targets"]["S3Targets"].append({"Path": uri})
        crawler_config["tableprefix"] = "dif_"

        return crawler_config

    def truncate_table(self, table_schema: Dict[str, Any], snowflake: SonderSnowflake) -> None:
        backup_table_name = table_schema["tablename"] + "_bkp"
        clone_table_sql = f"""
            CREATE OR REPLACE TABLE
            {table_schema['database']}.{table_schema['schema']}.{backup_table_name}
            CLONE {table_schema['database']}.{table_schema['schema']}.{table_schema['tablename']}
            """
        self.logger.info(f"Creating a backup table: {clone_table_sql} ")
        snowflake.execute(clone_table_sql)
        self.logger.info(f"Truncating table from schema: {table_schema}")
        snowflake.truncate_table(table_schema)
