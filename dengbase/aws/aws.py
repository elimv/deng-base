import boto3
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))
from dengbase.base import BaseHook


class Aws(BaseHook):
    """Wrapper for providing credentials for AWS """

    SERVICE_NAME = "aws"

    def __init__(
        self,
        aws_access_key_id=None,
        aws_secret_access_key=None,
        aws_default_region="us-east-1",
        aws_session_token=None,
        context=None,
    ):
        super().__init__(context=context)

        self.aws_access_key_id = aws_access_key_id
        self.aws_secret_access_key = aws_secret_access_key
        self.aws_session_token = aws_session_token
        self.aws_default_region = aws_default_region

        self._client = None
        self._resource = None

    @property
    def client(self):
        if self._client is None:
            client = self.get_client(client_name=self.SERVICE_NAME)
            self._client = client
        else:
            client = self._client
        return client

    @property
    def resource(self):
        if self._resource is None:
            resource = self.get_resource(resource_name=self.SERVICE_NAME)
            self._resource = resource
        else:
            resource = self._resource
        return resource

    def get_client(self, client_name: str):
        return boto3.client(
            service_name=client_name,
            region_name=self.aws_default_region,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
        )

    def get_resource(self, resource_name: str):
        return boto3.resource(
            service_name=resource_name,
            region_name=self.aws_default_region,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
        )

    def ret_aws_env_vars(self):
        """return aws environment credentials"""
        export_env_vars = ""

        ### below variables may have been overridden in Class instantiation
        export_env_vars = (
            export_env_vars + "export AWS_ACCESS_KEY_ID=%s;\n" % self.aws_access_key_id
        )
        export_env_vars = (
            export_env_vars + "export SECRET_ACCESS_KEY=%s;\n" % self.aws_secret_access_key
        )
        export_env_vars = (
            export_env_vars + "export AWS_DEFAULT_REGION=%s;\n" % self.aws_default_region
        )
        export_env_vars = (
            export_env_vars + "export AWS_SESSION_TOKEN=%s;\n" % self.aws_session_token
        )
        return export_env_vars
