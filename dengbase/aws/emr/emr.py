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

import logging
from botocore.waiter import ClientError, Waiter, WaiterError
from tenacity import (
    Retrying,
    after_log,
    before_log,
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)
from typing import Any, Dict, List, Optional, Tuple

from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.emr.cluster_config import ClusterConfig
from dengbase.aws.emr.pyspark_jobspec_config import PySparkJobSpec

retry_logger = logging.getLogger("emr.log")


class EmrClusterFailureError(Exception):

    error_str = "An error occurred while waiting on EMR cluster"

    def __init__(self, cluster_id: str, errors: Dict[str, Any]):
        self.cluster_id = cluster_id
        self.errors = errors

    def __str__(self):
        return f"{self.error_str} [{self.cluster_id}]: {self.errors}"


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

    @retry(
        wait=wait_random_exponential(multiplier=10, max=60),
        retry=retry_if_exception_type(ClientError),
        stop=stop_after_attempt(10),
        before=before_log(retry_logger, logging.INFO),
        after=after_log(retry_logger, logging.INFO),
        before_sleep=before_sleep_log(retry_logger, logging.INFO),
    )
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

    @retry(
        wait=wait_random_exponential(multiplier=10, max=60),
        retry=retry_if_exception_type(ClientError),
        stop=stop_after_attempt(10),
        before=before_log(retry_logger, logging.INFO),
        after=after_log(retry_logger, logging.INFO),
        before_sleep=before_sleep_log(retry_logger, logging.INFO),
    )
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

    @retry(
        wait=wait_random_exponential(multiplier=10, max=60),
        retry=retry_if_exception_type(ClientError),
        stop=stop_after_attempt(10),
        before=before_log(retry_logger, logging.INFO),
        after=after_log(retry_logger, logging.INFO),
        before_sleep=before_sleep_log(retry_logger, logging.INFO),
    )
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
        self,
        cluster_id: str,
        job_id: str,
        poll_interval: int = 60,
        max_wait_time: int = 36000,
        multiplier: int = 100,
        max_wait_time_between_retry=600,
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
            "step_complete",
            cluster_id,
            poll_interval,
            max_wait_time,
            multiplier,
            max_wait_time_between_retry,
            job_id=job_id,
        )

    def wait_for_cluster_to_terminate(
        self,
        cluster_id: str,
        poll_interval: int = 60,
        max_wait_time: int = 36000,
        multiplier: int = 100,
        max_wait_time_between_retry=600,
    ) -> None:
        """
        Wait for the cluster to terminate
        :param cluster_id: cluster id
        :param poll_interval: how often to poll, in seconds
        :param max_wait_time: maximum time to wait, in seconds
        :return: None
        """
        self._wait_on_waiter(
            "cluster_terminated",
            cluster_id,
            poll_interval,
            max_wait_time,
            multiplier,
            max_wait_time_between_retry,
        )

    def wait_for_cluster_to_run(
        self,
        cluster_id: str,
        poll_interval: int = 60,
        max_wait_time: int = 36000,
        multiplier: int = 100,
        max_wait_time_between_retry=600,
    ) -> None:
        """
        Wait for the cluster to be in running state
        :param cluster_id: cluster id
        :param poll_interval: how often to poll, in seconds
        :param max_wait_time: maximum time to wait, in seconds
        :return: None
        """
        self._wait_on_waiter(
            "cluster_running",
            cluster_id,
            poll_interval,
            max_wait_time,
            multiplier,
            max_wait_time_between_retry,
        )

    def _wait_on_waiter(
        self,
        waiter_name: str,
        cluster_id: str,
        poll_interval: int,
        max_wait_time: int,
        multiplier: int,
        max_wait_time_between_retry: int,
        job_id: str = None,
    ):

        waiter = self.client.get_waiter(waiter_name)
        self.logger.info(f"Got waiter {waiter.name} for cluster {cluster_id}")
        retry_function = Retrying(
            wait=wait_random_exponential(multiplier=multiplier, max=max_wait_time_between_retry),
            retry=retry_if_exception_type(WaiterError),
            before=before_log(retry_logger, logging.INFO),
            after=after_log(retry_logger, logging.INFO),
            before_sleep=before_sleep_log(retry_logger, logging.INFO),
        )
        retry_function(self._wait, waiter, cluster_id, poll_interval, max_wait_time, job_id)

    def _wait(
        self,
        waiter: Waiter,
        cluster_id: str,
        poll_interval: int,
        max_wait_time: int,
        job_id: Optional[str],
    ):

        kwargs = {
            "ClusterId": cluster_id,
            "WaiterConfig": {"Delay": poll_interval, "MaxAttempts": max_wait_time // poll_interval},
        }

        if job_id is not None:
            kwargs["StepId"] = job_id

        try:
            waiter.wait(**kwargs)
        except WaiterError as ex:
            response = ex.last_response
            self.logger.info(f"Last response in WaiterError = {response}")
            # If the error raised by AWS has a code of "ThrottlingException" then we re-raise it
            # for retry. Otherwise we stop retrying.
            if "Error" in response and "Code" in response["Error"]:
                error_code = response["Error"]["Code"]
                if error_code == "ThrottlingException":
                    raise ex
                else:
                    raise EmrClusterFailureError(cluster_id, response["Error"])
            raise EmrClusterFailureError(cluster_id, response)

        self.logger.info(f"Waiter for {cluster_id} has finished waiting.")
