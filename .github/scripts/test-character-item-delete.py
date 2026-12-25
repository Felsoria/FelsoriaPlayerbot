#!/usr/bin/env python3
"""Exercise the character deletion item's SQL order on MySQL temporary tables.

Every modified table is a session-local clone of the installed characters schema.
No persistent rows are changed. --container selects the CI disposable server.
"""
import argparse
from pathlib import Path
import re
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]
TABLES = (
    'item_instance', 'item_instance_gems', 'item_instance_artifact',
    'item_instance_artifact_powers', 'item_instance_modifiers',
    'item_instance_transmog', 'item_instance_relics',
    'character_currency', 'character_void_storage',
)


def deletion_sql(source_root):
    player = (source_root / 'src/server/game/Entities/Player/Player.cpp').read_text()
    body = player.split('case CHAR_DELETE_REMOVE:', 1)[1].split('case CHAR_DELETE_UNLINK:', 1)[0]
    implementation = (source_root / 'src/common/Database/Implementation/CharacterDatabase.cpp').read_text()
    statements = dict(re.findall(r'PrepareStatement\((\w+), "([^"]+)"', implementation))
    bound = re.findall(
        r'stmt = CharacterDatabase.GetPreparedStatement\((\w+)\);\s*'
        r'stmt->setUInt64\(0, guid\);\s*trans->Append\(stmt\);', body)
    result = [statements[name] for name in bound if name in statements and
              any(re.search(r'\b' + table + r'\b', statements[name]) for table in TABLES)]
    if not result:
        raise AssertionError('No character-owned item deletion statements were extracted.')
    return result


def fixture(owner, empty=False, transferred=False):
    # The unrelated item's ID equals the deleted character's ID, including >32-bit IDs.
    rows = [(owner, 99), (1001, owner), (1002, owner)]
    if empty:
        rows = rows[:1]
    if transferred:
        rows[-1] = (1002, 99)
    sql = []
    deleted = set()
    for index, (item, item_owner) in enumerate(rows):
        if item_owner == owner:
            deleted.add(str(item))
        entry = 50000 + index
        sql.extend([
            f"INSERT INTO item_instance (guid,itemEntry,owner_guid,enchantments) VALUES ({item},{entry},{item_owner},'fixture');",
            f'INSERT INTO item_instance_gems (itemGuid,gemItemId1) VALUES ({item},123);',
            f'INSERT INTO item_instance_artifact (itemGuid,xp,artifactAppearanceId,itemEntry,char_guid) VALUES ({item},98765,456,{entry},{item_owner});',
            f'INSERT INTO item_instance_artifact_powers (itemGuid,artifactPowerId,purchasedRank,itemEntry,char_guid) VALUES ({item},789,2,{entry},{item_owner});',
            f'INSERT INTO item_instance_modifiers (itemGuid,fixedScalingLevel,artifactKnowledgeLevel) VALUES ({item},110,25);',
            f'INSERT INTO item_instance_transmog (itemGuid,itemModifiedAppearanceAllSpecs) VALUES ({item},456);',
            f"INSERT INTO item_instance_relics (itemGuid,char_guid,first_relic,second_relic,third_relic) VALUES ({item},{item_owner},'one','two','three');",
        ])
    removed = {table: set(deleted) for table in TABLES}
    # Saved artifact progression can outlive a physical weapon and must still
    # be removed when its character is permanently deleted.
    for item, item_owner in [(900000, owner), (900001, 99)]:
        sql.extend([
            f'INSERT INTO item_instance_artifact (itemGuid,xp,artifactAppearanceId,itemEntry,char_guid) VALUES ({item},12345,456,60000,{item_owner});',
            f'INSERT INTO item_instance_artifact_powers (itemGuid,artifactPowerId,purchasedRank,itemEntry,char_guid) VALUES ({item},789,2,60000,{item_owner});',
        ])
    for table in ['item_instance_artifact', 'item_instance_artifact_powers']:
        removed[table].add('900000')
    sql.extend([
        f'INSERT INTO character_currency (guid,currency,total_count,week_count,season_total,flags,curentcap) VALUES ({owner},1,123,0,0,0,0),(99,1,456,0,0,0,0);',
        f'INSERT INTO character_void_storage (itemId,playerGuid,itemEntry,slot) VALUES (7001,{owner},123,1),(7002,99,456,1);',
    ])
    removed['character_currency'] = {str(owner)}
    removed['character_void_storage'] = {'7001'}
    return sql, removed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    route = cli.add_mutually_exclusive_group(required=True)
    route.add_argument('--container')
    route.add_argument('--mysql', type=Path)
    route.add_argument('--sqlite-dump', type=Path,
                       help='Local SQL/order model only; CI must also run native MySQL.')
    cli.add_argument('--socket')
    cli.add_argument('--source-root', type=Path, default=ROOT)
    args = cli.parse_args()
    if args.container:
        command = ['docker', 'exec', '-i', args.container, 'mysql', '--no-defaults', '--protocol=socket']
    elif args.mysql:
        if not args.socket:
            cli.error('--mysql requires --socket')
        command = [str(args.mysql), '--no-defaults', '--protocol=socket', '--socket=' + args.socket]
    if not args.sqlite_dump:
        command += ['--user=root', '--batch', '--skip-column-names', '--database=characters']
    plan = deletion_sql(args.source_root)
    # MySQL rejects CREATE TEMPORARY TABLE x LIKE characters.x (alias collision).
    # Distinct fixture names also keep every DML statement away from real tables.
    prefix = '' if args.sqlite_dump else 'ci_'
    def fixture_names(sql):
        return re.sub(r'\b(' + '|'.join(TABLES) + r')\b',
                      lambda match: prefix + match[0], sql)
    script = [f'CREATE TEMPORARY TABLE {prefix}{table} LIKE characters.{table};' for table in TABLES]
    cases = [('collision', 42, False, False, False),
             ('wide_guid', 2**40 + 42, False, False, False),
             ('empty_owner', 42, True, False, False),
             ('rollback', 42, False, False, True),
             ('transferred_item', 42, False, True, False)]
    expected_deletions = {}
    for name, owner, empty, transferred, rollback in cases:
        script.extend(f'TRUNCATE TABLE {prefix}{table};' for table in TABLES)
        setup, deleted = fixture(owner, empty, transferred)
        expected_deletions[name] = {table: set() for table in TABLES} if rollback else deleted
        script += [fixture_names(sql) for sql in setup]
        for stage in ['before', 'after']:
            if stage == 'after':
                script.append('START TRANSACTION;')
                script.extend(fixture_names(sql.replace('?', str(owner))) + ';' for sql in plan)
                script.append('ROLLBACK;' if rollback else 'COMMIT;')
            for table in TABLES:
                key = {'item_instance': 'guid', 'character_currency': 'guid',
                       'character_void_storage': 'itemId'}.get(table, 'itemGuid')
                script.append(f"SELECT '{stage}','{name}','{table}',t.* FROM {prefix}{table} t ORDER BY {key};")
    if args.sqlite_dump:
        # This adapter checks fixtures and deletion order, not MySQL's JOIN DELETE execution.
        db = sqlite3.connect(':memory:', isolation_level=None)
        dump = args.sqlite_dump.read_text()
        for table in TABLES:
            ddl = re.search(r'CREATE TABLE `' + table + r'` \((.*?)\n\) ENGINE=', dump, re.S)[1]
            columns = []
            for name, definition in re.findall(r'^  `([^`]+)` (.*)', ddl, re.M):
                default = re.search(r"DEFAULT ('[^']*'|NULL|[0-9]+)", definition)
                columns.append('"' + name + '"' + (' DEFAULT ' + default[1] if default else ''))
            db.execute('CREATE TABLE ' + table + '(' + ','.join(columns) + ')')
        lines = []
        for sql in script[len(TABLES):]:
            sql = sql.replace('TRUNCATE TABLE', 'DELETE FROM').replace('START TRANSACTION', 'BEGIN')
            joined = re.fullmatch(
                r'DELETE (\w+) FROM (\w+) \w+ (?:LEFT|INNER) JOIN item_instance ii '
                r'ON \w+\.itemGuid = ii.guid WHERE ii.owner_guid = (\d+);', sql)
            if joined:
                sql = f'DELETE FROM {joined[2]} WHERE itemGuid IN (SELECT guid FROM item_instance WHERE owner_guid={joined[3]});'
            cursor = db.execute(sql)
            if cursor.description:
                lines.extend('\t'.join('NULL' if x is None else str(x) for x in row) for row in cursor)
        output = '\n'.join(lines)
        print('LOCAL MODEL ONLY: MySQL-specific syntax is adapted to SQLite; native CI is separate.')
    else:
        result = subprocess.run(command, input='\n'.join(script), text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError('Native MySQL fixture failed:\n' + result.stderr)
        output = result.stdout
    snapshots = {(stage, name, table): [] for stage in ['before', 'after']
                 for name, *_ in cases for table in TABLES}
    for line in output.splitlines():
        stage, name, table, *fields = line.split('\t')
        snapshots[stage, name, table].append(fields)
    for name, *_ in cases:
        for table in TABLES:
            before = snapshots['before', name, table]
            expected = [row for row in before if row[0] not in expected_deletions[name][table]]
            actual = snapshots['after', name, table]
            if actual != expected:
                raise AssertionError(f'{name}: {table}: expected {expected!r}, got {actual!r}')
        print(f'PASS {name}: all nine tables preserve unrelated rows and exact values')
    print('PASS permanent character cleanup: 5 scenarios, real source SQL and transaction order')


if __name__ == '__main__':
    main()
