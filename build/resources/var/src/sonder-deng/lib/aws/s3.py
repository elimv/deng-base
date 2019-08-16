import boto3
from aws.aws import Aws


class S3(Aws):
    """ Wrapper for commonly used s3 tasks"""

    def __init__(self, aws_access_key_id=None, aws_secret_access_key=None, aws_default_region=None):
        Aws.__init__(self, aws_access_key_id, aws_secret_access_key, aws_default_region)
        self.client = boto3.client(service_name="s3", region_name=self.aws_default_region,
                                   aws_access_key_id=self.aws_access_key_id,
                                   aws_secret_access_key=self.aws_secret_access_key)

    def ret_list_file_names(self, bucket_name, prefix=""):
        """return file names in bucket matching prefix"""
        paginator = self.client.get_paginator("list_objects")
        page_iterator = paginator.paginate(Bucket=bucket_name, Prefix=prefix)
        bucket_object_list = []
        for page in page_iterator:
            if "Contents" in page:
                for key in page["Contents"]:
                    key_string = key["Key"]
                    bucket_object_list.append(key_string)
        return bucket_object_list

    def ret_list_files(self, bucket_name, prefix=""):
        """return file names, sizes and modified times in bucket matching prefix"""
        paginator = self.client.get_paginator("list_objects")
        page_iterator = paginator.paginate(Bucket=bucket_name, Prefix=prefix)
        bucket_object_list = []
        for page in page_iterator:
            if "Contents" in page:
                for key in page["Contents"]:
                    item = {"key": key["Key"],
                            "modified": key["LastModified"],
                            "size": key["Size"]
                            }
                    bucket_object_list.append(item)
        return bucket_object_list

    def download_file(self, bucket_name, key, download_file):
        """download s3 object to download_file"""
        with open(download_file, 'wb') as f:
            self.client.download_fileobj(bucket_name, key, f)

    def put_object(self, data, bucket_name, object_name):
        """ put data into bucket and object"""
        self.client.put_object(Body=data, Bucket=bucket_name, Key=object_name)

    def delete_object(self, bucket_name, object_name):
        """ put data into bucket and object"""
        self.client.delete_object(Bucket=bucket_name, Key=object_name)

