from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict, List, Optional, Union

from dengbase.aws.emr.emr_config_base import Config, read_env_file


class PySparkStepArguments(Config):
    """
    A Configuration class that wraps up the arguments needed to pass to the steps. This is a
    convenience class that tries to eliminate the need to manually construct a list to pass to
    the PYSparkJobSpec class.
    """

    @classmethod
    def instance_from_config_file(cls, config_file: str) -> PySparkStepArguments:
        return cls(read_env_file(config_file))

    @classmethod
    def instance_from_another(cls, config: PySparkStepArguments) -> PySparkStepArguments:
        return cls(deepcopy(config._conf))

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Constructor.
        :param config:  Source configuration dict
        """
        super().__init__()

        if config:
            self._conf = config
            self._conf.setdefault("conf", {})
        else:
            self._conf = {
                "command": "spark-submit",
                "deploy-mode": "cluster",
                "master": "yarn",
                "conf": {
                    "spark.driver.core": 4,
                    "spark.driver.memory": "25g",
                    "spark.executor.core": 4,
                    "spark.executor.memory": "25g",
                    "spark.executor.memoryOverhead": "2g",
                },
                "args": [],
            }
            self.logger.info(f"Created default arguments: {self}")

    def set_driver_core(self, number_of_vcores: int) -> PySparkStepArguments:
        """
        Set the number of v cores for the driver.
        :param number_of_vcores: number of vCores
        :return: this object
        """
        return self.set_spark_conf("spark.driver.core", number_of_vcores)

    def set_driver_memory(self, memory: str) -> PySparkStepArguments:
        """
        Set the memory for the driver.
        :param memory: memory with unit(g, m, k). If no unit is specified, it's assumed to by bytes
        :return: this object
        """
        return self.set_spark_conf("spark.driver.memory", memory)

    def set_executor_cores(self, number_of_cores: int) -> PySparkStepArguments:
        """
        Set the number of v cores for the executors. This function doesn't impose upper limit for
        the number of vCores, but empirically shouldn't be bigger than 5.
        :param number_of_vcores: number of vCores
        :return: this object
        """
        return self.set_spark_conf("spark.executor.core", number_of_cores)

    def set_executor_memory(self, memory: str) -> PySparkStepArguments:
        """
        Set the memory for the driver.
        :param memory: memory with unit(g, m, k). If no unit is specified, it's assumed to by bytes
        :return: this object
        """
        return self.set_spark_conf("spark.executor.memory", memory)

    def set_executor_instance(self, num_executors: int) -> PySparkStepArguments:
        """
        Set the number of executor instances
        :param num_executors: number of executor instances
        :return:  this object
        """
        return self.set_spark_conf("spark.executor.instances", num_executors)

    def set_step_arguments(self, spark_step_config: Dict[str, Any]) -> PySparkStepArguments:
        """
        Sets the internal representation of the step arguments from the passed parameter.
        :param spark_arguments_config: A dictionary representing the spark arguments config
        :return: this object
        """
        self._conf = deepcopy(spark_step_config)
        return self

    def set_deploy_mode(self, deploy_mode: str) -> PySparkStepArguments:
        """
        Set the deploy mode
        :param deploy_mode: Deploy mode, cluster or client
        :return:  this object
        """
        deploy_mode_lower = deploy_mode.lower()
        if deploy_mode_lower != "cluster" and deploy_mode_lower != "client":
            raise ValueError("Deploy mode must be either cluster or client")
        self._conf["deploy-mode"] = deploy_mode_lower
        return self

    def set_spark_conf(
        self, conf_name: str, conf_val: Union[str, int, float]
    ) -> PySparkStepArguments:
        """
        Set the configuration specific to spark
        :param conf_name: spark configuration name
        :param conf_val: parameter value
        :return: this object
        """
        self._conf["conf"][conf_name] = conf_val
        return self

    def set_pyspark_script(self, path_to_script: str) -> PySparkStepArguments:
        """
        Sets the script to pyspark program
        :param path_to_script: path to the script, e.g. s3
        :return: this object
        """
        if not path_to_script:
            raise ValueError("Must specify a non empty path to pyspark script")

        self._conf["pyspark_path"] = path_to_script
        return self

    def set_spark_args(self, args: Optional[List[str]] = None) -> PySparkStepArguments:
        """
        Sets the list of arguments to the pyspark script. It should NOT include the location of the
        pyspark script. The list can be mutated  outside of this function without impact behavior
        of this object.
        :param args: List of arguments the spark program expects
        :return: this object
        """
        cloned_args = deepcopy(args)
        if cloned_args is None:
            cloned_args = []

        if "args" not in self._conf:
            self._conf["args"] = []

        self._conf["args"] = cloned_args
        return self

    def set_archives(self, archive: str) -> PySparkStepArguments:
        """
        Set the archive location
        :param archive:  archive for zipped venv or other files
        :return: this object
        """
        self._conf["archives"] = archive
        return self

    def set_packages(self, package_name: str) -> PySparkStepArguments:
        """
        Set additional packages to be downloaded for the spark job
        :param package_name: comma separated list of Maven ordinates
        :return: this object
        """
        self._conf["packages"] = package_name
        return self

    def _convert_args_to_list(self, arg_names: List[str]) -> List[str]:

        list_to_return = []
        for arg in arg_names:
            if arg in self._conf:
                list_to_return.extend([f"--{arg}", self._conf[arg]])

        return list_to_return

    def to_aws(self) -> List[str]:
        """
        Returns a list of arguments to be used by the PySparkJobSpec
        :return: a list of arguments
        :rtype: List[str]
        """

        conf = []
        for key, value in self._conf["conf"].items():
            conf.extend(["--conf", f"{key}={value}"])

        return_list = [self._conf["command"]]

        return_list.extend(
            self._convert_args_to_list(["deploy-mode", "master", "archives", "packages"])
        )

        if conf:
            return_list.extend(conf)

        if "pyspark_path" not in self._conf or not self._conf["pyspark_path"]:
            raise ValueError("PySparkStepArguments must contain path to the pyspark script")
        else:
            return_list.append(self._conf["pyspark_path"])

        if "args" in self._conf and self._conf["args"]:
            return_list.extend(self._conf["args"])

        return return_list

    def __str__(self) -> str:
        """
        Return a string representation of the configuration
        :return: a string representation of the config
        :rtype: str
        """
        return json.dumps(self._conf)
