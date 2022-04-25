import os
import pandas as pd
import tempfile
import uuid
from datetime import datetime
from openpyxl import load_workbook
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from dengbase.aws.s3_hook import S3Hook
from dengbase.ingestion.handler.csv_handler import CsvHandler


class ExcelHandler(CsvHandler):
    """
    Implementation of logic to read and convert excel to csv file for ingestion
    """

    def __init__(
        self,
        s3hook: S3Hook,
        data_item_name: str,
        schema_file_path: Optional[str],
        utc_now: datetime,
        data_item_config: Dict[str, Any],
    ):
        """

        @param s3hook: a reference to S3Hook
        @type s3hook: S3Hook
        @param data_item_name: name of the data item as defined in the config file
        @type data_item_name: str
        @param schema_file_path: path of the schema file
        @type schema_file_path: str
        @param utc_now: datetime now in utc
        @type utc_now: datetime
        @param data_item_config: configuration as a Dict for target object item
        @type data_item_config: Dict
        """

        self.starting_column = data_item_config["starting_column"]
        # Specifying ending_column is optional. If not specified, then the last column with
        # data is assumed to be the ending column.
        self.ending_column = data_item_config.get("ending_column", None)

        # row number is 1-based
        self.starting_row = data_item_config["starting_row"]

        # Specifying ending_row is optional. It not specified, the last row read is assumed to
        # be the last row of data
        self.ending_row = data_item_config.get("ending_row", None)

        self.sheet_name = data_item_config["sheet_name"]

        super().__init__(s3hook, data_item_name, schema_file_path, utc_now, data_item_config)

    def _infer_schema(self, data_location_uri: str) -> Dict[str, Any]:

        """
        Private method that's called by the infer_schema public method in the base class. In
        excel handler, we attempt to parse the excel file and convert it to csv.
        @param uri: the uri of the original data file, normally an s3 prefix
        @type uri: str
        @return: schema as a Dict
        @rtype:  Dict
        """

        transformed_data_location_uir = self._process_all_excel_files(data_location_uri)
        return super()._infer_schema(transformed_data_location_uir)

    def _process_all_excel_files(self, data_location_uri):

        """
        This function enumerates all the keys located at data_location_uri, and convert each
        excel file (has to end in .xlsx) and place them under a temp prefix
        @param data_location_uri: the uri of the original data file, normally an s3 prefix
        @type data_location_uri: str
        @return: the s3 prefix for the converted excel files
        @rtype: str
        """

        parsed_uri = urlparse(data_location_uri)

        # s3 function doesn't like key to start with '/' but urlparse keep the leading '/'
        # in the path
        if parsed_uri.path[0] == "/":
            source_prefix = parsed_uri.path[1:]
        else:
            source_prefix = parsed_uri.path

        bucket = parsed_uri.netloc

        source_prefix_parts = source_prefix.split("/")
        base_part = source_prefix_parts[-1] if source_prefix_parts[-1] else source_prefix_parts[-2]
        uri_for_tranformed_data = self._update_uri_for_transformed_data(
            source_prefix, source_prefix, base_part
        )

        keys = self.s3hook.list_keys(bucket_name=bucket, prefix=source_prefix)

        with tempfile.TemporaryDirectory() as tmpdir:

            self.logger.info(f"tempdir = {tmpdir}")
            # download the data and convert excel to csv and send back to s3
            for key in keys:
                if not key.endswith(".xlsx"):
                    continue

                # Since we are enumerating the keys in the source prefix, we are guaranteed to have
                # a base file name
                _, base_file_name = key.rsplit("/", maxsplit=1)
                file_name = os.path.join(tmpdir, base_file_name)
                self.s3hook.download_file(bucket, key, file_name)
                self.logger.info(f"Downloading file at {key} in {bucket} to {file_name}")

                output_file_name = self._read_and_convert_excel_to_csv(file_name, tmpdir)
                output_file_name_on_s3 = key.replace(".xlsx", f"_{str(uuid.uuid4())[-12:]}.csv")
                output_file_name_on_s3 = self._update_uri_for_transformed_data(
                    output_file_name_on_s3, source_prefix, base_part
                )
                self.s3hook.load_file(output_file_name, output_file_name_on_s3, bucket)

        return f"s3://{bucket}/{uri_for_tranformed_data}"

    def _update_uri_for_transformed_data(self, uri: str, source_prefix: str, base_part: str) -> str:
        replacement_str = os.path.join(source_prefix, f"transformed_{base_part}/")
        return uri.replace(source_prefix, replacement_str)

    def _read_and_convert_excel_to_csv(
        self, file_name: str, tmp_dirname: str, chunk_size: int = 1000
    ) -> str:

        """
        Read the excel file and convert the specified cells into csv file
        @param file_name: name of the excel file
        @type file_name: str
        @param tmp_dirname: name of the temp dir in which to create a temp csv file
        @type tmp_dirname: str
        @param chunk_size: size of chunk to read before flush to file
        @type chunk_size: int
        @return: name of the output abs file path
        @rtype: str
        """

        self.logger.info(f"Reading excel file at location {file_name}")

        workbook = load_workbook(file_name)
        worksheet = workbook[self.sheet_name]
        starting_row = self.starting_row

        # Enumerate each row and col and flush to file per chunk_size of data
        with tempfile.NamedTemporaryFile(
            mode="w", suffix="csv", dir=tmp_dirname, delete=False
        ) as fd:
            list_of_rows: List[List[Any]] = []

            for each_row in worksheet.iter_rows(
                min_col=self.starting_column,
                max_col=self.ending_column,
                min_row=starting_row,
                max_row=self.ending_row,
            ):
                row_values = []
                for one_cell in each_row:
                    row_values.append(one_cell.value)

                list_of_rows.append(row_values)
                if len(list_of_rows) >= chunk_size:
                    dataframe = pd.DataFrame(list_of_rows)
                    dataframe.to_csv(fd, header=False, index=False, mode="a")
                    list_of_rows = []

            if list_of_rows:
                dataframe = pd.DataFrame(list_of_rows)
                dataframe.to_csv(fd, header=False, index=False, mode="a")

        return fd.name

    def get_data_config_for_snowflake(self) -> Tuple[str, str, Dict[str, str]]:

        """
        Return the configuration used by snowflake. Note it returns "csv", since snowflake doesn't
        naturally support excel format and it is ingesting the converted csv file at the time
        this function is called.
        @return:  A tuple representing the schema in snowflake db, file format an format options
        @rtype:  Tuple
        """
        return (self.data_item_config["schema"], "csv", self.data_item_config["format_options"])
