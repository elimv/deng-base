"""
Contains classes for AWS elastic map reduce related functions. The file contains helper classes and
their exposed functions to abstract away the expected dictionary structures required by the AWS EMR
api calls. Instead it lets you focus on how you want to configure your instances, clusters and job
parameters.

To submit a job to an EMR cluster, one could 1) create a cluster and submit a step separately or 2)
create a cluster and submit a step at the sametime.

A typical sequence to submit a job looks like the following:

# first start by creating instance groups, for non hadoop applications it's not necessary to have
core nodes
m = InstanceGroupConfig().set_instance_role('Master').set_instance_type(
'r5.2xlarge').set_instance_availability_type('on_demand')
c = InstanceGroupConfig().set_instance_role('Core').set_instance_type('r5.4xlarge')
.set_instance_availability_type('on_demand').set_instance_count(2)
t = InstanceGroupConfig().set_instance_role('Task').set_instance_type('r5.4xlarge')
.set_instance_availability_type('spot').set_instance_count(5)

# create a cluster of above nodes
cluster_config = ClusterConfig().set_instance_group_conf(m).set_instance_group_conf(
c).set_instance_group_conf(t)

# Create a jobs spec:
jobspec = [PySparkJobSpec(path_to_pyspark_script_path = "s3://path/to/python/script",
                         arguments_to_pyspark_scripts = ["args1", "ags2", "arg3", "args4"])
.set_spark_archives("s3://path/to/gziped_venv_tar#environment") ]

# Create an emr client and run steps
e = Emr()
cluster_id, cluste_arn = e.start_cluster("sample_job_running_cluster", "s3://path/to/logfiles",
cluster_config)
e.wait_for_cluster_to_run(cluster_id)
step_id = e.submit_spark_job_to_cluster(cluster_id, jobspec)
e.wait_for_job_to_finish(cluster_id, step_id)
e.stop_cluster(cluster_id)

"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from copy import deepcopy
from functools import reduce
from typing import Any, Dict, List, Optional, Tuple, Union

from dengbase.aws.aws_hook import AwsHook
from dengbase.logger import LoggingMixin


def read_env_file(config_file: str) -> Dict[str, Any]:
    """
    read end file contents
    :param config_file: Configuration file path relative to the caller
    :return: A dictionary representing the config file json
    """
    with open(config_file, "r") as f:
        return json.load(f)


class Config(ABC, LoggingMixin):
    """
    Abstract base class for configuration of instance group, cluster and specs, etc.
    """

    def __init__(self, config: Optional[Config] = None, config_file: Optional[str] = None) -> None:
        """
        Constructor of class. If no config file is provided and a source configuration object is
        provided, it serves as a copy constructor. Config file should be json format, and path
        to the config file should be relative to the caller.
        :param config: Source configuration object
        :param config_file: configuration file path relative to the caller
        """
        # if config file is passed in, it takes precedence
        super().__init__()
        # _raw_conf contains a dict read directly from the file. Subclasses may need to transform it
        # into _conf
        self._raw_conf: Dict[str, Any] = {}
        self._conf: Dict[str, Any] = {}
        if config_file is not None:
            self.logger.info(f"config file path = {config_file}")
            self._raw_conf = read_env_file(config_file)
            self.initialize_internal_conf()
        elif config is not None:
            self._conf = deepcopy(config._conf)

    @abstractmethod
    def initialize_internal_conf(self):
        """
        All subclasses should implement this method, by turning the structure read in from file into
        an internal representation
        :return: None
        """
        pass

    @abstractmethod
    def to_aws(self) -> Union[Dict[str, Any], List[Any]]:
        """
        Convert this config object to Dict or List format accepted by AWS EMR api.
        :return: A dictionary or list typically required as parameter passed to AWS EMR api call
        """
        pass

    def __str__(self) -> str:
        """
        Get the readable str representation of the configuration object
        :return: json string
        """
        return json.dumps(self._conf)


class InstanceGroupConfig(Config):
    """
    Configuration object representing an instance group (e.g. Master, Core, Task) used in a
    typical EMR cluster.
    """

    def __init__(self, config: Optional[Config] = None, config_file: Optional[str] = None):
        """
        Constructor of the class. If both parameters are None, it creates a default instance. Note
        the default only has 3 m5.xlarge instances (4 vCore/16G) as task instances.
        :param config: Source configuration object
        :param config_file: configuration file path relative to the caller
        """
        super().__init__(config, config_file)
        if not self._conf and not self._raw_conf:
            self._conf = {
                "Name": "TASK__1__m5.xlarge",
                "Market": "SPOT",
                "InstanceRole": "TASK",
                "InstanceCount": 1,
                "InstanceType": "m5.xlarge",
                "EbsConfiguration": {
                    "EbsBlockDeviceConfigs": [
                        {
                            "VolumeSpecification": {"SizeInGB": 64, "VolumeType": "gp2"},
                            "VolumesPerInstance": 4,
                        }
                    ]
                },
            }
            self.logger.info(f"Created a default instance group: {self}")

    def initialize_internal_conf(self):
        self._conf = self._raw_conf

    @property
    def instance_role(self) -> str:
        """
        Returns the instance role
        :return:  instance role
        """
        return self._conf["InstanceRole"]

    def set_conf(self, conf: Dict[str, Any]) -> InstanceGroupConfig:
        """
        Set the internal configuration based on a Dict
        :param conf:  Configuration as Dict
        :return: this object
        """
        self._conf = deepcopy(conf)
        return self

    def set_instance_count(self, instance_count: int) -> InstanceGroupConfig:
        """
        Set number of instance in the group. There is an upper limit of 50 instances allowed in
        each group
        :param instance_count: number of instances
        :return: this object
        """

        if instance_count < 1 or instance_count > 50:
            raise ValueError("Instance count should be between 1 and 50, inclusive")

        self._conf["InstanceCount"] = instance_count
        self._conf["Name"] = (
            f"{self._conf['InstanceRole']}__{self._conf['InstanceCount']}__"
            f"{self._conf['InstanceType']}"
        )

        return self

    def set_instance_type(self, instance_type: str) -> InstanceGroupConfig:
        """
        set the instance type
        :param instance_type: Type of instance as defined by AWS. See
        https://aws.amazon.com/ec2/instance-types/ for more info.
        :return: this object
        """
        self._conf["InstanceType"] = instance_type
        self._conf["Name"] = (
            f"{self._conf['InstanceRole']}__{self._conf['InstanceCount']}__"
            f"{self._conf['InstanceType']}"
        )
        return self

    def set_instance_role(self, instance_role: str) -> InstanceGroupConfig:
        """
        set the instance role. Must be either MASTER, CORE or TASK, case IN-sensitive
        :param instance_role: Instance role name
        :return: this object
        """

        instance_role_in_upper = instance_role.upper()
        if (
            instance_role_in_upper != "MASTER"
            and instance_role_in_upper != "CORE"
            and instance_role_in_upper != "TASK"
        ):
            raise ValueError("EMR instance role has to be one of MASTER, CORE, or TASK")

        self._conf["InstanceRole"] = instance_role_in_upper
        self._conf["Name"] = (
            f"{self._conf['InstanceRole']}__{self._conf['InstanceCount']}__"
            f"{self._conf['InstanceType']}"
        )

        return self

    def set_instance_availability_type(self, availability_type: str) -> InstanceGroupConfig:
        """
        Set availability type. Either SPOT or ON_DEMAND, case IN-sensitive
        :param availability_type: availability type
        :return: this object
        """
        availability_upper = availability_type.upper()
        if availability_upper != "SPOT" and availability_upper != "ON_DEMAND":
            raise ValueError("EMR instance availability has to be either SPOT or ON_DEMAND")

        self._conf["Market"] = availability_upper
        return self

    def to_aws(self) -> Dict[str, Any]:
        """
        Returns a dict accepted by AWS emr api.
        :return: a dict accepted by AWS emr api
        """
        return self._conf

    def __str__(self):
        return json.dumps(self._conf)


class ClusterConfig(Config):
    """
    Configuration representing an EMR Cluster
    """

    def __init__(self, config: Optional[ClusterConfig] = None, config_file: Optional[str] = None):
        """
        Constructor. If both parameters are None, a default config is created
        :param config: A source configuration object
        :param config_file: path to configuration file relative to the caller
        """
        super().__init__(config, config_file)
        if not self._conf and not self._raw_conf:
            master_conf = (
                InstanceGroupConfig()
                .set_instance_role("MASTER")
                .set_instance_availability_type("ON_DEMAND")
                .set_instance_count(1)
            )
            core_conf = (
                InstanceGroupConfig()
                .set_instance_role("CORE")
                .set_instance_availability_type("ON_DEMAND")
                .set_instance_count(2)
            )
            task_conf = InstanceGroupConfig().set_instance_count(15)
            self._conf = {
                "KeepJobFlowAliveWhenNoSteps": True,
                "InstanceGroups": {"master": master_conf, "core": core_conf, "task": task_conf},
            }
            self.logger.info(f"Created a default cluster: {self}")

    def initialize_internal_conf(self) -> None:
        """
        initialize internal conf structure.
        :return: None
        """
        self._conf["InstanceGroups"] = {}
        if self._raw_conf.get("master"):
            self._conf["InstanceGroups"]["master"] = InstanceGroupConfig().set_conf(
                self._raw_conf["master"]
            )
        if self._raw_conf.get("core"):
            self._conf["InstanceGroups"]["core"] = InstanceGroupConfig().set_conf(
                self._raw_conf["core"]
            )
        if self._raw_conf.get("task"):
            self._conf["InstanceGroups"]["task"] = InstanceGroupConfig().set_conf(
                self._raw_conf["task"]
            )
        self._conf["KeepJobFlowAliveWhenNoSteps"] = self._raw_conf["KeepJobFlowAliveWhenNoSteps"]

    def set_keep_job_flow_alive_when_no_steps(self, keep_alive: bool = False) -> ClusterConfig:
        """
        Sets KeepJobFloAliveWhenNoSteps conf
        :param keep_alive: True or False
        :return: this object
        """
        self._conf["KeepJobFlowAliveWhenNoSteps"] = keep_alive
        return self

    def set_instance_group_conf(self, conf: InstanceGroupConfig) -> ClusterConfig:
        """
        Set the configuration for MASTER, CORE or TASK role.
        :param conf: configuration for that instance role
        :return: None
        """

        instance_role_lower = conf.instance_role.lower()
        if (
            instance_role_lower != "master"
            and instance_role_lower != "core"
            and instance_role_lower != "task"
        ):
            raise ValueError("Must use master, core or task as name for the instance role")
        self._conf["InstanceGroups"][instance_role_lower] = conf

        return self

    def to_aws(self) -> Dict[str, Any]:
        """
        Returns a dictionary accepted by AWS EMR api
        :return: dictionary accepted by AWS EMR api
        """
        instance_conf = {
            "InstanceGroups": [val.to_aws() for val in self._conf["InstanceGroups"].values()]
        }

        conf = dict(filter(lambda an_item: an_item[0] != "InstanceGroups", self._conf.items()))

        return {**conf, **instance_conf}

    def __str__(self) -> str:
        """
        String representation of the configuration
        :return:  string representation of the configuration
        :rtype:  str
        """
        return json.dumps(self.to_aws())


class PySparkStepArguments(Config):
    """
    A Configuration class that wraps up the arguments needed to pass to the steps. This is a
    convenience class that tries to eliminate the need to manually construct a list to pass to
    the PYSparkJobSpec class.
    """

    def __init__(
        self, config: Optional[PySparkStepArguments] = None, config_file: Optional[str] = None
    ):
        """
        Constructor. If both config and config_file is None, a default skeleton conf is created.
        :param config:  Source configuration object.
        :param config_file: Config file
        """
        super().__init__(config, config_file)

        if not self._conf:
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

    def initialize_internal_conf(self):
        """
        initialize internal representation of the config. If no "args" exist in the configuration,
        create an empty array here.
        :return: None
        :rtype: None
        """
        if "pyspark_path" not in self._raw_conf:
            raise ValueError("Missing field pyspark_path in the config file")

        self._conf = deepcopy(self._raw_conf)

    def set_driver_core(self, number_of_vcores: int) -> PySparkStepArguments:
        """
        Set the number of v cores for the driver.
        :param number_of_vcores: number of vCores
        :return: this object
        """
        if "conf" not in self._conf:
            self._conf["conf"] = {}
        return self.set_spark_conf("spark.driver.core", number_of_vcores)

    def set_driver_memory(self, memory: str) -> PySparkStepArguments:
        """
        Set the memory for the driver.
        :param memory: memory with unit(g, m, k). If no unit is specified, it's assumed to by bytes
        :return: this object
        """
        if "conf" not in self._conf:
            self._conf["conf"] = {}
        return self.set_spark_conf("spark.driver.memory", memory)

    def set_executor_cores(self, number_of_cores: int) -> PySparkStepArguments:
        """
        Set the number of v cores for the executors. This function doesn't impose upper limit for
        the number of vCores, but empirically shouldn't be bigger than 5.
        :param number_of_vcores: number of vCores
        :return: this object
        """
        if "conf" not in self._conf:
            self._conf["conf"] = {}
        return self.set_spark_conf("spark.executor.core", number_of_cores)

    def set_executor_memory(self, memory: str) -> PySparkStepArguments:
        """
        Set the memory for the driver.
        :param memory: memory with unit(g, m, k). If no unit is specified, it's assumed to by bytes
        :return: this object
        """
        if "conf" not in self._conf:
            self._conf["conf"] = {}
        return self.set_spark_conf("spark.executor.memory", memory)

    def set_executor_instance(self, num_executors: int) -> PySparkStepArguments:
        """
        Set the number of executor instances
        :param num_executors: number of executor instances
        :return:  this object
        """
        if "conf" not in self._conf:
            self._conf["conf"] = {}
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

    def set_spark_args(self, args: List[str] = None) -> PySparkStepArguments:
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

    def to_aws(self) -> List[str]:
        """
        Returns a list of arguments to be used by the PySparkJobSpec
        :return: a list of arguments
        :rtype: List[str]
        """
        conf_list = [f"{k}={v}" for k, v in self._conf["conf"].items()]
        conf: List[str] = reduce(lambda a_list, item: a_list + ["--conf", item], conf_list, [])
        return_list = [
            self._conf["command"],
            "--deploy-mode",
            self._conf["deploy-mode"],
            "--master",
            self._conf["master"],
        ]

        if "archives" in self._conf:
            return_list.extend(["--archives", self._conf["archives"]])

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
        return self.__repr__()

    def __repr__(self):
        return json.dumps(self._conf)


class PySparkJobSpec(Config):
    """
    Configuration for a pyspark job step in the cluster.
    """

    def __init__(
        self,
        path_to_pyspark_script_path: str = None,
        arguments_to_pyspark_scripts: List[str] = None,
        config: Optional[PySparkJobSpec] = None,
        config_file: Optional[str] = None,
    ):
        """
        Constructor. If both parameters are None, a skeleton config is created that will only be
        successful if more arguments are added.
        :param config: A source configuration object
        :param config_file: path to configuration file relative to the caller
        """
        super().__init__(config, config_file)

        if not self._conf:

            if not path_to_pyspark_script_path:
                raise ValueError(
                    "Must specify valid path to pyspark script when constructing "
                    "PySparkJobSpec using default values"
                )

            self._conf = {
                "Name": "Spark Application",
                "ActionOnFailure": "TERMINATE_CLUSTER",
                "HadoopJarStep": {
                    "Jar": "command-runner.jar",
                    "Args": PySparkStepArguments()
                    .set_pyspark_script(path_to_pyspark_script_path)
                    .set_spark_args(arguments_to_pyspark_scripts),
                },
            }
            self.logger.info(f"Created a default PySparkJob: {self}")

    def initialize_internal_conf(self) -> None:
        """
        convert _raw_conf into internal _conf. If spark step arguments don't exist in the raw_conf,
        then a default copy is created.
        :return: None
        :rtype: None
        """
        self._conf = deepcopy(self._raw_conf)
        if "HadoopJarStep" not in self._raw_conf or "Args" not in self._raw_conf["HadoopJarStep"]:
            job_arguments = PySparkStepArguments()
        else:
            job_arguments = PySparkStepArguments().set_step_arguments(
                self._raw_conf["HadoopJarStep"]["Args"]
            )
        self._conf["HadoopJarStep"]["Args"] = job_arguments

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

    def set_args(self, job_args: PySparkStepArguments) -> PySparkJobSpec:
        """
        Sets the arguments to the spark job
        :param args: an object of type PySparkStepArguments
        If the list of arguments is modified after calling this function, the modification will
        not be seen by this PySparkJobSpec object.
        :return: this object
        """
        self._conf["HadoopJarStep"]["Args"] = job_args
        return self

    def __str__(self):
        return self.__repr__()

    def __repr__(self) -> str:
        """
        Returns a string representation of the config
        :return:  A string representation
        """
        conf = deepcopy(self.to_aws())
        conf["HadoopJarStep"]["Args"] = json.loads(repr(self._conf["HadoopJarStep"]["Args"]))
        return json.dumps(conf)

    def to_aws(self) -> Dict[str, Any]:
        """
        Returns a dict accepted by AWS EMR api
        :return: a dictionary of config
        """
        conf = deepcopy(self._conf)
        conf["HadoopJarStep"]["Args"] = self._conf["HadoopJarStep"]["Args"].to_aws()
        return conf


class Emr(AwsHook):
    """
    This class wraps up the AWS EMR api to make it easy for the caller to use the API.
    """

    SERVICE_NAME = "emr"

    def __init__(
        self,
        applications: Optional[List[Dict[str, str]]] = None,
        configurations: Optional[List[Dict[str, Any]]] = None,
        service_role: Optional[str] = None,
        job_flow_role: Optional[str] = None,
        release_label: Optional[str] = None,
    ):
        """
        constructor
        :param applications: A list of Dict of applications
        :param configurations: A list of configurations. If none, uses default value
        :param service_role: name of the emr service role. Uses default if unspecified
        :param job_flow_role: name of the emr job flow role.
        :param release_label: release label for the emr. Uses 6.6 if unspecified.
        """
        super().__init__()

        if applications is None:
            self.applications = [{"Name": "Spark"}]
        else:
            self.applications = applications

        if configurations is None:
            self.configurations = [
                {
                    "Classification": "spark-env",
                    "Properties": {},
                    "Configurations": [
                        {
                            "Classification": "export",
                            "Properties": {"PYSPARK_PYTHON": "./environment/bin/python"},
                        }
                    ],
                }
            ]
        else:
            self.configurations = configurations

        self.service_role = "EMR_DefaultRole" if service_role is None else service_role
        self.job_flow_role = "EMR_EC2_DefaultRole" if job_flow_role is None else job_flow_role
        self.release_label = "emr-6.6.0" if release_label is None else release_label

    def start_cluster(
        self,
        name: str,
        log_uri: str,
        cluster_config: ClusterConfig,
        step_config: Optional[List[PySparkJobSpec]] = None,
    ) -> Tuple[str, str]:
        """
        Start a cluster and optionally run the steps if the step_config is not None.
        :param name: name of the cluster
        :param log_uri: Location of the log_uri. If None then no log is persisted
        :param cluster_config: An object of ClusterConfig
        :param step_config: A list of PysparkJobSpec
        :return: A tuple of job_flow_id and the cluster arn. The job_flow_id can be used to
        retrieve more info about the cluster.
        """

        kwargs = {
            "Name": name,
            "LogUri": log_uri,
            "Instances": cluster_config.to_aws(),
            "Applications": self.applications,
            "ServiceRole": self.service_role,
            "JobFlowRole": self.job_flow_role,
            "ReleaseLabel": self.release_label,
            "Configurations": self.configurations,
        }

        if step_config is not None:
            kwargs["Steps"] = [step.to_aws() for step in step_config]

        result = self.client.run_job_flow(**kwargs)

        job_flow_id = result["JobFlowId"]
        cluster_arn = result["ClusterArn"]
        return job_flow_id, cluster_arn

    def submit_spark_job_to_cluster(
        self, cluster_id: str, step_config: List[PySparkJobSpec]
    ) -> List[str]:
        """
        Submit a job to the cluster for execution
        :param cluster_id: cluster id returned by AWS EMR
        :param step_config: a list of PySparkJobSpec object
        :return: A dictionary of responses
        """
        step_config_list = [step.to_aws() for step in step_config]
        steps = self.client.add_job_flow_steps(JobFlowId=cluster_id, Steps=step_config_list)
        return steps["StepIds"]

    def stop_cluster(self, cluster_ids: List[str]) -> None:
        """
        Stop the cluster
        :param cluster_ids: A list of cluster id
        :return: None
        :rtype: None
        """
        self.client.terminate_job_flows(JobFlowIds=cluster_ids)

    def describe_cluster(self, cluster_id: str) -> Dict[str, Any]:
        """
        Describe the cluster
        :param cluster_id: cluster id
        :return: response from AWS in dictionary
        """
        if not cluster_id:
            raise ValueError("Parameter cluster_id cannot be an empty string")
        return self.client.describe_cluster(ClusterId=cluster_id)

    def is_cluster_running(self, cluster_id: str) -> bool:
        """
        Returns true if cluster is running, false otherwise
        :param cluster_id: cluster id
        :return: true or false
        """
        desc = self.describe_cluster(cluster_id)
        return desc["Cluster"]["Status"]["State"] == "RUNNING"

    def is_cluster_waiting(self, cluster_id: str) -> bool:
        """
        Return true if cluster is waiting state, false otherwise
        :param cluster_id: cluster id
        :return: true or false
        """
        desc = self.describe_cluster(cluster_id)
        return desc["Cluster"]["Status"]["State"] == "WAITING"

    def is_cluster_terminated(self, cluster_id: str) -> bool:
        """
        returns true if cluster is terminated, false otherwise
        :param cluster_id: cluster id
        :return: true or false
        """
        desc = self.describe_cluster(cluster_id)
        return desc["Cluster"]["Status"]["State"] == "TERMINATED"

    def wait_for_job_to_finish(
        self, cluster_id: str, job_id: str, poll_interval: int = 60, max_wait_time: int = 36000
    ) -> None:
        """
        Wait for the job to finish
        :param cluster_id: cluster id
        :param job_id: job id
        :param poll_interval: how often to poll, in seconds
        :param max_wait_time: maximum time to wait
        :return: None
        """
        self._wait_on_waiter(
            "step_complete", cluster_id, poll_interval, max_wait_time, job_id=job_id
        )

    def wait_for_cluster_to_terminate(
        self, cluster_id: str, poll_interval: int = 60, max_wait_time: int = 36000
    ) -> None:
        """
        Wait for the cluster to terminate
        :param cluster_id: cluster id
        :param poll_interval: how often to poll, in seconds
        :param max_wait_time: maximum time to wait, in seconds
        :return: None
        """
        self._wait_on_waiter("cluster_terminated", cluster_id, poll_interval, max_wait_time)

    def wait_for_cluster_to_run(
        self, cluster_id: str, poll_interval: int = 60, max_wait_time: int = 36000
    ) -> None:
        """
        Wait for the cluster to be in running state
        :param cluster_id: cluster id
        :param poll_interval: how often to poll, in seconds
        :param max_wait_time: maximum time to wait, in seconds
        :return: None
        """
        self._wait_on_waiter("cluster_running", cluster_id, poll_interval, max_wait_time)

    def _wait_on_waiter(
        self,
        waiter_name: str,
        cluster_id: str,
        poll_interval: int,
        max_wait_time: int,
        job_id: str = None,
    ):

        kwargs = {
            "ClusterId": cluster_id,
            "WaiterConfig": {"Delay": poll_interval, "MaxAttempts": max_wait_time // poll_interval},
        }

        if job_id is not None:
            kwargs["StepId"] = job_id

        waiter = self.client.get_waiter(waiter_name)
        waiter.wait(**kwargs)
