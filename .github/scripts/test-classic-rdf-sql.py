#!/usr/bin/env python3
"""Check guarded RDF migrations on session-local clones of the world schema.

The optional SQLite route is an SQL/order model. Native MySQL CI additionally
executes the original JOIN UPDATE statements without translation.
"""
import argparse
from pathlib import Path
import re
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]
TABLES = ('instance_template', 'creature_template', 'creature', 'creature_template_addon')
SELECTORS = ('map IN (34,389,429)', 'entry=61560', 'guid=188975', 'entry=61560')
BINDINGS = {34: 'instance_stormwind_stockade', 389: 'instance_ragefire_chasm', 429: 'instance_dire_maul'}
CASES = {
    'ordinary': [],
    'custom_instance': ["UPDATE instance_template SET script='custom_map_script' WHERE map=389"],
    'custom_ai': ["UPDATE creature_template SET AIName='SmartAI'"],
    'custom_script': ["UPDATE creature_template SET ScriptName='custom_npc_script'"],
    'wrong_faction': ['UPDATE creature_template SET faction=35'],
    'wrong_spawn': ['UPDATE creature SET guid=188976'],
    'wrong_map': ['UPDATE creature SET map=1'],
    'wrong_template': ['UPDATE creature SET id=61561'],
    'wrong_aura': ["UPDATE creature_template_addon SET auras='99999'"],
    'missing_addon': ['DELETE FROM creature_template_addon'],
    'missing_spawn': ['DELETE FROM creature'],
}


def migrations(root):
    result = []
    for name in ['20261225_001_world_classic_rdf_instance_scripts.sql',
                 '20261225_002_world_ragefire_lava_passive.sql']:
        text = (root / 'sql/updates' / name).read_text()
        text = re.sub(r'^--.*$', '', text, flags=re.M)
        result.extend(part.strip() for part in text.split(';') if part.strip().startswith('UPDATE'))
    assert len(result) == 2, 'Expected exactly two scoped migration updates'
    # Dependencies must be registered under the exact SQL names.
    script = (root / 'src/server/scripts/World/instance_classic_rdf.cpp').read_text()
    loader = (root / 'src/server/scripts/ScriptLoader.cpp').read_text()
    for map_id, name in BINDINGS.items():
        assert f'("{name}", {map_id})' in script
    assert '    AddSC_instance_classic_rdf();' in loader
    registry = (root / 'src/server/game/AI/CreatureAIRegistry.cpp').read_text()
    assert 'CreatureAIFactory<NullCreatureAI>("NullCreatureAI")' in registry
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    route = cli.add_mutually_exclusive_group(required=True)
    route.add_argument('--container')
    route.add_argument('--sqlite-model', type=Path, help='Audited selected.sqlite; local model only')
    cli.add_argument('--source-root', type=Path, default=ROOT)
    args = cli.parse_args()
    plan = migrations(args.source_root)
    def names(sql):
        return re.sub(r'\b(' + '|'.join(TABLES) + r')\b', lambda m: 'ci_rdf_' + m[0], sql)
    script = []
    for table in TABLES:
        script.append(f'CREATE TEMPORARY TABLE ci_rdf_{table} LIKE world.{table}')
        script.append(f"SELECT 'column','{table}',COLUMN_NAME FROM information_schema.COLUMNS "
                      f"WHERE TABLE_SCHEMA='world' AND TABLE_NAME='{table}' ORDER BY ORDINAL_POSITION")
    for case, alterations in CASES.items():
        for table, selector in zip(TABLES, SELECTORS):
            script.extend([f'TRUNCATE TABLE ci_rdf_{table}',
                           f'INSERT INTO ci_rdf_{table} SELECT * FROM world.{table} WHERE {selector}'])
        script.extend(names(x) for x in [
            "UPDATE instance_template SET script=''",
            "UPDATE creature_template SET AIName='',ScriptName='',faction=16",
            "UPDATE creature SET id=61560,map=389",
            "UPDATE creature_template_addon SET auras='119436'",
        ] + alterations)
        for stage in ['before', 'after', 'repeat']:
            if stage != 'before':
                script.append('START TRANSACTION')
                script.extend(names(x) for x in plan)
                script.append('COMMIT')
            for table, key in zip(TABLES, ['map', 'entry', 'guid', 'entry']):
                script.append(f"SELECT '{stage}','{case}','{table}',t.* FROM ci_rdf_{table} t ORDER BY {key}")
    if args.container:
        command = ['docker', 'exec', '-i', args.container, 'mysql', '--no-defaults',
                   '--protocol=socket', '--user=root', '--batch', '--skip-column-names', '--database=world']
        result = subprocess.run(command, input=';\n'.join(script) + ';\n', text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError('Native MySQL regression failed:\n' + result.stderr)
        output = result.stdout.splitlines()
    else:
        db = sqlite3.connect(':memory:', isolation_level=None)
        db.execute('ATTACH DATABASE ? AS audited', (str(args.sqlite_model),))
        output = []
        # Preserve every original column/value in the model's fixture snapshots.
        for table, selector in zip(TABLES, SELECTORS):
            db.execute(f'CREATE TABLE ci_rdf_{table} AS SELECT * FROM audited.world__{table} WHERE 0')
            for col in db.execute(f'PRAGMA table_info(ci_rdf_{table})'):
                output.append('\t'.join(['column', table, col[1]]))
        for sql in script[2 * len(TABLES):]:
            sql = sql.replace('TRUNCATE TABLE', 'DELETE FROM').replace('START TRANSACTION', 'BEGIN')
            sql = re.sub(r'world\.(\w+)', r'audited.world__\1', sql)
            # Only MySQL's JOIN UPDATE is adapted; the original conditions are retained.
            joined = re.fullmatch(r'UPDATE `(ci_rdf_creature_template)` AS t\s*JOIN (.*?)\s*'
                                  r'SET (.*?)\s*WHERE (.*)', sql, re.S)
            if joined:
                joins = joined[2]
                first, second = joins.split('JOIN', 1)
                table_c, cond_c = first.split(' ON ', 1)
                table_a, cond_a = second.split(' ON ', 1)
                sql = (f'UPDATE `{joined[1]}` AS t SET {joined[3].replace("t.", "")} '
                       f'WHERE {joined[4]} AND EXISTS (SELECT 1 FROM {table_c} CROSS JOIN {table_a} '
                       f'WHERE {cond_c} AND {cond_a})')
            cursor = db.execute(sql)
            if cursor.description:
                output.extend('\t'.join('NULL' if x is None else str(x) for x in row) for row in cursor)
        print('LOCAL MODEL ONLY: JOIN UPDATE adapted to SQLite; native CI executes original SQL.')
    columns = {t: [] for t in TABLES}
    snapshots = {(stage, case, table): [] for stage in ['before', 'after', 'repeat']
                 for case in CASES for table in TABLES}
    for line in output:
        parts = line.split('\t')
        if parts[0] == 'column':
            columns[parts[1]].append(parts[2])
        else:
            stage, case, table, *fields = parts
            snapshots[stage, case, table].append(fields)
    for case in CASES:
        for table in TABLES:
            before = snapshots['before', case, table]
            expected = [dict(zip(columns[table], row)) for row in before]
            if table == 'instance_template':
                assert len(before) == 3, 'Required map fixtures missing'
                for row in expected:
                    if row['script'] == '':
                        row['script'] = BINDINGS[int(row['map'])]
            if table == 'creature_template':
                assert len(before) == 1, 'Required NPC fixture missing'
                if case in ['ordinary', 'custom_instance']:
                    expected[0]['AIName'] = 'NullCreatureAI'
            expected = [[row[col] for col in columns[table]] for row in expected]
            for stage in ['after', 'repeat']:
                actual = snapshots[stage, case, table]
                if actual != expected:
                    raise AssertionError(f'{case} {stage} {table}: exact rows differ from expected changes')
        print(f'PASS {case}: guarded changes, exact unrelated values and repeat application')
    print(f'PASS {len(CASES)} Classic RDF SQL scenarios across four world tables')


if __name__ == '__main__':
    main()
