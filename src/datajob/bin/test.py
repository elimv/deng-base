#!/usr/bin/env python3
# -*- coding: iso-8859-15 -*-
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../lib')))
from base import Base
from util import Util
from sonder_snowflake import SonderSnowflake

util = Util()

print(os.path.basename(__file__))
conf = Base(config_section=os.path.basename(__file__))
gv = conf.config
log = conf.logger

db = SonderSnowflake()
cs = db.ctx.cursor()
try:
    cs.execute("SELECT current_version()")
    one_row = cs.fetchone()
    print(one_row[0])
finally:
    cs.close()
db.ctx.close()

# from secrets_manager import SecretsManager
#
# sm = SecretsManager()
# rds = sm.get_secret('prod/Snowflake/passphrase/etl_job')
# print(rds)
