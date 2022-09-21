from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict, Optional

from dengbase.aws.emr_config_base import Config, read_env_file


class InstanceGroupConfig(Config):
    """
    Configuration object representing an instance group (e.g. Master, Core, Task) used in a
    typical EMR cluster.
    """

    @classmethod
    def instance_from_config_file(cls, config_file: str):
        return cls(read_env_file(config_file))

    @classmethod
    def instance_from_another(cls, source: InstanceGroupConfig):
        return cls(deepcopy(source._conf))

    def __init__(self, configuration: Optional[Dict[str, Any]] = None):
        """
        Constructor of the class. Note the default only has 1 m5.xlarge instances (4 vCore/16G) as
        task instances.
        :param config: Source configuration object
        :param config_file: configuration file path relative to the caller
        """
        super().__init__()
        if configuration:
            self._conf = configuration
        else:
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

    @property
    def conf(self) -> Dict[str, Any]:
        return self._conf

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

    @classmethod
    def instance_from_config_file(cls, config_file: str):
        return cls(read_env_file(config_file))

    @classmethod
    def instance_from_another(cls, source: ClusterConfig):
        return cls(deepcopy(source._conf))

    def __init__(self, configuration: Optional[Dict[str, Any]] = None):
        """
        Constructor
        :param configuration: config as dict
        """
        super().__init__()
        if configuration:
            self._conf = configuration
            instance_groups = self._conf.get("InstanceGroups")
            if instance_groups:
                if instance_groups.get("master"):
                    self._conf["InstanceGroups"]["master"] = InstanceGroupConfig(
                        instance_groups["master"]
                    )
                if instance_groups.get("core"):
                    self._conf["InstanceGroups"]["core"] = InstanceGroupConfig(
                        instance_groups["core"]
                    )
                if instance_groups.get("task"):
                    self._conf["InstanceGroups"]["task"] = InstanceGroupConfig(
                        instance_groups["task"]
                    )
        else:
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
        instance_conf = {
            "InstanceGroups": {
                val.instance_role.lower(): val.conf for val in self._conf["InstanceGroups"].values()
            }
        }

        conf = dict(filter(lambda an_item: an_item[0] != "InstanceGroups", self._conf.items()))

        return json.dumps({**conf, **instance_conf})
