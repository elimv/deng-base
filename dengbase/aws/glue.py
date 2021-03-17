from botocore.exceptions import ClientError

from dengbase.aws.aws_hook import AwsHook
from dengbase.logger import logger


class Glue(AwsHook):
    """ Wrapper for commonly used Glue tasks"""

    SERVICE_NAME = "glue"

    csv_serialization_lib = "org.apache.hadoop.hive.serde2.OpenCSVSerde"

    def get_crawler(self, crawler_name):
        """get crawler info"""
        try:
            crawler = self.client.get_crawler(Name=crawler_name)
            return crawler
        except Exception as exc:
            logger.warn(f"Could not get crawler! Caught exception {str(exc)}")
            return None

    def get_crawler_state(self, crawler_name):
        """get crawler info"""
        try:
            response = self.get_crawler(crawler_name)
            self.logger.debug(f"Got crawler state for {crawler_name}: {response}")
            return response["Crawler"]["State"]
        except ClientError as e:
            raise ValueError(f"Unable to get crawler state for {crawler_name}") from e

    def start_crawler(self, crawler_name):
        """run crawler"""
        return self.client.start_crawler(Name=crawler_name)

    def ret_crawler_status(self, crawler_name):
        """return last status of crawler run as long as it is not currently running or stopping"""
        response = self.client.get_crawler(Name=crawler_name)
        state = response["Crawler"]["State"]
        if state == "READY":
            return response["Crawler"]["LastCrawl"]["Status"]
        else:
            return state

    def get_tables(self, database, expression=""):
        """return list of all tables in database"""
        response = self.client.get_tables(DatabaseName=database, Expression=expression)
        return response["TableList"]

    def get_table(self, database, table_name, catalog_id=None):
        """return all metadata about table"""
        if catalog_id:
            return self.client.get_table(
                CatalogId=catalog_id, DatabaseName=database, Name=table_name
            )
        else:
            return self.client.get_table(DatabaseName=database, Name=table_name)

    def ret_table_fields(self, database, table_name, catalog_id):
        """return as list of hash columns metadata about table"""
        result = self.get_table(database, table_name, catalog_id)
        return result["Table"]["StorageDescriptor"]["Columns"]

    def create_crawler(self, crawler_config):
        """create Glue crawler"""
        try:
            response = self.client.create_crawler(
                Name=crawler_config["name"],
                Role=crawler_config["role"],
                DatabaseName=crawler_config["database"],
                Description=crawler_config["description"],
                Targets=crawler_config["targets"],
                SchemaChangePolicy=crawler_config["schema_change_policy"],
                Configuration=crawler_config["configuration"],
                TablePrefix=crawler_config["tableprefix"],
            )
            self.logger.info(f'Created crawler {crawler_config["name"]} with response: {response}')
        except ClientError as e:
            if e.response["Error"]["Code"] == "AlreadyExistsException":
                self.logger.warn(
                    f'Crawler {crawler_config["name"]} already exists, skipping creation.'
                )
            else:
                raise ValueError(
                    f'Operation to create crawler {crawler_config["name"]} failed'
                ) from e

    def update_crawler(self, crawler_config):

        try:
            response = self.client.update_crawler(
                Name=crawler_config["name"],
                Role=crawler_config["role"],
                DatabaseName=crawler_config["database"],
                Description=crawler_config["description"],
                Targets=crawler_config["targets"],
                SchemaChangePolicy=crawler_config["schema_change_policy"],
                Configuration=crawler_config["configuration"],
                TablePrefix=crawler_config["tableprefix"],
            )
            self.logger.info(f'Updated crawler {crawler_config["name"]} with response: {response}')
        except ClientError as e:
            raise ValueError(f'Operation to update crawler {crawler_config["name"]} failed.') from e

    def stop_crawler(self, crawler_name):
        try:
            response = self.client.stop_crawler(Name=crawler_name)
            self.logger.info(f"Response for stopping crawler {crawler_name}: {response}")
        except ClientError as e:
            if e.response["Error"]["Code"] == "OperationTimeoutException":
                raise ValueError(f"Operation to stop crawler {crawler_name} timed out") from e
            else:
                self.logger.warn(
                    f"Stopping crawler {crawler_name} encountered an exception: "
                    f'{e.response["Error"]["Code"]}'
                )

    def delete_crawler(self, crawler):
        """delete Glue crawler"""
        return self.client.delete_crawler(Name=crawler)

    def get_table_details(self, dbname, table_name):
        """retrieve table details"""
        response = self.client.get_table(DatabaseName=dbname, Name=table_name)
        for key in ["DatabaseName", "CreateTime", "UpdateTime", "CreatedBy"]:
            try:
                del response["Table"][key]
            except Exception as exc:
                logger.warn(
                    f"Caught exception {str(exc)} when removing table key '{key}'! Skipping it..."
                )
                pass
        return response["Table"]

    def update_table_details_csv(self, table_details, dbname, table_name):
        """update table details in glue catalog"""
        print(table_details)
        table_details["StorageDescriptor"]["SerdeInfo"] = {
            "SerializationLibrary": Glue.csv_serialization_lib,
            "Parameters": {
                "skip.header.line.count": "1",
                "escapeChar": "\\",
                "quoteChar": '"',
                "field.delim": ",",
                "delimiter": ",",
                "separatorChar": ",",
            },
        }
        response = self.client.update_table(DatabaseName=dbname, TableInput=table_details)
        print(response)
        return response
