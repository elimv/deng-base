import os, sys, boto3
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))
from base import Base


class Aws:
    """Wrapper for providing credentials for AWS """

    def __init__(self, aws_access_key_id=None, aws_secret_access_key=None, aws_default_region=None):
        self.base = Base("aws")
        self.gv = self.base.config
        self.log = self.base.logger

        if aws_access_key_id is None:
            session = boto3.Session()
            credentials = session.get_credentials()
            credentials = credentials.get_frozen_credentials()
            self.aws_access_key_id = credentials.access_key
            self.aws_secret_access_key = credentials.secret_key
        else:
            self.aws_access_key_id = aws_access_key_id
            self.aws_secret_access_key = aws_secret_access_key

        # print("Temporary1: " + self.aws_access_key_id)
        # print("Temporary2: " + self.aws_secret_access_key)

        if aws_default_region is None:
            self.aws_default_region = self.gv['aws_default_region']
        else:
            self.aws_default_region = aws_default_region

        os.environ['AWS_ACCESS_KEY_ID'] = self.aws_access_key_id
        os.environ['AWS_SECRET_ACCESS_KEY'] = self.aws_secret_access_key
        os.environ['AWS_DEFAULT_REGION'] = self.aws_default_region

    def ret_aws_env_vars(self):
        """return aws environment credentials"""
        export_env_vars = ""
        for key, val in self.gv.iteritems():
            if "aws" in key.lower() and key.lower() not in ['aws_access_key_id', 'aws_secret_access_key', 'aws_default_region']:
                export_env_vars = export_env_vars + "export %s=%s;\n" % (key.upper(), val)
        ### below variables may have been overridden in Class instantiation
        export_env_vars = export_env_vars + "export AWS_ACCESS_KEY_ID=%s;\n" % self.aws_access_key_id
        export_env_vars = export_env_vars + "export SECRET_ACCESS_KEY=%s;\n" % self.aws_secret_access_key
        export_env_vars = export_env_vars + "export AWS_DEFAULT_REGION=%s;\n" % self.aws_default_region
        return export_env_vars




