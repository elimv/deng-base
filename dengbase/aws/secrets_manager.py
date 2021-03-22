import base64
from botocore.exceptions import ClientError

from dengbase.aws.aws import Aws


class SecretsManager(Aws):
    """ Wrapper for commonly used Secrets Manager tasks"""

    SERVICE_NAME = "secretsmanager"

    def get_secret(self, secret_name):
        """ call AWS SM and return secret"""
        try:
            get_secret_value_response = self.client.get_secret_value(SecretId=secret_name)
        except ClientError as e:
            raise e
        else:
            # Decrypts secret using the associated KMS CMK.
            # Depending on whether the secret is a string or binary,
            # one of these fields will be populated.
            if "SecretString" in get_secret_value_response:
                secret = get_secret_value_response["SecretString"]
            else:
                secret = base64.b64decode(get_secret_value_response["SecretBinary"])
            return secret
