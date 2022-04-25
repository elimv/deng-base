import re
import time
from functools import wraps
from typing import Callable, Dict, List

from dengbase.aws.glue import Glue
from dengbase.util import Util


def find_closing_bracket(string_to_parse: str, closing_count: int = 0) -> int:
    """
    Finds the closing bracket in a string that matches the opening bracket. When a string
    is passed to this function, it could already have its opening bracket stripped. This happens
    when we need to parse something like array<struct<key:string, struct<id:string>>> and we
    strip the array<struct from the string.
    @param string_to_parse: The string to parse for closing bracket
    @param closing_count: The number of opening brackets that have been stripped
    @return: the index of where the closing bracket is in the original string.
    """

    count = 0
    for ind, character in enumerate(string_to_parse):
        if character == "<":
            count += 1
        elif character == ">":
            count -= 1
            if count == closing_count:
                break
    return ind


def smart_parse_type(
    func_name: Callable[["GlueCrawler", str, str, Dict[str, Dict[str, str]]], str]
):
    @wraps(func_name)
    def _impl(self, name: str, string_to_parse: str, ret: Dict[str, Dict[str, str]]) -> str:
        """
        This decorator function strips any complex structure from the string_to_parse parameter,
        and decorates the name parameter in the following ways:
        1. If the string starts with "struct" (which indicates the name this refers , it attaches
            ":" to the name to indicate this name refers to a struct
        2. If the string starts with "array<struct", it attaches the "->" to indicate that this is
            an array.
        3. Otherwise, send the string to parse_json_schema to parse.

        @param self:  Provide a reference to the object to call parse_json_schema
        @param name:  Name of the data
        @param string_to_parse: string to parse for data name and type
        @param ret: A dictionary that keeps the parsed column:type pair.
        @return: The remaining string to parse
        """

        ret_str = ""

        decorated_name = ""
        if string_to_parse.startswith("struct"):
            # last_closing_bracket = string_to_parse.rfind(">")
            last_closing_bracket = find_closing_bracket(string_to_parse)
            decorated_name = f"{name}:" if len(name) > 0 else ""
            func_name(
                self,
                decorated_name,
                string_to_parse[(len("struct") + 1) : last_closing_bracket],
                ret,
            )
            comma_index = string_to_parse.find(",", last_closing_bracket)
            if comma_index != -1:
                ret_str = string_to_parse[comma_index + 1 :]
        # elif string_to_parse.startswith("array<struct"):
        elif string_to_parse.startswith("array<struct"):
            # last_closing_bracket = string_to_parse.rfind(">>")
            last_closing_bracket = find_closing_bracket(string_to_parse, 1)
            decorated_name = f"{name}->" if len(name) > 0 else ""
            func_name(
                self,
                decorated_name,
                string_to_parse[len("array<struct") + 1 : last_closing_bracket],
                ret,
            )
            comma_index = string_to_parse.find(",", last_closing_bracket)
            if comma_index != -1:
                ret_str = string_to_parse[comma_index + 1 :]
        else:
            ret_str = func_name(self, name, string_to_parse, ret)

        return ret_str

    return _impl


class GlueCrawler:
    """Wrapper class that contains Glue crawling operations """

    # in seconds
    TIME_OUT = 1200
    SLEEP = 30

    def __init__(self, table_name: str, crawler_config: Dict[str, str]):

        self.glue = Glue()
        self.crawler_config = crawler_config
        self.crawler_name = crawler_config["name"]
        self.logger = Util.get_logger("GlueCrawler")
        self.table_name = self._derive_table_name_from_uri()

    def _derive_table_name_from_uri(self):
        uri = self.crawler_config["targets"]["S3Targets"][0]["Path"]
        parts = uri.split("/")
        table_name = parts[-1] if parts[-1] else parts[-2]
        self.logger.info(
            f"Glue crawler derived the table name for the crawler is {table_name} " f"from uri"
        )

        return table_name

    def _create_glue_crawler(self) -> None:

        # check if crawler alreay exists:
        crawler = self.glue.get_crawler(self.crawler_name)

        if crawler:
            self.logger.info(
                f"Crawler {self.crawler_name} exists, state = {crawler['Crawler']['State']}"
            )

            # Wait for crawler to be in READY state if it's not ready
            self.wait_for_crawler_ready_state(self.crawler_name, self.TIME_OUT)

            self.glue.update_crawler(self.crawler_config)
        else:
            # create new glue crawler
            self.glue.create_crawler(self.crawler_config)

    def wait_for_crawler_ready_state(self, crawler_name: str, timeout: int) -> None:
        total_secs_elapsed = 0
        current_state = self.glue.get_crawler_state(crawler_name).upper()
        while current_state != "READY" and total_secs_elapsed < timeout:
            self.logger.info(
                f"Crawler {crawler_name} current state is {current_state}, "
                f"wait {self.SLEEP} seconds"
            )
            time.sleep(self.SLEEP)
            total_secs_elapsed = total_secs_elapsed + self.SLEEP
            current_state = self.glue.get_crawler_state(crawler_name).upper()

        if self.glue.get_crawler_state(crawler_name).upper() != "READY":
            raise ValueError(
                f"Glue crawler {crawler_name} not in READY state after {self.TIME_OUT} "
                f"seconds have elapsed."
            )

    def _glue_crawl(self) -> None:
        """ glue crawl s3 """
        # ensure crawler is ready
        self.wait_for_crawler_ready_state(self.crawler_name, self.TIME_OUT)

        # start glue crawler
        self.glue.start_crawler(self.crawler_name)

        # wait for it to finish
        self.wait_for_crawler_ready_state(self.crawler_name, self.TIME_OUT)

    def start_crawl(self) -> None:
        """ main entry point for glue crawl operations """

        self._create_glue_crawler()

        self.logger.info("Started crawling ... ")
        # start glue crawler
        self._glue_crawl()
        self.logger.info("Done crawling ... ")

    def get_crawl_results(self) -> List[Dict[str, str]]:

        if "tableprefix" in self.crawler_config and self.crawler_config["tableprefix"] != "":
            table_name = f"{self.crawler_config['tableprefix']}{self.table_name}"
        else:
            table_name = self.table_name

        table_details = self.glue.get_table_details(self.crawler_config["database"], table_name)
        cols_meta = table_details["StorageDescriptor"]["Columns"]

        return cols_meta

    @smart_parse_type
    def parse_json_schema(
        self, name: str, string_to_parse: str, ret: Dict[str, Dict[str, str]]
    ) -> str:
        """
        This method parses complex output string from aws glue's json classifier. The classifier
        outputs a nested json struture like this:
        struct<id:bigint,name:string,display_name:string,company:struct<id:bigint,name:string>,
        param_company_id:bigint>

        Due to the nested nature of some of these strings, parsing is done recursively. Concretely,
        it attemps to parse the name first (e.g. id, name display_name as in the above example), and
        recusvely parses the type. If the type itself is a complex one (e.g. array, struct), then
        this function is called again with the complex type. If the type is a simple one ( e.g. int,
        string), then the base case is met and it continues to parse the next item, until the string
        to parse becomes empty.

        As it parses the name of the data, it replaces all white spaces to double underscore "__"


        @param name: Name of the data item.
        @param string_to_parse: the string to parse for either type or a complete structure
        @param ret: A dictionary that keeps the parsed column:type pair.
        @return: the remaining string to parse, if any
        """

        while len(string_to_parse):
            colon_index = string_to_parse.find(":")
            comma_index = string_to_parse.find(",")
            if colon_index == -1 and comma_index == -1:
                data_type = string_to_parse
                cleaned_name = re.sub(r"\W+", "__", name)
                # if data_type == "array<string>":
                if data_type.startswith("array<"):
                    data_type = "variant"

                ret[name] = {"column_name": cleaned_name, "type": data_type}

                string_to_parse = ""
            elif colon_index < comma_index or comma_index == -1:
                data_name = string_to_parse[:colon_index]
                data_type = string_to_parse[colon_index + 1 :]
                string_to_parse = self.parse_json_schema(f"{name}{data_name}", data_type, ret)
            else:
                data_type = string_to_parse[:comma_index]
                # if data_type == "array<string>":
                if data_type.startswith("array<"):
                    data_type = "variant"

                cleaned_name = re.sub(r"\W+", "__", name)
                ret[name] = {"column_name": cleaned_name, "type": data_type}

                return string_to_parse[comma_index + 1 :]

        return string_to_parse
