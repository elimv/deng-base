import boto3
import re
import os
from dengbase.aws.aws import Aws
from itertools import groupby


class S3(Aws):
    """ Wrapper for commonly used s3 tasks"""
    def __init__(self,
                 aws_access_key_id=None,
                 aws_secret_access_key=None,
                 aws_default_region=None):
        Aws.__init__(self, aws_access_key_id, aws_secret_access_key,
                     aws_default_region)
        self.client = boto3.client(
            service_name="s3",
            region_name=self.aws_default_region,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key)
        self.resource = boto3.resource(
            service_name="s3",
            region_name=self.aws_default_region,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key)

    def get_key(self, bucket_name, key_name):
        obj = self.resource.Object(bucket_name, key_name)
        obj.load()
        return obj

    def read_key(self, bucket_name, key_name):
        obj = self.get_key(key_name, bucket_name)
        return obj.get()['Body'].read().decode('utf-8')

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
                    item = {
                        "key": key["Key"],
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

    def upload_file(self, bucket_name, object_name, upload_file):
        self.resource.Bucket(bucket_name).upload_file(upload_file, object_name)

    @staticmethod
    def is_valid_s3_path(s3_path):
        if re.match(r'^s3://([^/]+)/?(.*?([^/]+)/?)?$', s3_path):
            return True
        else:
            return False

    @staticmethod
    def ret_s3_bucket_and_folder(s3_path):
        """ break s3 path into bucket, folder and the last folder or filename"""
        if S3.is_valid_s3_path(s3_path):
            m = re.match(r'^s3://([^/]+)/?(.*?([^/]+)/?)?$', s3_path)
            bucket = m.group(1)
            #print(m.group(1))
        else:
            return None, None, None
        try:
            key = m.group(2)
            folders = key.split('/')
            if folders[len(folders) - 1] == '':
                # last character in path is a '/', grab the name before that
                tail = folders[len(folders) - 2]
            else:
                tail = folders[len(folders) - 1]
        except:
            # case here is no key only bucket, e.g. s3://bucket
            key = ''
            tail = bucket
        # print(m.group(1) + '\t' + key + '\t' + end_name)
        return bucket, key, tail


    def copy_object(self, old_object_key, new_object_key, bucket_name):
        copy_source = {
            'Bucket': bucket_name,
            'Key': old_object_key
        }
        self.resource.meta.client.copy(copy_source, bucket_name, new_object_key)


    def move_objects(self,
                     from_path,
                     to_path,
                     add_full_path=True,
                     add_prefix=None):
        """move s3 files from from_path to to_path"""
        (from_bucket, from_key,
         from_end) = self.ret_s3_bucket_and_folder(from_path)
        (to_bucket, to_key, dummy) = self.ret_s3_bucket_and_folder(to_path)
        src = self.resource.Bucket(from_bucket)
        for obj in src.objects.all():
            if add_prefix:
                new_key = add_prefix + '/' + obj.key
            else:
                new_key = obj.key

            if add_full_path:
                to_final_key = to_key + '/' + new_key
            else:
                to_final_key = to_key + '/' + os.path.basename(new_key)
            # remove duplicate consecutive '/'
            to_final_key = ''.join('/' if a == '/' else ''.join(b)
                                   for a, b in groupby(to_final_key))
            if to_final_key[0] == '/':
                to_final_key = to_final_key[1:]
            # print(to_bucket + '/' + to_final_key)
            self.resource.Object(
                to_bucket,
                to_final_key).copy_from(CopySource=from_bucket + '/' + obj.key)
            self.resource.Object(from_bucket, obj.key).delete()
