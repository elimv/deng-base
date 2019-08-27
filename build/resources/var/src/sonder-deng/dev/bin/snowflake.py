#!/usr/bin/env python3
# -*- coding: iso-8859-15 -*-
import os
import sys
import json
sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), '../../lib')))
from base import Base
from util import Util
from sonder_snowflake import SonderSnowflake

util = Util()

print(os.path.basename(__file__))
# conf = Base(config_section=os.path.basename(__file__).replace(".py", ""))
# gv = conf.config
# log = conf.logger

db = SonderSnowflake()

## create table
with open("/var/src/sonder-deng/dev/sql_resources/snowflake_tables.json") as f:
    table_schema = json.load(f)

db.create_table(table_schema)

##
try:
    insert_sql = "insert into test.lib_test_1 values (10001, 'test1', 10.2, '2019-01-01')"
    db.execute(insert_sql)
    test_query = "SELECT * from test.lib_test_1 limit 1;"
    res = db.execute(test_query).fetchone()
    print(res)
finally:
    db.close()
