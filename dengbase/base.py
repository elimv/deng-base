#!/usr/bin/env python3
import json
import logging
import os
import re
import smtplib
import traceback
from configparser import ConfigParser
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

DEFAULT_LOGGING_FILE_PATH = "/var/src/deng-base/for_sonder_deng.log"


class Base:
    """Base components: configuration, logging, decryption, metric"""

    def __init__(
        self,
        config_section=None,
        config_file=None,
        logging_file=None,
        base_dir=None,
    ):
        """ constructor class"""
        self.logging_file = logging_file

        if base_dir is None:
            self.base_dir = str(Path(__file__).resolve().parent)
        else:
            self.base_dir = base_dir

        self.config_section = config_section
        self.config_file = config_file
        self._config = None
        self._baseconfig = None

        if logging_file is None:
            self.logging_file = DEFAULT_LOGGING_FILE_PATH
        else:
            self.logging_file = logging_file

        self._logger = None

    @property
    def baseconfig(self):
        if self._baseconfig is None:
            baseconfig = self.__load_config__("baseconfig")
            self._baseconfig = baseconfig
        else:
            baseconfig = self._baseconfig
        return baseconfig

    @property
    def logger(self):
        if self._logger is None:
            logger = self.__set_logging__(self.logging_file)
            self._logger = logger
        else:
            logger = self._logger
        return logger

    @property
    def config(self):
        if self._config:
            config = self._config
        elif self._config is None and self.config_section:
            config = self.__load_config__(self.config_section, self.config_file)
            self._config = config
        else:
            raise ValueError(
                "The `config` property is only set when `self.config_section` is set"
            )

        return config

    @staticmethod
    def __set_logging__(
        logging_file, logging_max_bytes=102400000, logging_backup_count=7
    ):
        # create file handler
        Path(logging_file).parent.mkdir(parents=True, exist_ok=True)
        logger = logging.getLogger(os.path.basename(__file__))
        if not len(logger.handlers):
            logger.setLevel(logging.DEBUG)
            formatter = logging.Formatter("%(asctime)s - %(message)s")
            filehandler = TimedRotatingFileHandler(
                logging_file, when="d", interval=7, backupCount=1
            )
            ####filehandler = RotatingFileHandler(logging_file, maxBytes=logging_max_bytes,backupCount=logging_backup_count)
            filehandler.setFormatter(formatter)
            logger.addHandler(filehandler)
            ## create console handler and set level to debug
            console = logging.StreamHandler()
            console.setLevel(logging.DEBUG)
            console.setFormatter(formatter)
            logger.addHandler(console)
        return logger

    @staticmethod
    def __read_from_conf_dir__(config_section, conf_dir):
        """ Collapse configuration from multiple files into a single config dictionary"""
        config = {}
        config_files = [
            conf_dir + "/" + f
            for f in os.listdir(conf_dir)
            if os.path.isfile(os.path.join(conf_dir, f))
        ]
        for config_file in config_files:
            parser = ConfigParser()
            parser.read(config_file)
            try:
                for name, value in parser.items(config_section):
                    # print value.replace(" ", "").replace("\n", "")
                    ### check if item is a json formatted list of values
                    m = re.search("{(.*?):\[", value.replace(" ", "").replace("\n", ""))
                    if m:
                        ### remove double quotes and single quote from the key string
                        key = m.group(1).replace("'", "").replace('"', "")
                        value_json = json.loads(value, strict=False)
                        # print value_json[key]
                        if name in config.keys():
                            ### add the new value to the list
                            config[name][key].extend(value_json[key])
                        else:
                            config[name] = {}
                            config[name][key] = value_json[key]
                            # print config[name]
                    else:
                        config[name] = value
            except:
                ### catching all exceptions here allow us to ignore badly formed json in any config file"
                print("Config file: %s" % config_file)
                traceback.print_exc()

        # print "CONFIG: "
        # print json.dumps(config, indent=4, sort_keys=True)

        ### return final config
        return config

    def __load_config__(self, config_section, config_file=None):
        """Read constants from config file and return as dictionary.
        In order of decreasing priority:
        First scenario is config_file was passed to this base class.
        Second scenario is we have directory of same name in conf directory and read all config files in there.
        Third scenario is we have a file of same name in conf directory.
        Fourth scenario is config file is application.cnf and config section is inside it.
        """
        ### scenario 1 is config_file is not None
        if config_file is not None:
            conf_files = "single"
        else:
            ### scenario 2: directory contains config files
            app_specific_conf_dir = self.base_dir + "/conf/%s/%s" % (
                os.environ["CONFIG_ENV"],
                config_section.replace(".py", ""),
            )
            if os.path.isdir(app_specific_conf_dir):
                conf_files = "multiple"
            else:
                ### scenario 3: same-name conf file exists
                app_specific_conf_file = self.base_dir + "/conf/%s/%s" % (
                    os.environ["CONFIG_ENV"],
                    config_section.replace(".py", ".cnf"),
                )
                if os.path.isfile(app_specific_conf_file):
                    config_file = app_specific_conf_file
                    conf_files = "single"
                else:
                    ### scenario 4: default to application.cnf
                    config_file = self.base_dir + "/conf/%s/application.cnf" % (
                        os.environ["CONFIG_ENV"]
                    )
                    conf_files = "single"

        # print("Reading config: " + str(config_section) + "\t" +
        #       str(config_file) + "\t" + str(conf_files))

        if conf_files == "single":
            ### read all config parameters
            config = {}
            parser = ConfigParser()
            parser.read(config_file)
            for name, value in parser.items(config_section):
                config[name] = value
            return config
        else:
            return self.__read_from_conf_dir__(config_section, app_specific_conf_dir)

    def log(self, fullpath_filename, debug_text):
        self.logger.debug(os.path.basename(fullpath_filename) + ": " + debug_text)

    def send_mail(
        self,
        subject,
        message,
        recipient,
        content_type="text",
        attachment_filename=None,
        sender_name=None,
    ):
        """ send email to recipient """
        if sender_name is None:
            sender_name = self.baseconfig["sender_name"]

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = formataddr(
            (str(Header(sender_name, "utf-8")), self.baseconfig["sender_email"])
        )
        msg["To"] = recipient
        recipient_list = recipient.split(",")

        if content_type == "html":
            mime = MIMEText(message, "html")
        else:
            mime = MIMEText(message, "plain")
        msg.attach(mime)

        if attachment_filename:
            with open(attachment_filename, "rb") as fil:
                part = MIMEApplication(
                    fil.read(), Name=os.path.basename(attachment_filename)
                )
            part[
                "Content-Disposition"
            ] = 'attachment; filename="%s"' % os.path.basename(attachment_filename)
            msg.attach(part)

        server = smtplib.SMTP_SSL(
            host=self.baseconfig["smtp_host"], port=self.baseconfig["smtp_port"]
        )
        server.login(self.baseconfig["smtp_username"], self.baseconfig["smtp_password"])
        # server.set_debuglevel(1)
        server.sendmail(msg["From"], recipient_list, msg.as_string())
        server.quit()
