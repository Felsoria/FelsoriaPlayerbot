#!/usr/bin/env python3
"""Verify source-extracted bot-mail cleanup on session-local schema clones."""
import argparse
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
KEYS = {
    'mail': 'id', 'mail_items': 'item_guid', 'item_instance': 'guid',
    'item_instance_gems': 'itemGuid', 'item_instance_transmog': 'itemGuid',
    'item_instance_modifiers': 'itemGuid', 'item_instance_relics': 'itemGuid',
    'character_gifts': 'item_guid', 'item_refund_instance': 'item_guid',
    'item_soulbound_trade_data': 'itemGuid', 'character_inventory': 'item',
    'auctionhouse': 'id', 'character_void_storage': 'itemId',
    'item_instance_artifact': 'itemGuid', 'item_instance_artifact_powers': 'itemGuid',
}
PROGRESS = {'item_instance_artifact', 'item_instance_artifact_powers'}
CLEANED = set(KEYS) - PROGRESS - {'character_inventory', 'auctionhouse', 'character_void_storage'}


def verify_control_flow(root):
    text = (root / 'src/server/game/PlayerBot/PlayerBotMgr.cpp').read_text(encoding='latin-1')
    function = 'void PlayerBotMgr::DestroyBotMail(' + text.split('void PlayerBotMgr::DestroyBotMail(', 1)[1].split('void PlayerBotMgr::AddNewAccountBotBaseInfo', 1)[0]
    ids = list(dict.fromkeys(re.findall(r'CHAR_\w+', function)))
    source = r'''
#include <cassert>
#include <cstdint>
#include <memory>
#include <vector>
using uint64 = std::uint64_t;
#define UI64FMTD "%llu"
#define TC_LOG_ERROR(...) do {} while (0)
enum CharacterDatabaseStatements { IDS };
struct PreparedStatement {
    CharacterDatabaseStatements index;
    uint64 bound=0;
    void setUInt64(unsigned slot, uint64 value) { assert(slot==0); bound=value; }
};
struct Field { uint64 count=0; uint64 GetUInt64() { return count; } };
struct Result { Field field; Field* Fetch() { return &field; } };
using PreparedQueryResult = std::shared_ptr<Result>;
struct Transaction {
    std::vector<PreparedStatement*> statements;
    void Append(PreparedStatement* stmt) { statements.push_back(stmt); }
    ~Transaction() { for (auto stmt:statements) delete stmt; }
};
using SQLTransaction = std::shared_ptr<Transaction>;
struct Database {
    int mode=0, begun=0, committed=0, queried=0;
    uint64 expected=0;
    PreparedStatement* GetPreparedStatement(CharacterDatabaseStatements index) {
        auto stmt=new PreparedStatement; stmt->index=index; return stmt;
    }
    PreparedQueryResult Query(PreparedStatement* stmt) {
        assert(stmt->index==CHAR_SEL_BOT_MAIL_CONFLICTS && stmt->bound==expected);
        delete stmt; ++queried;
        if(mode==2) return {};
        auto result=std::make_shared<Result>(); result->field.count=mode==1?1:0; return result;
    }
    SQLTransaction BeginTransaction() { ++begun; return std::make_shared<Transaction>(); }
    void DirectCommitTransaction(SQLTransaction& trans) {
        ++committed; assert(trans->statements.size()==10);
        for(auto stmt:trans->statements) assert(stmt->bound==expected);
    }
} CharacterDatabase;
struct PlayerBotMgr { void DestroyBotMail(uint64 guid); };
FUNCTION
int main() {
    PlayerBotMgr mgr;
    for (int mode:{0,1,2}) {
        CharacterDatabase=Database{};
        CharacterDatabase.mode=mode; CharacterDatabase.expected=(uint64(1)<<40)+42;
        mgr.DestroyBotMail(CharacterDatabase.expected);
        assert(CharacterDatabase.queried==1);
        assert(CharacterDatabase.begun==(mode==0?1:0));
        assert(CharacterDatabase.committed==(mode==0?1:0));
    }
}
'''.replace('IDS', ','.join(ids)).replace('FUNCTION', function)
    with tempfile.TemporaryDirectory(prefix='felsoria-mail-flow-') as tmp:
        cpp, exe = Path(tmp) / 'flow.cpp', Path(tmp) / 'flow'
        cpp.write_text(source)
        subprocess.run(['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', str(cpp), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print('PASS production C++ cleanup body: conflict/read-failure guards, 64-bit binding, one complete transaction')


def source_sql(root):
    mgr = (root / 'src/server/game/PlayerBot/PlayerBotMgr.cpp').read_text(encoding='latin-1')
    body = mgr.split('void PlayerBotMgr::DestroyBotMail(', 1)[1].split('void PlayerBotMgr::AddNewAccountBotBaseInfo', 1)[0]
    compact = re.sub(r'\s+', '', body)
    if 'if(!conflicts||conflicts->Fetch()[0].GetUInt64()!=0)' not in compact:
        raise AssertionError('The conflict/read-failure guard is missing.')
    if 'CharacterDatabase.DirectCommitTransaction(trans);' not in body:
        raise AssertionError('The startup cleanup must finish its transaction before bot login.')
    implementation = (root / 'src/common/Database/Implementation/CharacterDatabase.cpp').read_text()
    statements = dict(re.findall(r'PrepareStatement\((\w+), "([^"]+)"', implementation))
    flags = dict(re.findall(r'PrepareStatement\((\w+), "[^"]+", (CONNECTION_\w+)\);', implementation))
    order = re.search(r'cleanup\[\] =\s*\{(.*?)\};', body, re.S)[1]
    names = re.findall(r'CHAR_\w+', order)
    for name in ['CHAR_SEL_BOT_MAIL_CONFLICTS', *names]:
        if flags.get(name) not in ['CONNECTION_SYNCH', 'CONNECTION_BOTH']:
            raise AssertionError('Statement unavailable to synchronous startup transaction: ' + name)
    return statements['CHAR_SEL_BOT_MAIL_CONFLICTS'], [statements[name] for name in names]


def fixtures(owner, kind):
    sql = [f"INSERT INTO mail (id,receiver,subject,body) VALUES (10,{owner},'bot','discard'),(20,99,'human','keep');"]
    items = [(2001, 99, 20)]
    if kind != 'empty':
        item_owner = 0 if kind == 'ownerless' else 99 if kind == 'wrong_owner' else owner
        items.append((1001, item_owner, 10))
    for item, item_owner, mail in items:
        entry = 50000 + item
        receiver = 99 if mail == 20 or kind == 'wrong_receiver' else owner
        sql.append(f'INSERT INTO mail_items (mail_id,item_guid,receiver) VALUES ({mail},{item},{receiver});')
        if not (item == 1001 and kind == 'missing_item'):
            sql.append(f"INSERT INTO item_instance (guid,itemEntry,owner_guid,enchantments) VALUES ({item},{entry},{item_owner},'fixture');")
        for table in ['item_instance_gems', 'item_instance_transmog', 'item_instance_modifiers']:
            sql.append(f'INSERT INTO {table} (itemGuid) VALUES ({item});')
        sql += [
            f"INSERT INTO item_instance_relics (itemGuid,char_guid,first_relic,second_relic,third_relic) VALUES ({item},{receiver},'1','2','3');",
            f'INSERT INTO character_gifts (guid,item_guid) VALUES ({receiver},{item});',
            f'INSERT INTO item_refund_instance (item_guid,player_guid,paidMoney) VALUES ({item},{receiver},123);',
            f"INSERT INTO item_soulbound_trade_data (itemGuid,allowedPlayers) VALUES ({item},'42 99');",
            f'INSERT INTO item_instance_artifact (itemGuid,itemEntry,char_guid,xp,artifactAppearanceId) VALUES ({item},{entry},{receiver},98765,456);',
            f'INSERT INTO item_instance_artifact_powers (itemGuid,itemEntry,char_guid,artifactPowerId,purchasedRank) VALUES ({item},{entry},{receiver},789,2);',
        ]
    if kind == 'inventory':
        sql.append(f'INSERT INTO character_inventory (guid,bag,slot,item) VALUES ({owner},0,23,1001);')
    if kind == 'auction':
        sql.append('INSERT INTO auctionhouse (id,itemguid) VALUES (5,1001);')
    if kind == 'void':
        sql.append(f'INSERT INTO character_void_storage (itemId,playerGuid,itemEntry,slot,itemGuid) VALUES (7001,{owner},50001,1,1001);')
    return sql


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    route = cli.add_mutually_exclusive_group(required=True)
    route.add_argument('--container')
    route.add_argument('--sqlite-dump', type=Path, help='Local SQL/order model; native CI is separate.')
    cli.add_argument('--source-root', type=Path, default=ROOT)
    args = cli.parse_args()
    guard, plan = source_sql(args.source_root)
    verify_control_flow(args.source_root)
    prefix = 'ci_mail_' if args.container else ''
    def names(sql):
        return re.sub(r'\b(' + '|'.join(KEYS) + r')\b', lambda m: prefix + m[0], sql)
    cases = ['ordinary', 'ownerless', 'wide_guid', 'empty', 'missing_item', 'wrong_owner',
             'wrong_receiver', 'inventory', 'auction', 'void', 'rollback']
    blocked = {'wrong_owner', 'wrong_receiver', 'inventory', 'auction', 'void'}
    script = [f'CREATE TEMPORARY TABLE {prefix}{table} LIKE characters.{table};' for table in KEYS]
    for case in cases:
        owner = 2**40 + 42 if case == 'wide_guid' else 42
        script += [f'TRUNCATE TABLE {prefix}{table};' for table in KEYS]
        script += [names(sql) for sql in fixtures(owner, case)]
        for stage in ['before', 'after']:
            if stage == 'after':
                script.append('SET @conflicts = (' + names(guard.replace('?', str(owner))) + ');')
                script.append(f"SELECT 'guard','{case}',@conflicts;")
                script.append('START TRANSACTION;')
                script += [names(sql.replace('?', str(owner))) + ' AND @conflicts = 0;' for sql in plan]
                script.append('ROLLBACK;' if case == 'rollback' else 'COMMIT;')
            for table, key in KEYS.items():
                script.append(f"SELECT '{stage}','{case}','{table}',t.{key},t.* FROM {prefix}{table} t ORDER BY t.{key};")
    if args.container:
        cmd = ['docker', 'exec', '-i', args.container, 'mysql', '--no-defaults', '--protocol=socket',
               '--user=root', '--batch', '--skip-column-names', '--database=characters']
        result = subprocess.run(cmd, input='\n'.join(script), text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(result.stderr)
        output = result.stdout
    else:
        print('LOCAL MODEL ONLY: MySQL JOIN DELETE syntax is adapted; native CI is separate.')
        db = sqlite3.connect(':memory:', isolation_level=None)
        dump = args.sqlite_dump.read_text()
        for table in KEYS:
            ddl = re.search(r'CREATE TABLE `' + table + r'` \((.*?)\n\) ENGINE=', dump, re.S)[1]
            columns = []
            for name, definition in re.findall(r'^  `([^`]+)` (.*)', ddl, re.M):
                default = re.search(r"DEFAULT ('[^']*'|NULL|[0-9]+)", definition)
                datatype = ' INTEGER' if re.match(r'(?:tiny|small|medium|big)?int\b', definition) else ' TEXT'
                required = ' NOT NULL' if 'NOT NULL' in definition else ''
                columns.append('"' + name + '"' + datatype + required + (' DEFAULT ' + default[1] if default else ''))
            for kind, fields in re.findall(r'^  (PRIMARY KEY|UNIQUE KEY `[^`]+`) \(([^)]+)\)', ddl, re.M):
                constraint = 'PRIMARY KEY' if kind == 'PRIMARY KEY' else 'UNIQUE'
                columns.append(constraint + '(' + ','.join('"' + x + '"' for x in re.findall(r'`([^`]+)`', fields)) + ')')
            db.execute('CREATE TABLE ' + table + '(' + ','.join(columns) + ')')
        lines, conflicts = [], 0
        for sql in script[len(KEYS):]:
            if sql.startswith('SET @conflicts'):
                conflicts = db.execute(sql[len('SET @conflicts = ('):-2]).fetchone()[0]
                continue
            sql = sql.replace('@conflicts', str(conflicts)).replace('TRUNCATE TABLE', 'DELETE FROM').replace('START TRANSACTION', 'BEGIN')
            joined = re.fullmatch(r'DELETE detail FROM (\w+) detail INNER JOIN mail_items mi ON mi.item_guid = detail.(\w+) INNER JOIN mail m ON m.id = mi.mail_id WHERE m.receiver = (\d+) AND (\d+) = 0;', sql)
            if joined:
                sql = f'DELETE FROM {joined[1]} WHERE {joined[2]} IN (SELECT mi.item_guid FROM mail_items mi JOIN mail m ON m.id=mi.mail_id WHERE m.receiver={joined[3]} AND {joined[4]}=0);'
            joined = re.fullmatch(r'DELETE mi FROM mail_items mi INNER JOIN mail m ON m.id = mi.mail_id WHERE m.receiver = (\d+) AND (\d+) = 0;', sql)
            if joined:
                sql = f'DELETE FROM mail_items WHERE mail_id IN (SELECT id FROM mail WHERE receiver={joined[1]} AND {joined[2]}=0);'
            cursor = db.execute(sql)
            if cursor.description:
                lines += ['\t'.join('NULL' if x is None else str(x) for x in row) for row in cursor]
        output = '\n'.join(lines)
    snapshots = {(stage, case, table): [] for stage in ['before', 'after'] for case in cases for table in KEYS}
    checks = {}
    for line in output.splitlines():
        fields = line.split('\t')
        if fields[0] == 'guard':
            checks[fields[1]] = int(fields[2])
        else:
            stage, case, table, *data = fields
            snapshots[stage, case, table].append(data)
    for case in cases:
        assert (checks[case] > 0) == (case in blocked), (case, checks[case])
        for table in KEYS:
            before = snapshots['before', case, table]
            remove = set()
            if case not in blocked and case != 'rollback' and table in CLEANED:
                remove = {'10'} if table == 'mail' else {'1001'}
            expected = [row for row in before if row[0] not in remove]
            assert snapshots['after', case, table] == expected, (case, table, expected, snapshots['after', case, table])
        print(f'PASS {case}: mailbox/item cleanup, protected references, artifact progression and exact unrelated values')
    print('PASS 11 bot-mail cleanup scenarios across 15 tables')


if __name__ == '__main__':
    main()
