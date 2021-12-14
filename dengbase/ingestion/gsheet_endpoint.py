import os
import pygsheets
import re
import tempfile
from datetime import datetime
from functools import lru_cache
from pygsheets.client import Client
from typing import Dict

from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute
from dengbase.ingestion.format.gsheet import GSheetConfig
from dengbase.util import Util


class GsheetEndPoint(EndPoint):

    ENDPOINT_NAME = "gsheet"

    def __init__(
        self,
        pipeline_config: Dict[str, Dict],
        pipeline_attr: PipelineExecutionAttribute,
        endpoint_type: str,
    ):

        # fail fast
        if pipeline_config["target"]["name"] == self.ENDPOINT_NAME:
            raise ValueError("GsheetEndPoint is not supported as target in data pipeline")

        self.scopes = [
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/spreadsheets",
        ]
        self.temp_dir = tempfile.mkdtemp()

        # logger req
        self.logger = Util.get_logger(self.ENDPOINT_NAME)

        self.config = {}
        data_config = pipeline_config["data_items"]

        for key, each_config in data_config.items():
            self.config[key] = GSheetConfig(key, each_config, endpoint_type)

        self.job_exec_date_utc = datetime.strftime(pipeline_attr.utc_now, "%Y-%m-%d")
        self.logger.info("Created a Gsheet end point")

    def _load_sheet(self, spreadsheet_document: str, worksheet_tab: str, suffix: str) -> str:
        """Read & load a worksheet and export it as csv

        The `spreadsheet_document` should be the title as used by Google Sheets.
        The `worksheet_tab` is the name of the tab in the spreadsheet

        """
        try:
            sheet = self.api.open_by_key(spreadsheet_document)
        except Exception as e:
            self.logger.error(e)
            raise e

        worksheet = sheet.worksheet_by_title(worksheet_tab)

        filename = (
            re.sub(r"\W+", "_", spreadsheet_document) + "_" + re.sub(r"\W+", "_", worksheet.title)
        )

        format = {"csv": pygsheets.ExportType.CSV, "tsv": pygsheets.ExportType.TSV}

        worksheet.export(
            format.get(suffix, pygsheets.ExportType.TSV), path=self.temp_dir, filename=filename
        )

        uri = os.path.join(self.temp_dir, f"{filename}.{suffix}")

        self.logger.info(
            f"Sheet {spreadsheet_document} and worksheet {worksheet.title} "
            f"loaded converted to {uri}"
        )

        return uri

    def collect_data_and_transfer_to(self, target: "EndPoint") -> None:
        """
        Collect data from Google sheets based on configuration. Only the first worksheet can be
        access with viewer permission but editor permission to worksheet is required to access
        other worksheets.

        :param target: target end point implementation
        :return:
        """
        for key, config in self.config.items():
            uri = self._load_sheet(config.spreadsheet_document, config.worksheet_tab, config.suffix)
            target.dump_data(key, uri)

    def dump_data(self, data_item_name: str, data_location_uri: str) -> None:
        raise ValueError("Function not applicable and not implemented")

    @lru_cache()
    def get_api(self) -> Client:

        # Gsheet authorization
        try:
            api = pygsheets.authorize(
                service_account_env_var="SERVICE_ACCOUNT_ENV_VAR", scopes=self.scopes
            )
            return api
        except Exception as e:
            self.logger.error("Authorization error. Check the service account credentials")
            self.logger.error(e)
            raise e

    def set_up(self) -> None:
        self.api = self.get_api()

    def clean_up(self) -> None:
        pass
