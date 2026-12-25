#!/usr/bin/env python3
"""Check catalog relationships and repeatability in the disposable CI database."""
import argparse
from pathlib import Path
import re
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]
TABLES = ['battlepay_display_info', 'battlepay_product', 'battlepay_product_group',
          'battlepay_product_item', 'battlepay_shop_entry']


def sqlite_sql(sql):
    # Local fixture adapter only; CI executes the unmodified SQL on MySQL 5.7.
    def literal(match):
        value = match[0][1:-1].replace("''", "'")
        value = re.sub(r'\\(.)', lambda m: {'n': '\n', 'r': '\r', 't': '\t',
                       '0': '\0'}.get(m[1], m[1]), value)
        return "'" + value.replace("'", "''") + "'"
    return re.sub(r"'(?:\\.|''|[^'\\])*'", literal,
                  sql.replace('START TRANSACTION;', 'BEGIN;'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    route = cli.add_mutually_exclusive_group(required=True)
    route.add_argument('--container')
    route.add_argument('--fixture-directory', type=Path,
                       help='Local model: directory of schema and rows extracted from the pinned public world dump.')
    args = cli.parse_args()
    migration = (ROOT / 'sql/updates/20261224_001_world_battlepay_shop_catalog.sql').read_text()
    if args.container:
        command = ['docker', 'exec', '-i', args.container, 'mysql', '--no-defaults',
                   '--protocol=socket', '--user=root', '--batch', '--skip-column-names', '--database=world']

        def execute(sql):
            result = subprocess.run(command, input=sql, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stderr)
            return result.stdout.splitlines()
    else:
        db = sqlite3.connect(':memory:', isolation_level=None)
        for table in TABLES:
            data = (args.fixture_directory / ('felsoria-review-' + table + '.sql')).read_text()
            columns = []
            for name, definition in re.findall(r'^  `([^`]+)` (.*)', data, re.M):
                kind = 'TEXT' if re.match(r'(varchar|text)', definition) else 'INTEGER'
                default = re.search(r"DEFAULT ('[^']*'|NULL|[0-9]+)", definition)
                columns.append('`' + name + '` ' + kind +
                               (' NOT NULL' if 'NOT NULL' in definition else '') +
                               (' DEFAULT ' + default[1] if default else ''))
            key = re.search(r'(?:PRIMARY KEY|UNIQUE KEY `\w+`) \(`([^`]+)`\)', data)[1]
            columns.append('UNIQUE (`' + key + '`)')
            db.execute('CREATE TABLE `' + table + '` (' + ','.join(columns) + ')')
            inserts = data[data.index(';') + 1:]
            db.executescript(sqlite_sql(inserts))
        db.executescript(sqlite_sql(migration))

        def execute(sql):
            if sql.lstrip().startswith('SELECT'):
                return ['\t'.join('NULL' if x is None else str(x) for x in row) for row in db.execute(sql)]
            db.executescript(sqlite_sql(sql))
            return []
        print('LOCAL MODEL ONLY: SQLite adapter; native MySQL execution is a separate CI check.')

    ids = list(range(150, 153)) + list(range(1001, 1010)) + list(range(1011, 1027)) + list(range(2001, 2082))
    id_sql = ','.join(map(str, ids))
    actual = execute(f'''SELECT p.ProductID,p.WebsiteType,i.Quantity,e.GroupID
        FROM battlepay_product p
        JOIN battlepay_product_item i ON i.ProductID=p.ProductID
        JOIN battlepay_shop_entry e ON e.ProductID=p.ProductID
        JOIN battlepay_display_info d ON d.DisplayInfoId=p.DisplayInfoID
        JOIN battlepay_product_group g ON g.GroupID=e.GroupID
        WHERE p.ProductID IN ({id_sql}) ORDER BY p.ProductID;''')
    expected = [f'{i}\t{3 if i < 1000 else 21 if i < 2000 else 30}\t1\t{10 if i < 1000 else 1 if i < 2000 else 2}' for i in ids]
    assert actual == expected, 'Missing, duplicated or misclassified catalog links'

    def snapshot():
        return {table: execute(f'SELECT * FROM `{table}` ORDER BY 1;') for table in TABLES}
    before = snapshot()
    execute(migration)
    assert snapshot() == before, 'Reapplying the catalog changed existing values or duplicated rows'
    print('PASS catalog: 109 complete product links (81 pets, 25 mounts, 3 elixirs); exact repeatability across all five tables')


if __name__ == '__main__':
    main()
