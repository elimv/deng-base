#!/usr/bin/env python

from setuptools import find_packages, setup

setup(
    name="dengbase",
    version="0.0.1",
    description="building blocks of de",
    author="Data Engineering",
    author_email="data-eng-alerts-all@sonder.com",
    packages=find_packages(exclude=["*.tests", "*.tests.*", "tests.*", "tests"]),
    include_package_data=True,
    python_requires=">=3.7",
    install_requires=[
        # https://github.com/fishtown-analytics/dbt/issues/2544
        "sqlalchemy",
        "psycopg2-binary",
        "requests",
        "configparser",
        "unidecode",
        "jinja2",
        "simplejson",
        "httplib2",
        "google-api-python-client",
        "oauth2client",
        "enlighten",
        "coloredlogs",
        "asana",
        "datadog==0.30.0",
        "asn1crypto",
        "paramiko==2.6.0",
        "sshtunnel==0.1.5",
        "snowflake-sqlalchemy",
        "snowflake-connector-python>=2.0.4",
        "pandas",
        "boto3<1.12,>=1.4.4",  # dbt and snowflake compat
        "requests<2.23.0",  # dbt and snowflake compat
        "tenacity",
    ],
)
