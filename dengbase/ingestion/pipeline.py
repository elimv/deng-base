import glob
import os
import uuid
import yaml
from datetime import datetime
from importlib import import_module
from typing import Any, Dict, List, Tuple, Type

from dengbase.ingestion.endpoint import EndPoint, PipelineExecutionAttribute

NAME_TO_CLS_MAPPING = {
    "Webapi": "dengbase.ingestion.webapi_endpoint.WebApiEndPoint",
    "s3": "dengbase.ingestion.s3_endpoint.S3EndPoint",
    "snowflake": "dengbase.ingestion.snowflake_endpoint.SnowflakeEndPoint",
    "sftp": "dengbase.ingestion.sftp_endpoint.SFTPEndPoint",
    "gsheet": "dengbase.ingestion.gsheet_endpoint.GsheetEndPoint",
}


class EndPointFactory:

    """
    Factory class to create a source and target instance of the end point. To use this class,
    simply call the create_end_points class method and pass the config map. The config map must
    contain the 'source' and 'target' keys.
    """

    @classmethod
    def create_end_points(
        cls: Type["EndPointFactory"],
        config: Dict[str, Any],
        pipeline_attr: PipelineExecutionAttribute,
    ) -> Tuple[EndPoint, EndPoint]:

        """
        Create a tuple of source and target endpoints
        :param config: configuration map as defined in ingestion config file
        :param utc_now: current time in utc
        :param config_file_base_dir: base absolute directory of the config files. This will be
                                     passed to each endpoint class
        :param environment: dev, staging or production environment (passed to endpoint class)
        :return:
        """

        source = config["source"]["name"]
        target = config["target"]["name"]

        if source not in NAME_TO_CLS_MAPPING:
            raise ValueError(f"{source} not in name to object mapping")

        if target not in NAME_TO_CLS_MAPPING:
            raise ValueError(f"{target} not in name to object mapping")

        source_class_name = NAME_TO_CLS_MAPPING[source]
        target_class_name = NAME_TO_CLS_MAPPING[target]

        source_ep: EndPoint = cls.__create_instance(
            source_class_name, config, pipeline_attr, "source"
        )
        target_ep: EndPoint = cls.__create_instance(
            target_class_name, config, pipeline_attr, "target"
        )

        return source_ep, target_ep

    @classmethod
    def __create_instance(
        cls: Type["EndPointFactory"],
        class_name: str,
        config: Dict[str, str],
        pipeline_attr: PipelineExecutionAttribute,
        endpoint_type: str,
    ) -> EndPoint:
        module_import_path, class_import_name = class_name.rsplit(".", maxsplit=1)
        module = import_module(module_import_path)
        instance = getattr(module, class_import_name)(config, pipeline_attr, endpoint_type)
        return instance


class Pipeline:
    def __init__(self, config_file_abs_dir: str):

        """
        Constructor for Pipeline. Parses the config files and separate them into landing vs
        ingestion

        :param config_file_abs_dir: absolute path to the config file
        """
        if not os.path.exists(config_file_abs_dir):
            raise ValueError(f"Invalid directory: {config_file_abs_dir}")

        self.config_file_abs_dir = config_file_abs_dir
        self.utc_now = datetime.utcnow()

        # for each file in the config_file_abs_dir, read and process it
        self.landing_list: List[Dict[str, Any]] = []
        self.ingestion_list: List[Dict[str, Any]] = []
        self.pipeline_uuid = str(uuid.uuid4())

        files = glob.iglob(f"{config_file_abs_dir}/*.yaml")

        for file_path in files:
            if os.path.isdir(file_path):
                continue

            config_dict = self._read_yaml_file(file_path)
            if config_dict["skip"] is True:
                continue

            self.add_to_config_list(config_dict)

    def add_to_config_list(self, config_dict: Dict[str, Any]):

        if config_dict["type"] == "landing":
            self.landing_list.append(config_dict)
        elif config_dict["type"] == "ingestion":
            self.ingestion_list.append(config_dict)
        else:
            raise ValueError("Unrecognized config type")

    def _read_yaml_file(self, file_path) -> Dict[str, Any]:
        with open(file_path, "r") as f:
            ret = yaml.safe_load(f)
        return ret

    def validate(self, environment: str) -> List[str]:

        errors = []

        pipeline_attr = PipelineExecutionAttribute(
            self.utc_now, self.config_file_abs_dir, environment, self.pipeline_uuid
        )

        for each_config in self.landing_list + self.ingestion_list:

            source_ep, target_ep = EndPointFactory.create_end_points(each_config, pipeline_attr)

            try:
                source_ep.set_up()
            except Exception as e:
                errors.append(str(e))

            try:
                target_ep.set_up()
            except Exception as e:
                errors.append(str(e))

        return errors

    def _run(self, environment: str, endpoint_config: List[Dict[str, Any]]) -> None:

        pipeline_attr = PipelineExecutionAttribute(
            self.utc_now, self.config_file_abs_dir, environment, self.pipeline_uuid
        )

        for each_config in endpoint_config:
            source_ep, target_ep = EndPointFactory.create_end_points(each_config, pipeline_attr)
            source_ep.set_up()
            target_ep.set_up()
            source_ep.collect_data_and_transfer_to(target_ep)
            target_ep.clean_up()

    def run(self, environment: str) -> None:
        """
        Run the pipeline. Run the landing config first and then ingestion.
        For now this is simplistic,
        :return:
        """
        self._run(environment, self.landing_list)
        self._run(environment, self.ingestion_list)
