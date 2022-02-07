import os
import pandas as pd
import tempfile
import uuid
from datetime import datetime
from openpyxl import load_workbook
from typing import Any, Dict, List
from urllib.parse import urlparse

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.handler.csv_handler import CsvHandler


class ExcelHandler(CsvHandler):
    def __init__(
        self,
        s3hook: S3Hook,
        data_item_name: str,
        schema_file_path: str,
        utc_now: datetime,
        data_item_config: Dict[str, Any],
        data_location_uri: str,
    ):

        self.has_header = data_item_config["has_header"]
        self.starting_column = data_item_config["starting_column"]
        self.starting_row = data_item_config["starting_row"]
        self.sheet_name = data_item_config["sheet_name"]
        self.process_all_excel_files(data_location_uri)

        super().__init__(
            s3hook, data_item_name, schema_file_path, utc_now, data_item_config, data_location_uri
        )

    def process_all_excel_files(self, data_location_uri: str):

        parsed_uri = urlparse(data_location_uri)

        # s3 function doesn't like key to start with '/' but urlparse keep the leading '/'
        # in the path
        if parsed_uri.path[0] == "/":
            source_key = parsed_uri.path[1:]
        else:
            source_key = parsed_uri.path

        bucket = parsed_uri.netloc

        keys = self.s3hook.list_keys(bucket, source_key)

        with tempfile.TemporaryDirectory() as tmpdir:
            # download the data and transform it
            for key in keys:
                if not key.endswith(".xlsx"):
                    continue

                _, base_file_name = key.rsplit("/", maxsplit=1)
                file_name = os.path.join(tmpdir, base_file_name)
                self.s3hook.download_file(bucket, key, file_name)
                self.logger.info(f"Downloading file at {key} in {bucket} to {file_name}")

                output_file_name = self.read_and_convert_excel(file_name, tmpdir)
                output_key = key.replace(".xlsx", f"_{str(uuid.uuid4())[-12:]}.csv")
                self.s3hook.load_file(output_file_name, output_key, bucket)

    def read_and_convert_excel(self, file_name: str, tmp_dirname: str, chunk_size=1000):

        self.logger.info(f"Reading excel file at location {file_name}")

        workbook = load_workbook(file_name)
        worksheet = workbook[self.sheet_name]
        starting_row = self.starting_row
        header = []

        if self.has_header:
            header_row = worksheet[self.starting_row]
            include_header_col = False
            for header_col in header_row:
                if header_col.column_letter == self.starting_column or include_header_col:
                    include_header_col = True
                    header.append(header_col.value)

            starting_row = self.starting_row + 1

        with tempfile.NamedTemporaryFile(
            mode="w", suffix="csv", dir=tmp_dirname, delete=False
        ) as fd:
            list_of_rows: List[List[Any]] = []
            dataframe = pd.DataFrame(columns=header)
            dataframe.to_csv(fd, header=True, mode="a", index=False)

            for each_row in worksheet.iter_rows(min_row=starting_row):
                row_values = []
                include_col = False
                for one_cell in each_row:
                    if one_cell.column_letter == self.starting_column or include_col:
                        row_values.append(one_cell.value)
                        include_col = True

                if len(list_of_rows) < chunk_size:
                    list_of_rows.append(row_values)
                else:
                    dataframe = pd.DataFrame(list_of_rows, columns=header)
                    dataframe.to_csv(fd, header=False, index=False, mode="a")
                    list_of_rows = []

            if list_of_rows:
                dataframe = pd.DataFrame(list_of_rows, columns=header)
                dataframe.to_csv(fd, header=False, index=False, mode="a")

        return fd.name

    def get_data_config_for_snowflake(self):
        return (
            self.data_item_config["schema"],
            "csv",
            {"EMPTY_FIELD_AS_NULL": True, "SKIP_HEADER": 1, "FIELD_OPTIONALLY_ENCLOSED_BY": '"'},
        )


# from datetime import datetime
# s3 = S3Hook()
# with open('../../../tests/unit/ingestion/config/s3_to_snowflake_excel.yaml') as f:
#     c = yaml.safe_load(f)
#
# e = ExcelHandler(s3, "project_list", None, datetime.utcnow(),
#                  c['data_items']['project_list']['target'], 'costar/working/forecast')
#
# e.process_all_excel_files('s3://sonder-datalake-staging/costar/working/forecast')
