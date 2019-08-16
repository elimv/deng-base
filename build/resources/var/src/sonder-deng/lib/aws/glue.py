from aws.aws import Aws
import boto3


class Glue(Aws):
    """ Wrapper for commonly used Glue tasks"""

    def __init__(self, aws_access_key_id=None, aws_secret_access_key=None, aws_default_region=None):
        Aws.__init__(self, aws_access_key_id, aws_secret_access_key, aws_default_region)
        self.client = boto3.client(service_name="glue", region_name=self.aws_default_region,
                                   aws_access_key_id=self.aws_access_key_id,
                                   aws_secret_access_key=self.aws_secret_access_key)

    def get_crawler(self, crawler_name):
        """get crawler info"""
        return self.client.get_crawler(Name=crawler_name)

    def get_crawler_state(self, crawler_name):
        """get crawler info"""
        response = self.get_crawler(crawler_name)
        return response['Crawler']['State']

    def start_crawler(self, crawler_name):
        """run crawler"""
        return self.client.start_crawler(Name=crawler_name)

    def ret_crawler_status(self, crawler_name):
        """return last status of crawler run as long as it is not currently running or stopping"""
        response = self.client.get_crawler(Name=crawler_name)
        state = response['Crawler']['State']
        if state == 'READY':
            return response['Crawler']['LastCrawl']['Status']
        else:
            return state

    def get_tables(self, database, expression=''):
        """return list of all tables in database"""
        response = self.client.get_tables(
            DatabaseName=database,
            Expression=expression
        )
        return response['TableList']

    def get_table(self, database, table_name, catalog_id=None):
        """return all metadata about table"""
        if catalog_id:
            return self.client.get_table(CatalogId=catalog_id, DatabaseName=database, Name=table_name)
        else:
            return self.client.get_table(DatabaseName=database, Name=table_name)

    def ret_table_fields(self, database, table_name, catalog_id):
        """return as list of hash columns metadata about table"""
        result = self.get_table(database, table_name, catalog_id)
        return result['Table']['StorageDescriptor']['Columns']

    def create_crawler(self, crawler):
        """create Glue crawler"""
        return self.client.create_crawler(
            Name=crawler['name'],
            Role=crawler['role'],
            DatabaseName=crawler['database'],
            Description=crawler['description'],
            Targets=crawler['targets'],
            SchemaChangePolicy=crawler['schema_change_policy'],
            Configuration=crawler['configuration']
        )

    def delete_crawler(self, crawler):
        """delete Glue crawler"""
        return self.client.delete_crawler(Name=crawler)

