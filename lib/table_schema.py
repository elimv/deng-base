import copy
import json
from jinja2 import Template

SPECIAL_TYPES = ["ARRAY", "JSONB"]
DB_ALIASES = {
    'dwh': 'redshift',
    'prod': 'postgres',
    'flatbook_staging': 'postgres',
    'airdna': 'redshift',
    'airdna-2': 'redshift',
    'everbooked': 'redshift',
    'internalscraper': 'postgres',
    'crystalball': 'postgres',
    'pricing_backup': 'postgres',
    'backbone': 'postgres',
    'growth': 'postgres',
    'rm_platform': 'redshift',
    'dragonfly': 'postgres'
}
DB_ACCESS_LEVELS = ['readonly', 'master']


class TableSchema(object):
    def __init__(self, name, namespace, db_alias, columns, metadata):
        """
        :param name: name of table
        :param namespace: namespace of table
        :param db_alias: name of the db the table lives in
        :param columns: list of length-2 tuples
        :param metadata: dict
        """
        self.name = name
        self.namespace = namespace
        self.db_alias = db_alias
        self.columns = columns
        self.metadata = metadata
        self.is_valid(raise_exception=True)

    def __str__(self):
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, schema_dict):
        """Create TableSchema instance from a dictionary

        :param schema_dict: dict
        :return: TableSchema instance
        """
        return cls(name=schema_dict['name'],
                   namespace=schema_dict['namespace'],
                   db_alias=schema_dict['db_alias'],
                   columns=schema_dict['columns'],
                   metadata=schema_dict.get('metadata', dict()))

    @classmethod
    def from_file(cls, dir_path, file_name):
        """Create TableSchema instance from a file

        :param json_file_path: str
        :return: TableSchema instance
        """
        with open("{}/{}".format(dir_path, file_name)) as f:
            output = f.read()
        if output is not None:
            schema_dict = json.loads(output)
        return cls.from_dict(schema_dict)

    def to_dict(self):
        """
        :return: dict
        """
        return {
            'name': self.name,
            'namespace': self.namespace,
            'db_alias': self.db_alias,
            'columns': self.columns,
            'metadata': self.metadata
        }

    def to_file(self, json_file_path):
        """Dumps schema to a json file

        :param json_file_path:
        :return: None
        """
        with open(json_file_path, mode='w') as f:
            json.dump(self.to_dict(), f, indent=True)

    def get_copy(self, name, namespace):
        """Make a copy with new name and namespace

        :param name: str
        :param namespace: str
        :return: TableSchema object
        """
        new_obj = copy.deepcopy(self)
        new_obj.name = name
        new_obj.namespace = namespace
        return new_obj

    def generate_snowflake_create_sql(self,
                                      db_alias=None,
                                      namespace=None,
                                      name=None,
                                      columns=None,
                                      if_not_exists=False):
        # check if the schema is valid
        if namespace is None:
            namespace = self.namespace
        if name is None:
            name = self.name
        if columns is None:
            columns = self.columns
        print(db_alias, namespace, name, columns)
        self.is_valid()
        self.convert_postgres_to_snowflake_type()
        sql = Template("""
        create table {% if if_not_exists %}if not exists{% endif %} 
        {% if db_alias   %}{{db_alias}}.{% endif  %}{{ namespace }}.{{ name }} ({% for c in columns %}
            {{ c[0] }} {{ c[1] }}{% if not loop.last %}, {% endif %}{% endfor %}
        )
        """).render(if_not_exists=if_not_exists,
                    namespace=namespace,
                    name=name,
                    columns=columns,
                    db_alias=db_alias)
        return sql

    def is_valid(self, raise_exception=True):
        """
        :param raise_exception: bool. Raise if not valid
        :return: bool
        """
        is_valid = True
        reason = None
        # Check columns are not empty
        if not self.columns:
            is_valid = False
            reason = "Table has no columns"
        # Check they have the right shape
        for col in self.columns:
            if len(col) != 2:
                is_valid = False
                reason = "Column length should be 2 (name, data type): {}".format(
                    col)
            for datum in col:
                if not (isinstance(datum, str) or isinstance(datum, unicode)):
                    is_valid = False
                    reason = "Column attributes should all be strings or unicode: column={}".format(
                        col)
        # db_alias is valid
        if self.db_alias not in DB_ALIASES:
            is_valid = False
            reason = "DB alias {} not in {}".format(self.db_alias, DB_ALIASES)
        if (not is_valid) and raise_exception:
            raise ValueError(reason)
        return is_valid

    def _column_unsupported(self, column_type):
        return column_type[1].upper() in SPECIAL_TYPES

    def _cast_column(self, column_type):
        if column_type == 'time without time zone':
            column_type = 'time'
        elif column_type == 'date':
            column_type = 'TIMESTAMP'
        elif column_type == 'time':
            column_type = 'time'
        elif column_type == 'numeric':
            print("casting column type to FLOAT")
            column_type = 'NUMERIC(38, 2)'
        return column_type

    def convert_postgres_to_snowflake_type(self):
        for prod_column in self.columns:
            if self._column_unsupported(prod_column[1]):
                prod_column[1] = "NULL"
            else:
                prod_column[1] = self._cast_column(prod_column[1])
