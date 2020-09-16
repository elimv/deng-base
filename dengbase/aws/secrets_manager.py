from dengbase.aws.aws import Aws
import boto3
import base64
from botocore.exceptions import ClientError


class SecretsManager(Aws):
    """ Wrapper for commonly used Secrets Manager tasks"""
    def __init__(self,
                 aws_access_key_id=None,
                 aws_secret_access_key=None,
                 aws_default_region=None,
                 aws_session_token=None):
        Aws.__init__(self, aws_access_key_id, aws_secret_access_key,
                     aws_default_region)
        self.client = boto3.client(
            service_name="secretsmanager",
            region_name=self.aws_default_region,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            aws_session_token=self.aws_session_token)

    def get_secret(self, secret_name):
        """ call AWS SM and return secret"""
        try:
            get_secret_value_response = self.client.get_secret_value(
                SecretId=secret_name)
        except ClientError as e:
            raise e
        else:
            # Decrypts secret using the associated KMS CMK.
            # Depending on whether the secret is a string or binary, one of these fields will be populated.
            if 'SecretString' in get_secret_value_response:
                secret = get_secret_value_response['SecretString']
            else:
                secret = base64.b64decode(
                    get_secret_value_response['SecretBinary'])
            return secret
