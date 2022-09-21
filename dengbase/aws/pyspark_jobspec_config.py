from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict, List, Optional, Union

from dengbase.aws.emr_config_base import Config, read_env_file
from dengbase.aws.pyspark_step_config import PySparkStepArguments


class PySparkJobSpec(Config):
    """
    Configuration for a pyspark job step in the cluster.
    """

    @classmethod
    def instance_from_config_file(cls, config_file: str) -> PySparkJobSpec:
        return cls(read_env_file(config_file))

    @classmethod
    def instance_from_another(cls, source: PySparkJobSpec) -> PySparkJobSpec:
        return cls(deepcopy(source._conf))

    def __init__(self, configuration: Optional[Dict[str, Any]] = None):
        """
        Constructor. It tries to initialize from a source object or config file first. If both are
        None, then it will initialize this object from step_args. If all 3 params are none an
        exception is thrown.
        :param config: A source configuration object
        :param config_file: path to configuration file relative to the caller
        """
        super().__init__()

        if configuration:
            self._conf = configuration
            if "HadoopJarStep" in self._conf:
                Args = self._conf.get("HadoopJarStep")
                if Args:
                    self._conf["HadoopJarStep"]["Args"] = PySparkStepArguments(
                        self._conf["HadoopJarStep"]["Args"]
                    )
        else:
            self._conf = {
                "Name": "Spark Application",
                "ActionOnFailure": "CONTINUE",
                "HadoopJarStep": {"Jar": "command-runner.jar", "Args": PySparkStepArguments()},
            }
            self.logger.info(f"Created a default PySparkJob: {self}")

    def set_spark_conf(self, conf_name: str, conf_val: Union[str, int, float]) -> PySparkJobSpec:
        """
        Sets additional configurations for the pyspark job
        :param conf_name: name of the configuration
        :param conf_val: value of the configuration
        :return: this object
        """
        if "HadoopJarStep" not in self._conf or "Args" not in self._conf["HadoopJarStep"]:
            raise ValueError("PySparkJobSpec must contain HadoopJarStep['Args']")

        self._conf["HadoopJarStep"]["Args"].set_spark_conf(conf_name, conf_val)
        return self

    def set_spark_archives(self, archive_path: str) -> PySparkJobSpec:
        """
        Optional sets the archive for pyspark script
        :param archive_path:  path to the archive
        :return: this object
        """

        if "HadoopJarStep" not in self._conf or "Args" not in self._conf["HadoopJarStep"]:
            raise ValueError("PySparkJobSpec must contain HadoopJarStep['Args']")

        self._conf["HadoopJarStep"]["Args"].set_archives(archive_path)
        return self

    def set_pyspark_script(self, path_to_script: str) -> PySparkJobSpec:
        """
        Sets the pyspark script
        :param path_to_script: path to the pyspark script
        :return: this object
        """

        if "HadoopJarStep" not in self._conf or "Args" not in self._conf["HadoopJarStep"]:
            raise ValueError("PySparkJobSec must contain HadoopJarStep['Args']")

        self._conf["HadoopJarStep"]["Args"].set_pyspark_script(path_to_script)
        return self

    def set_spark_args(self, spark_args: List[str]) -> PySparkJobSpec:
        """
        Sets the arguments to the pyspark script.
        :param spark_args:
        :return: this object
        """
        if "HadoopJarStep" not in self._conf or "Args" not in self._conf["HadoopJarStep"]:
            raise ValueError("PySparkJobSec must contain HadoopJarStep['Args']")

        self._conf["HadoopJarStep"]["Args"].set_spark_args(spark_args)
        return self

    def set_step_name(self, name: str) -> PySparkJobSpec:
        """
        Sets the step name
        :param name: Name of the step
        :return: this object
        """
        self._conf["Name"] = name
        return self

    def set_action_on_failure(self, action: str) -> PySparkJobSpec:
        """
        Sets action on failure. It has to be "terminate_cluster", "cancel_and_wait", or "continue"
        :param action: name of the action
        :return: this object
        """

        action_upper = action.upper()
        if (
            action_upper != "TERMINATE_CLUSTER"
            and action_upper != "CANCEL_AND_WAIT"
            and action_upper != "CONTINUE"
        ):
            raise ValueError(
                "Action on failure must be one of TERMINATE_CLUSTER, CANCEL_AND_WAIT " "or CONTINUE"
            )

        self._conf["ActionOnFailure"] = action_upper

        return self

    def set_pyspark_job_step(self, job_args: PySparkStepArguments) -> PySparkJobSpec:
        """
        Sets the arguments to the spark job
        :param args: an object of type PySparkStepArguments
        If the list of arguments is modified after calling this function, the modification will
        not be seen by this PySparkJobSpec object.
        :return: this object
        """
        self._conf["HadoopJarStep"]["Args"] = job_args
        return self

    def __str__(self) -> str:
        """
        Returns a string representation of the config
        :return:  A string representation
        """
        if "HadoopJarStep" not in self._conf or not self._conf["HadoopJarStep"]["Args"]:
            raise ValueError("PySparkJobSpec must contain element HadoopJarStep['Args']")

        conf = dict(filter(lambda an_item: an_item[0] != "HadoopJarStep", self._conf.items()))

        hadoopJar = {
            "HadoopJarStep": {
                "Jar": self._conf["HadoopJarStep"]["Jar"],
                "Args": self._conf["HadoopJarStep"]["Args"]._conf,
            }
        }

        return json.dumps({**conf, **hadoopJar})

    def to_aws(self) -> Dict[str, Any]:
        """
        Returns a dict accepted by AWS EMR api
        :return: a dictionary of config
        """
        conf = deepcopy(self._conf)
        conf["HadoopJarStep"]["Args"] = self._conf["HadoopJarStep"]["Args"].to_aws()
        return conf
