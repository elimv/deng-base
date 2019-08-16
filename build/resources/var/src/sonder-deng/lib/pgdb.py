#!/usr/bin/env python3
import os, subprocess, re, csv
from base import Base
from collections import OrderedDict


class Pgdb:
    """Base class for Interfacing with Postgresql DB"""

    def __init__(self, src_env_file=None, dbhost=None, dbport=None, dbname=None, dbuser=None, dbpass=None):
        self.base = Base("pgdb")
        self.gv = self.base.config
        self.log = self.base.logger
        if src_env_file is None:
            self.src_env_file = self.gv['src_env_file']
        else:
            self.src_env_file = src_env_file
        self.dbid = "<set_when_set_db_config_is_called>"
        self.dbhost = dbhost
        self.dbport = dbport
        self.dbname = dbname
        self.dbuser = dbuser
        self.dbpass = dbpass
        self.edh_copy_iam_role = self.gv['edh_copy_iam_role']
        if dbhost is not None and dbport is not None and dbname is not None and dbuser is not None and dbpass is not None:
            self.psql = self.gv['psql'].replace("{{DBHOST}}", self.dbhost).replace("{{DBPORT}}", self.dbport).replace(
                "{{DBNAME}}", self.dbname).replace("{{DBUSER}}", self.dbuser).replace("{{DBPASS}}", self.dbpass)

    def ret_default_dbname(self, dbid):
        """return default database given dbid"""
        return self.gv[dbid.lower() + '_db_name']

    def set_db_config(self, dbid="RO", dbname=None):
        """set configuration"""
        self.dbid = dbid
        self.dbhost = self.gv[dbid.lower() + '_db_host']
        self.dbport = self.gv[dbid.lower() + '_db_port']
        if dbname:
            self.dbname = dbname
        else:
            self.dbname = self.gv[dbid.lower() + '_db_name']
        self.dbuser = self.gv[dbid.lower() + '_db_username']
        encrypted_password_file = "/etc/sonder/%s_db_userpass.enc" % dbid.lower()
        self.dbpass = self.base.decrypt(os.popen('cat ' + encrypted_password_file).read().strip(),
                                        self.gv[dbid.lower() + '_db_userpass'])
        self.psql = self.gv['psql'].replace("{{DBHOST}}", self.dbhost).replace("{{DBPORT}}", self.dbport).replace(
            "{{DBNAME}}", self.dbname).replace("{{DBUSER}}", self.dbuser).replace("{{DBPASS}}", self.dbpass)
        self.base.log(__file__, "User is %s. DB is %s@%s" % (self.dbuser, dbname, self.dbhost.split(".")[0]))

    def output_to_csv(self, sql, output_file, quote_mode="QUOTE_MINIMAL"):
        """output sql query results to csv"""
        m = re.search(r'(.*);$', sql, re.M | re.S)
        if m:
            sql = m.group(1)
        rows = self.ret_query(sql)
        if len(rows) == 0:
            ### touch empty file and return
            os.system("touch " + output_file)
            return
        with open(output_file, "w+") as f:
            ### output header
            header = ""
            for key, value in rows[0].iteritems():
                header = header + "," + key
            f.write(header[1:] + "\n")
            if quote_mode == "QUOTE_ALL":
                quoting = csv.QUOTE_ALL
            elif quote_mode == "QUOTE_MINIMAL":
                quoting = csv.QUOTE_MINIMAL
            elif quote_mode == "QUOTE_NONNUMERIC":
                quoting = csv.QUOTE_NONNUMERIC
            else:
                quoting = csv.QUOTE_NONE
            csvw = csv.writer(f, delimiter=',', lineterminator='\n', quoting=quoting)
            for row in rows:
                new_row = []
                for key, val in row.items():
                    new_row.append(val)
                csvw.writerow(new_row)

    def ret_query(self, sql):
        """return query result as list of hash"""
        delimiter = "{#}"
        # print "source " + self.src_env_file + "; " + self.psql + " --no-align -F " + delimiter + " -c \"" + sql + "\""
        cmd = "source " + self.src_env_file + "; " + self.psql + " --pset footer --no-align -F " + delimiter + " -c \"" + sql + "\""
        x = subprocess.Popen([cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
        output, error = x.communicate()
        if error:
            self.base.log(__file__, error)
            return []
        records = output.split("\n")
        records = filter(None, records)  # filter out empty items
        if len(records) <= 1:  # no records found
            self.base.log(__file__, sql.replace("\$", "$"))
            self.base.log(__file__, 'No rows found.')
            return []
        # save header column names
        col_names = records[0].split(delimiter) # grab header
        records.pop(0)  # remove header
        # print col_names
        # convert returned records into list of hashes
        biglist = []
        row = OrderedDict()
        for record in records:
            i = 0
            for colval in record.split(delimiter):
                row[col_names[i]] = colval
                i += 1
            biglist.append(row)
            row = OrderedDict()
        return biglist

    def get_passthru_sql(self, sql_or_filename, is_arg_filename=False, echo_query=True, html_output=False):
        """ return query result as-is """
        if echo_query:
            psql_option = " -e"
        else:
            psql_option = ""
        if html_output:
            psql_option = psql_option + " -H"
        if not is_arg_filename:
            cmd = "source " + self.src_env_file + "; " + self.psql + psql_option + " -c \"" + sql_or_filename + "\""
        else:
            cmd = "source " + self.src_env_file + "; " + self.psql + psql_option + " -f " + sql_or_filename
        x = subprocess.Popen([cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
        output, error = x.communicate()
        if error:
            return error
        else:
            return output

    def ret_databases(self):
        """return list of databases"""
        system_dbs = ['name', 'padb_harvest', 'rdsadmin', 'template0', 'template1', 'postgres']
        databases = []
        output = self.get_passthru_sql('\l').split('\n')
        for line in output:
            dbname = line.split('|')[0].strip(' ')
            if dbname != '':
                ### our database names are in small caps
                if dbname[0:1] in 'abcdefghijklmnopqrstuvwxyz':
                    if dbname not in system_dbs:
                        databases.append(dbname)
        return databases

    def ret_schemas(self):
        """return list of schemas in database"""
        filter = ['name']
        output = self.get_passthru_sql('\dn').split('\n')
        schemas = []
        for line in output:
            schema = line.split('|')[0].strip(' ')
            if schema != '':
                ### our schema names are in small caps
                if schema[0:1] in 'abcdefghijklmnopqrstuvwxyz':
                    if schema not in filter:
                        schemas.append(schema)
        return schemas
