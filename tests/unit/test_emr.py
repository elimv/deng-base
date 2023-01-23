import pathlib
import pytest
from botocore.waiter import WaiterError
from pathlib import Path
from unittest import TestCase, mock
from unittest.mock import patch

from dengbase.aws.emr.cluster_config import ClusterConfig, InstanceGroupConfig
from dengbase.aws.emr.emr import Emr, EmrClusterFailureError, RetryParameters
from dengbase.aws.emr.pyspark_jobspec_config import PySparkJobSpec
from dengbase.aws.emr.pyspark_step_arguments import PySparkStepArguments

abs_file_path = pathlib.Path(__file__).parent.absolute()
retry_param = RetryParameters(10, 60, 1, 2)


@pytest.fixture
def instance_group_config():
    return InstanceGroupConfig.instance_from_config_file(
        str(abs_file_path / Path("resources/emr_config_data/instance_group_config.json"))
    )


@pytest.fixture
def cluster_config():
    return ClusterConfig.instance_from_config_file(
        str(abs_file_path / Path("resources/emr_config_data/cluster_config.json"))
    )


@pytest.fixture
def pyspark_job_arguments_config_no_args():
    return PySparkStepArguments.instance_from_config_file(
        str(
            abs_file_path
            / Path("resources/emr_config_data/pyspark_job_arguments_no_script_path.json")
        )
    )


@pytest.fixture
def pyspark_job_arguments_config():
    return PySparkStepArguments.instance_from_config_file(
        str(abs_file_path / Path("resources/emr_config_data/pyspark_job_arguments.json"))
    )


@pytest.fixture
def pyspark_job_spec():
    return PySparkJobSpec.instance_from_config_file(
        str(abs_file_path / Path("resources/emr_config_data/pyspark_job_spec.json"))
    )


class TestInstanceGroupConfig:
    def test_instance_group_config_creation_default(self):
        igc = InstanceGroupConfig()
        assert igc.to_aws()["Market"] == "SPOT"

    def test_instance_group_config_creation_from_config_file(self, instance_group_config):
        assert instance_group_config.to_aws()["Market"] == "SPOT"
        assert instance_group_config.to_aws()["InstanceType"] == "r5.4xlarge"

    def test_instance_creation_from_existing_config(self, instance_group_config):
        clone = InstanceGroupConfig.instance_from_another(instance_group_config)
        assert clone.to_aws()["Market"] == "SPOT"
        assert clone.to_aws()["InstanceType"] == "r5.4xlarge"
        assert hex(id(instance_group_config._conf)) != hex(id(clone._conf))

        instance_group_config.set_instance_type("r5.2xlarge")
        assert clone.to_aws()["InstanceType"] == "r5.4xlarge"

    def test_set_instance_count(self, instance_group_config):
        instance_group_config.set_instance_count(3)
        assert instance_group_config.to_aws()["InstanceCount"] == 3
        assert instance_group_config.to_aws()["Name"] == "TASK__3__r5.4xlarge"

    def test_set_invalid_instance_count(self, instance_group_config):
        with pytest.raises(ValueError) as exception_info:
            instance_group_config.set_instance_count(51)

        assert "Instance count should be between 1 and 50, inclusive" == str(exception_info.value)

    def test_set_instance_type(self, instance_group_config):
        instance_group_config.set_instance_type("r5.2xlarge")
        assert instance_group_config.to_aws()["Name"] == "TASK__1__r5.2xlarge"

    def test_set_instance_role(self, instance_group_config):
        instance_group_config.set_instance_role("core")
        assert instance_group_config.to_aws()["InstanceRole"] == "CORE"
        assert instance_group_config.to_aws()["Name"] == "CORE__1__r5.4xlarge"

    def test_set_invalid_instance_role(self, instance_group_config):
        with pytest.raises(ValueError) as exception_info:
            instance_group_config.set_instance_role("runner")

        assert "EMR instance role has to be one of MASTER, CORE, or TASK" == str(
            exception_info.value
        )

    def test_set_availability_type(self, instance_group_config):
        instance_group_config.set_instance_availability_type("on_demand")
        assert instance_group_config.to_aws()["Market"] == "ON_DEMAND"

    def test_set_invalid_availability_type(self, instance_group_config):
        with pytest.raises(ValueError) as exception_info:
            instance_group_config.set_instance_availability_type("cow_bell")

        assert "EMR instance availability has to be either SPOT or ON_DEMAND" == str(
            exception_info.value
        )


class TestClusterConfig:
    def test_cluster_config_creation_default(self):
        cluster_config = ClusterConfig()
        assert cluster_config.to_aws()["InstanceGroups"][0]["Name"] == "MASTER__1__m5.xlarge"

    def test_cluster_config_creation_from_file(self, cluster_config):
        assert cluster_config.to_aws()["KeepJobFlowAliveWhenNoSteps"]

    def test_cluster_config_copy_creation(self, cluster_config):
        clone_cluster_config = ClusterConfig.instance_from_another(cluster_config)

        assert hex(id(cluster_config._conf)) != hex(id(clone_cluster_config._conf))

    def test_set_conf(self):

        igc = InstanceGroupConfig()
        cluster_config = ClusterConfig()
        # shortcut for testing only
        igc._conf["InstanceRole"] = "invalid"
        with pytest.raises(ValueError) as exception:
            cluster_config.set_instance_group_conf(igc)

        assert "Must use master, core or task as name for the instance role" == str(exception.value)

        igc.set_instance_role("task")
        cluster_config.set_instance_group_conf(igc)


class TestSparkJobArguments:
    def test_default_spark_job_arguments_creation(self):
        job_args = PySparkStepArguments()
        job_args.set_pyspark_script("s3://path/to/script")
        assert job_args.to_aws()[0] == "spark-submit"
        assert job_args.to_aws()[1] == "--deploy-mode"
        assert job_args.to_aws()[2] == "cluster"
        assert job_args.to_aws()[3] == "--master"
        assert job_args.to_aws()[4] == "yarn"
        assert job_args.to_aws()[5] == "--conf"
        assert job_args.to_aws()[6] == "spark.driver.core=4"

    def test_spark_job_arguments_creation_from_file_no_args(
        self, pyspark_job_arguments_config_no_args
    ):

        with pytest.raises(ValueError) as exception:
            pyspark_job_arguments_config_no_args.to_aws()

        assert "PySparkStepArguments must contain path to the pyspark script" == str(
            exception.value
        )

    def test_spark_job_arguments_creation_from_file(self, pyspark_job_arguments_config):

        assert pyspark_job_arguments_config.to_aws()[0] == "spark-submit"
        assert (
            pyspark_job_arguments_config.to_aws()[6]
            == "s3://price-modeling/venv/demand_ml.tar.gz#environment"
        )
        assert pyspark_job_arguments_config.to_aws()[-1] == "s3://path/to/script"

    def test_spark_job_arguments_copy_creation(self, pyspark_job_arguments_config):

        clone_config = PySparkStepArguments.instance_from_another(pyspark_job_arguments_config)
        assert hex(id(clone_config._conf)) != hex(id(pyspark_job_arguments_config._conf))

    def test_set_deploy_mode(self):
        jobs_args = PySparkStepArguments()
        with pytest.raises(ValueError) as exception:
            jobs_args.set_deploy_mode("invalid")

        assert "Deploy mode must be either cluster or client" == str(exception.value)

        jobs_args.set_deploy_mode("client").set_pyspark_script("s3://path/to/script")
        assert jobs_args.to_aws()[2] == "client"

    def test_set_spark_conf(self):
        jobs_args = PySparkStepArguments()

        jobs_args.set_spark_conf("spark.executor.core", 4).set_pyspark_script("s3://path/to/script")
        assert jobs_args.to_aws()[10] == "spark.executor.core=4"

    def test_set_driver_executor_core_mem(self):
        jobs_args = (
            PySparkStepArguments()
            .set_driver_memory("20g")
            .set_driver_core(5)
            .set_executor_cores(5)
            .set_executor_memory("20g")
            .set_pyspark_script("s3://path/to/script")
        )

        assert jobs_args._conf["conf"]["spark.driver.core"] == 5
        assert jobs_args._conf["conf"]["spark.executor.core"] == 5
        assert jobs_args._conf["conf"]["spark.driver.memory"] == "20g"
        assert jobs_args._conf["conf"]["spark.executor.memory"] == "20g"

    def test_set_spark_arguments(self):
        args = ["arg1", "arg2", "arg3"]
        jobs_args = (
            PySparkStepArguments().set_pyspark_script("S3://path/to/script").set_spark_args(args)
        )
        args[0] = ["arg10"]

        assert jobs_args.to_aws()[-1] == "arg3"
        assert jobs_args.to_aws()[-2] == "arg2"
        assert jobs_args.to_aws()[-3] == "arg1"

    def test_set_pyspark_script(self):
        args = ["arg1", "arg2", "arg3"]
        jobs_args = (
            PySparkStepArguments().set_spark_args(args).set_pyspark_script("S3://path/to/script")
        )
        args[0] = ["arg10"]

        assert jobs_args.to_aws()[-1] == "arg3"
        assert jobs_args.to_aws()[-2] == "arg2"
        assert jobs_args.to_aws()[-3] == "arg1"

    def test_set_step_arguments(self):
        jobs_args = PySparkStepArguments()
        args = {
            "command": "spark-submit",
            "deploy-mode": "cluster",
            "master": "yarn",
            "packages": "package_1",
            "conf": {
                "spark.driver.core": 4,
                "spark.driver.memory": "25g",
                "spark.executor.core": 4,
                "spark.executor.memory": "25g",
                "spark.executor.memoryOverhead": "2g",
            },
            "archives": "s3://path/to/archive",
            "pyspark_path": "s3://path/to/script",
        }
        jobs_args.set_step_arguments(args)
        args["deploy-mode"] = "client"

        assert jobs_args.to_aws()[1] == "--deploy-mode"
        assert jobs_args.to_aws()[2] == "cluster"
        assert jobs_args.to_aws()[3] == "--master"
        assert jobs_args.to_aws()[4] == "yarn"
        assert jobs_args.to_aws()[5] == "--archives"
        assert jobs_args.to_aws()[6] == "s3://path/to/archive"
        assert jobs_args.to_aws()[7] == "--packages"
        assert jobs_args.to_aws()[8] == "package_1"
        assert jobs_args.to_aws()[-1] == "s3://path/to/script"


class TestPySparkJobSpec:
    def test_pysparkjob_spec_copy_creatipon(self, pyspark_job_spec):

        clone_config = PySparkJobSpec.instance_from_another(pyspark_job_spec)
        assert hex(id(clone_config._conf)) != hex(id(pyspark_job_spec._conf))

    def test_pysparkjob_spec_creation_from_file(self, pyspark_job_spec):
        assert pyspark_job_spec.to_aws()["HadoopJarStep"]["Args"][0] == "spark-submit"
        assert (
            pyspark_job_spec.to_aws()["HadoopJarStep"]["Args"][-1]
            == "demand_forecast/training/hyper_param_tuning/newyorkcity/716/2"
        )

    def test_spark_job_arguments_creation_no_args(self):

        config = PySparkJobSpec()

        with pytest.raises(ValueError) as exception:
            config.to_aws()

        assert "PySparkStepArguments must contain path to the pyspark script" == str(
            exception.value
        )

    def test_set_spark_conf_and_script_and_args_and_archives(self):
        job_step = PySparkStepArguments().set_pyspark_script("path/to/script")
        job_spec = PySparkJobSpec().set_pyspark_job_step(job_step)

        job_spec.set_spark_conf("spark.conf.dummy", 10)
        job_spec.set_spark_args(["args1", "args2", "args3"])
        job_spec.set_pyspark_script("new_path_to_script")
        job_spec.set_spark_archives("path/to/archives")

        assert job_spec.to_aws()["HadoopJarStep"]["Args"][-1] == "args3"
        assert job_spec.to_aws()["HadoopJarStep"]["Args"][-2] == "args2"
        assert job_spec.to_aws()["HadoopJarStep"]["Args"][-3] == "args1"
        assert job_spec.to_aws()["HadoopJarStep"]["Args"][-4] == "new_path_to_script"
        assert job_spec.to_aws()["HadoopJarStep"]["Args"][-5] == "spark.conf.dummy=10"
        assert job_spec.to_aws()["HadoopJarStep"]["Args"][6] == "path/to/archives"


class TestEmr(TestCase):
    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_start_cluster_with_no_steps(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        emr = Emr()
        args = {
            "Name": "sample",
            "LogUri": "log_uri",
            "Instances": ClusterConfig().to_aws(),
            "Applications": emr.applications,
            "ServiceRole": emr.service_role,
            "JobFlowRole": emr.job_flow_role,
            "ReleaseLabel": emr.release_label,
            "Configurations": emr.configurations,
        }
        _, _ = emr.start_cluster("sample", "log_uri", ClusterConfig())
        mock_emr.run_job_flow.assert_called_once_with(**args)

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_start_cluster_with_steps(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        job_step = PySparkStepArguments().set_pyspark_script("path/to/script")
        job_spec = PySparkJobSpec().set_pyspark_job_step(job_step)

        steps = [job_spec]
        steps_config = [step.to_aws() for step in steps]
        emr = Emr()

        args = {
            "Name": "sample",
            "LogUri": "log_uri",
            "Instances": ClusterConfig().to_aws(),
            "Applications": emr.applications,
            "ServiceRole": emr.service_role,
            "JobFlowRole": emr.job_flow_role,
            "ReleaseLabel": emr.release_label,
            "Configurations": emr.configurations,
            "Steps": steps_config,
        }

        _, _ = emr.start_cluster("sample", "log_uri", ClusterConfig(), steps)

        mock_emr.run_job_flow.assert_called_once_with(**args)

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_submit_spark_job_to_cluster(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr

        job_step = PySparkStepArguments().set_pyspark_script("path/to/script")
        job_spec = PySparkJobSpec().set_pyspark_job_step(job_step)

        Emr().submit_spark_job_to_cluster("j-12345", [job_spec])
        mock_emr.add_job_flow_steps.assert_called_once()

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_describe_cluster(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        Emr().describe_cluster("j-12345")
        mock_emr.describe_cluster.assert_called_once()

        with pytest.raises(ValueError) as exception:
            Emr().describe_cluster("")

        assert "Parameter cluster_id cannot be an empty string" == str(exception.value)

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_is_cluster_running(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        mock_emr.describe_cluster.return_value = {"Cluster": {"Status": {"State": "RUNNING"}}}
        ret = Emr().is_cluster_running("j-12345")
        assert ret

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_is_cluster_waiting(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        mock_emr.describe_cluster.return_value = {"Cluster": {"Status": {"State": "WAITING"}}}
        ret = Emr().is_cluster_waiting("j-12345")
        assert ret

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_is_cluster_terminated(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        mock_emr.describe_cluster.return_value = {"Cluster": {"Status": {"State": "TERMINATED"}}}
        ret = Emr().is_cluster_terminated("j-12345")
        assert ret

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_wait_for_job_to_finish(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_waiter = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        mock_emr.get_waiter.return_value = mock_waiter
        Emr().wait_for_job_to_finish("j-12345", "s-12345")
        mock_waiter.wait.assert_called_once()

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    def test_stop_cluster(self, mock_client_type):
        mock_emr = mock.MagicMock()
        mock_client_type.return_value = mock_emr
        Emr().stop_cluster(["sample"])
        mock_emr.terminate_job_flows.assert_called_once()

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    @patch("dengbase.aws.emr.emr.Waiter.wait")
    def test_wait_for_cluster_to_terminate_in_case_of_throttling_exception(
        self, wait_func, mock_client_type
    ):
        mock_emr_client = mock.MagicMock()
        mock_waiter = mock.MagicMock()
        mock_client_type.return_value = mock_emr_client
        mock_emr_client.get_waiter.return_value = mock_waiter
        mock_waiter.wait = wait_func
        wait_func.side_effect = [
            WaiterError(
                name="test waiter",
                reason="Rate exceeded",
                last_response={
                    "Error": {"Message": "Rate exceeded", "Code": "ThrottlingException"},
                    "ResponseMetadata": {},
                },
            ),
            0,
        ]

        Emr().wait_for_cluster_to_terminate("j-12345", retry_param)
        assert wait_func.call_count == 2

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    @patch("dengbase.aws.emr.emr.Waiter.wait")
    def test_wait_for_cluster_to_terminate_in_case_of_non_throttling_exception(
        self, wait_func, mock_client_type
    ):
        mock_emr_client = mock.MagicMock()
        mock_waiter = mock.MagicMock()
        mock_client_type.return_value = mock_emr_client
        mock_emr_client.get_waiter.return_value = mock_waiter
        mock_waiter.wait = wait_func
        wait_func.side_effect = [
            WaiterError(
                name="test waiter",
                reason="Waiter encountered a terminal failure state",
                last_response={
                    "Error": {"Message": "Some error occurred", "Code": "SomeException"},
                    "ResponseMetadata": {},
                },
            ),
            0,
        ]

        with pytest.raises(EmrClusterFailureError) as err_info:
            Emr().wait_for_cluster_to_terminate("j-12345", retry_param)

        assert (
            str(err_info.value) == "An error occurred while waiting on EMR cluster [j-12345]: "
            "{'Message': 'Some error occurred', 'Code': 'SomeException'}"
        )

        wait_func.assert_called_once()

    @patch("dengbase.aws.emr.emr.Emr.get_client_type")
    @patch("dengbase.aws.emr.emr.Waiter.wait")
    def test_wait_for_cluster_to_terminate_in_case_of_invalid_exception(
        self, wait_func, mock_client_type
    ):
        mock_emr_client = mock.MagicMock()
        mock_waiter = mock.MagicMock()
        mock_client_type.return_value = mock_emr_client
        mock_emr_client.get_waiter.return_value = mock_waiter
        mock_waiter.wait = wait_func
        wait_func.side_effect = [
            WaiterError(
                name="test waiter",
                reason="Waiter encountered a terminal failure state",
                last_response={
                    "Invalid": "Unexpected response key",
                    "ResponseMetadata": {},
                },
            ),
            0,
        ]

        with pytest.raises(EmrClusterFailureError) as err_info:
            Emr().wait_for_cluster_to_terminate("j-12345", retry_param)

        assert (
            str(err_info.value) == "An error occurred while waiting on EMR cluster [j-12345]: "
            "{'Invalid': 'Unexpected response key', "
            "'ResponseMetadata': {}}"
        )

        wait_func.assert_called_once()
