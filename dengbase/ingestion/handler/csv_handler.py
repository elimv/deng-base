import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.handler.base_handler import BaseHandler
from dengbase.ingestion.handler.glue_crawler import GlueCrawler
from dengbase.sonder_snowflake import SonderSnowflake


class CsvHandler(BaseHandler):
    def __init__(
        self,
        s3hook: S3Hook,
        data_item_name: str,
        schema_file_path: Optional[str],
        utc_now: datetime,
        data_item_config: Dict[str, Any],
    ):

        self.sep = data_item_config["format_options"].get("FIELD_DELIMITER", ",")
        super().__init__(s3hook, data_item_name, schema_file_path, utc_now, data_item_config)

    def create_table(self, table_schema: Dict[str, Any], snowflake: SonderSnowflake) -> None:

        self.logger.info(f"Creating table according to schema: {table_schema}")
        snowflake.create_table(table_schema, env="", if_not_exists=True)

    def create_db_columns(self) -> List[List[str]]:

        if not self.schema:
            raise ValueError(f"csv data schema does not exist for data {self.data_item_name}")

        columns = [
            ["ingestion_timestamp", "datetime"],
            ["ingest_date", "date"],
            ["file_name", "string"],
        ]

        data_type_mapping = {"bigint": "INTEGER", "bool": "BOOLEAN"}

        self.table_to_data_col_mapping = {}
        for each_key in self.schema.keys():

            dtype = data_type_mapping.get(
                self.schema[each_key]["type"], self.schema[each_key]["type"]
            )

            snowflake_table_column_name = self.schema[each_key]["column_name"].upper()
            columns.append([snowflake_table_column_name, dtype.upper()])
            self.table_to_data_col_mapping[snowflake_table_column_name] = self.schema[each_key][
                "index"
            ]

        return columns

    def create_sql_select_and_clauses(self) -> Tuple[List[str], List[str]]:

        table_cols, select_cols = [], []

        for each_key, data_key in self.table_to_data_col_mapping.items():
            table_cols.append(each_key)
            select_cols.append(f"${data_key}")

        return table_cols, select_cols

    def truncate_table(self, table_schema: Dict[str, Any], snowflake: SonderSnowflake) -> None:

        self.logger.info(f"Truncating table from schema: {table_schema}")
        snowflake.truncate_table(table_schema)

    def copy_data(
        self,
        stage_name: str,
        snowflake: SonderSnowflake,
        format_options: Dict[str, str],
        db_and_schema: str,
    ) -> None:

        options_str = [f"""{key} = {val}""" for key, val in format_options.items()]

        table_cols, select_cols = self.create_sql_select_and_clauses()

        copy_sql_str_template = f"""Copy into {db_and_schema}.{self.table_name} ( {{}} )
                                    from ( select {{}} from @{stage_name} )
                                    pattern = '.*[.]csv'
                                    file_format = ( type = csv, {','.join(options_str)})
                                        """
        table_cols_str = f"ingestion_timestamp, ingest_date, file_name, {','.join(table_cols)} "
        select_cols_str = (
            f" '{self.utc_now}', split_part(metadata$filename, '/', -3), "
            f" metadata$filename,  {','.join(select_cols)}"
        )

        copy_sql = copy_sql_str_template.format(table_cols_str, select_cols_str)

        self.logger.info(f"Copy data from stage {stage_name} to {self.table_name}: {copy_sql}")
        snowflake.execute(copy_sql)

    def _infer_schema(self, uri: str) -> Dict[str, Any]:

        ret = {}

        crawler_config = self.create_crawler_config(uri)

        glue_crawler = GlueCrawler(crawler_config)
        self.logger.info(
            f"Trying to glue crawl with uri = {uri}, glue_schema_table_name = "
            f"{self.data_item_name}, config = {crawler_config}"
        )

        glue_crawler.start_crawl()
        cols_meta = glue_crawler.get_crawl_results()

        self.logger.info(f"raw column info from crawler = {cols_meta}")

        for index, each_col in enumerate(cols_meta, 1):
            name = each_col["Name"]
            data_type = each_col["Type"]
            snowflake_table_column_name = re.sub(r"\W+", "_", name)
            ret[name] = {
                "column_name": snowflake_table_column_name,
                "type": data_type,
                "index": index,
            }

        self.logger.info(f"CSV schema for {self.data_item_name}= {ret}")

        return ret
