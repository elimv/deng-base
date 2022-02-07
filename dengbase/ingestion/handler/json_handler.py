import copy
import json
from datetime import datetime
from typing import Any, Dict, List, Tuple

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.handler.base_handler import BaseHandler
from dengbase.ingestion.handler.glue_crawler import GlueCrawler
from dengbase.sonder_snowflake import SonderSnowflake


class JsonHandler(BaseHandler):
    def __init__(
        self,
        s3hook: S3Hook,
        data_item_name: str,
        schema_file_path: str,
        utc_now: datetime,
        data_item_config: Dict[str, Any],
        data_location_uri: str,
    ):

        self.raw_table_name = f"raw_{data_item_config['table_name']}"
        self.raw_schema_suffix = "_staging"
        super().__init__(
            s3hook,
            data_item_name,
            schema_file_path,
            utc_now,
            data_item_config,
            self.__class__.__name__,
            data_location_uri,
        )

    def create_table(self, table_schema: Dict[str, Any], snowflake: SonderSnowflake) -> None:

        raw_table_schema = copy.deepcopy(table_schema)

        raw_table_schema.update(
            {
                "columns": [["src", "variant"], ["file_name", "string"]],
            }
        )

        schema = raw_table_schema["schema"]
        table_name = raw_table_schema["tablename"]
        raw_table_schema.update({"schema": f"{schema}{self.raw_schema_suffix}"})
        raw_table_schema.update({"tablename": f"raw_{table_name}"})

        # we don't need any suffix for db, but env is a required param
        db_name_suffix = ""
        snowflake.create_table(raw_table_schema, env=db_name_suffix, if_not_exists=True)
        self.logger.info(f"truncate table {raw_table_schema}")
        snowflake.truncate_table(raw_table_schema)

        self.logger.info(f"table_schema = {table_schema}")
        snowflake.create_table(table_schema, env=db_name_suffix, if_not_exists=True)

    def copy_data(
        self,
        stage_name: str,
        snowflake: SonderSnowflake,
        format_options: Dict[str, str],
        db_and_schema: str,
    ) -> None:

        copy_sql_into_raw_table = f"""copy into
            {db_and_schema}{self.raw_schema_suffix}.{self.raw_table_name} (src, file_name)
                                     from (
                                     select  $1, metadata$filename
                                     from @{stage_name} )
                                    """

        self.logger.info(
            f"Copy {self.data_item_name} into {self.raw_table_name}: {copy_sql_into_raw_table}"
        )
        snowflake.execute(copy_sql_into_raw_table)

        table_cols, select_cols, lateral_clauses = self.create_sql_select_and_clauses()

        copy_sql_str_template = f"""insert into {db_and_schema}.{self.table_name} ( {{}} )
            select {{}} from {db_and_schema}{self.raw_schema_suffix}.{self.raw_table_name}  {{}}
                                      """
        table_cols_str = f"ingestion_timestamp, ingest_date, file_name, {','.join(table_cols)}"
        select_cols_str = (
            f" '{self.utc_now}',  split_part(file_name, '/', -3), "
            f" file_name, {','.join(select_cols)}"
        )

        copy_sql = copy_sql_str_template.format(table_cols_str, select_cols_str, lateral_clauses)

        self.logger.info(f"Copy data from {self.raw_table_name} to {self.table_name}: {copy_sql}")
        snowflake.execute(copy_sql)

    def create_db_columns(self) -> List[List[str]]:

        if not self.schema:
            raise ValueError(f"Json data schema does not exist for data {self.data_item_name}")

        columns = [
            ["ingestion_timestamp", "datetime"],
            ["ingest_date", "date"],
            ["file_name", "string"],
        ]

        for each_key in sorted(self.schema.keys()):
            snowflake_table_column_name = self.schema[each_key]["column_name"].upper()
            data_type = self.schema[each_key]["type"]
            columns.append([snowflake_table_column_name, data_type.upper()])
            self.table_to_data_col_mapping[snowflake_table_column_name] = each_key

        return columns

    def create_sql_select_and_clauses(self) -> Tuple[List[str], List[str], str]:

        """
        This method creates the columns in which data is inserted, from which data is selected
        from the raw table, and any lateral statements, if necessary. If the json structure
        contains arrays, then the snowflake sql string that flattens it will have to include
        the "lateral flatten" clause.

        For the above reason, the function examines all the columns to be populated and picks
        out those columns where an array exists. For those columns that contain an array, the
        lateral clause picks the data field in the array and creates an alias for that array
        element to be used.

        :return: A Tuple of table column identifies, select column names and lateral clauses.
        """

        latteral_flatten_set = []
        alias_mapping = {}

        if not self.schema:
            raise ValueError(
                "Serious error: JsonHandler doesn't have information of the data schema. "
            )

        for key in self.schema.keys():
            index = key.rfind("->")
            if index != -1:
                # get the string up to the last '->'
                path_str = key[:index]
                alias_mapping[key] = path_str
                if path_str not in latteral_flatten_set:
                    latteral_flatten_set.append(path_str)

        # Need to figure out the flatten clause
        lateral_clauses = ""
        for alias in latteral_flatten_set:

            index = alias.rfind("->")
            if index == -1:
                lateral_clauses = (
                    f"{lateral_clauses}, lateral flatten (input=>src:{alias}, OUTER=>TRUE) "
                    f'"{alias}" '
                )
            else:
                lateral_clauses = (
                    f"{lateral_clauses}, "
                    f"lateral flatten "
                    f'(input=>"{alias[:index]}".value:{alias[index + 2:]}, OUTER=>TRUE) "{alias}" '
                )

        table_cols, select_cols = [], []

        for cleaned_key, data_key in self.table_to_data_col_mapping.items():
            table_cols.append(cleaned_key)
            if data_key not in alias_mapping:
                # We need to add double quotes to each word delimited by : , otherwise Snowflake
                # won't recognize it.
                data_key_array = [f'"{item}"' for item in data_key.split(":")]
                modified_data_key = ":".join(data_key_array)
                select_cols.append(f"src:{modified_data_key}")
            else:
                index = data_key.rfind("->")

                if data_key[index + 2 :]:
                    select_cols.append(f'"{alias_mapping[data_key]}".value:{data_key[index + 2:]}')
                else:
                    select_cols.append(f'"{alias_mapping[data_key]}".value')

        return table_cols, select_cols, lateral_clauses

    def _infer_schema(self, uri: str) -> Dict[str, Dict[str, str]]:

        ret: Dict[str, Dict[str, str]] = {}

        crawler_config = self.create_crawler_config(uri)

        glue_crawler = GlueCrawler(self.data_item_name, crawler_config)
        self.logger.info(
            f"Trying to glue crawl with uri = {uri}, "
            f"glue_schema_table_name = {self.data_item_name}, config = {crawler_config}"
        )

        glue_crawler.start_crawl()
        cols_meta = glue_crawler.get_crawl_results()

        self.logger.info(f"raw column info from crawler = {cols_meta}")

        for each_col in cols_meta:
            name = each_col["Name"]
            type = each_col["Type"]

            # This looks weird, but this is due to default json classifier
            # in AWS Glue that doesn't strip the outer array.
            if name == "array":
                name = ""

            glue_crawler.parse_json_schema(name, type, ret)

        self.logger.info(f"json schema for {self.data_item_name } = {json.dumps(ret, indent=2)}")

        return ret
