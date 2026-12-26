#!/usr/bin/env python3
"""Compile production transaction/execute/reconnect methods with a faulting C API.

The connection shell, SQL engine and C API are fixtures. The operation methods,
transaction cleanup/retry/callback code and Felsoria CommitReceipt are unchanged
production source. This does not start native MySQL or inject faults into a server.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


PREFIX = r'''
#define WIN32 1
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <iostream>
#include <list>
#include <map>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#include "FelsoriaDynamicLifecycle.h"
#if HAS_RECONNECT_CONTROL
#include "DatabaseReconnectControl.h"
#endif
using uint8 = std::uint8_t; using uint32 = std::uint32_t; using uint64 = std::uint64_t;
using Seconds = std::chrono::seconds;
constexpr int CR_UNKNOWN_ERROR=2000, CR_SERVER_GONE_ERROR=2006, CR_SERVER_LOST=2013, CR_SERVER_LOST_EXTENDED=2055;
constexpr int ER_LOCK_DEADLOCK=1213, ER_WRONG_VALUE_COUNT=1058, ER_DUP_ENTRY=1062,
              ER_BAD_FIELD_ERROR=1054, ER_NO_SUCH_TABLE=1146, ER_PARSE_ERROR=1064;
constexpr int LOG_FILTER_SQL=0, CONNECTION_ASYNC=1;
#define ASSERT(value) assert(value)
template<class... Args> void logFixture(Args&&...) {}
#define TC_LOG_ERROR(...) logFixture(__VA_ARGS__)
#define TC_LOG_WARN(...) logFixture(__VA_ARGS__)
#define TC_LOG_INFO(...) logFixture(__VA_ARGS__)
#define TC_LOG_DEBUG(...) logFixture(__VA_ARGS__)
uint32 getMSTime() { return 0; }
uint32 getMSTimeDiff(uint32, uint32) { return 0; }
struct Fault {
    std::string sql;
    uint32 code=0;
    unsigned remaining=0;
    int prepared=-1;
    bool bind=false, statementOnly=false, afterCommit=false;
};
struct Engine {
    Fault fault;
    std::vector<int> committed;
    unsigned opens=0, starts=0, autocommitWrites=0;
    uint32 rollbackError=0;
};
struct MYSQL {
    Engine* engine;
    uint32 error=0, statementError=0;
    bool connected=true, active=false;
    std::vector<int> pending;
};
bool lost(uint32 error) { return error==CR_SERVER_GONE_ERROR || error==CR_SERVER_LOST || error==CR_SERVER_LOST_EXTENDED; }
void commit(MYSQL* h) {
    h->engine->committed.insert(h->engine->committed.end(),h->pending.begin(),h->pending.end());
    h->pending.clear(); h->active=false;
}
int query(MYSQL* h, std::string const& sql, bool prepared=false, bool bind=false) {
    assert(h);
    h->statementError=h->error=0;
    if (!h->connected) { h->statementError=h->error=CR_SERVER_GONE_ERROR; return 1; }
    auto& e=*h->engine; auto& f=e.fault;
    if (sql=="ROLLBACK" && e.rollbackError) {
        h->error=h->statementError=e.rollbackError;
        h->connected=false; h->active=false; h->pending.clear(); return 1;
    }
    if (f.remaining && f.sql==sql && (f.prepared<0 || f.prepared==int(prepared)) && f.bind==bind) {
        --f.remaining;
        h->statementError=f.code; h->error=f.statementOnly ? 0 : f.code;
        if (lost(f.code)) {
            if (sql=="COMMIT" && f.afterCommit) commit(h);
            h->connected=false; h->active=false; h->pending.clear();
        } else if (f.code==ER_LOCK_DEADLOCK) { h->pending.clear(); h->active=false; }
        return 1;
    }
    if (bind) return 0;
    if (sql=="START TRANSACTION") { ++e.starts; h->active=true; h->pending.clear(); }
    else if (sql=="COMMIT") commit(h);
    else if (sql=="ROLLBACK") { h->pending.clear(); h->active=false; }
    else {
        int value=sql=="A" ? 1 : sql=="B" ? 2 : 9;
        if (h->active) h->pending.push_back(value);
        else { e.committed.push_back(value); ++e.autocommitWrites; }
    }
    return 0;
}
int mysql_query(MYSQL* h, char const* sql) { return query(h,sql); }
uint32 mysql_errno(MYSQL* h) { assert(h); return h->error; }
char const* mysql_error(MYSQL*) { return "fixture error"; }
void mysql_close(MYSQL* h) { delete h; }
uint64 mysql_thread_id(MYSQL* h) { return h->engine->opens; }
struct MYSQL_BIND {};
struct MYSQL_STMT { MYSQL* handle; std::string sql; uint32 error=0; };
int mysql_stmt_bind_param(MYSQL_STMT* s, MYSQL_BIND*) {
    int result=query(s->handle,s->sql,true,true); s->error=s->handle->statementError; return result;
}
int mysql_stmt_execute(MYSQL_STMT* s) {
    int result=query(s->handle,s->sql,true); s->error=s->handle->statementError; return result;
}
uint32 mysql_stmt_errno(MYSQL_STMT* s) { return s->error; }
char const* mysql_stmt_error(MYSQL_STMT*) { return "fixture statement error"; }
struct PreparedStatement;
struct MySQLPreparedStatement {
    PreparedStatement* m_stmt=nullptr;
    MYSQL_STMT statement;
    MYSQL_BIND bind;
    bool bound=false;
    MySQLPreparedStatement(MYSQL* h,std::string sql) : statement{h,sql,0} {}
    MYSQL_STMT* GetSTMT() { return &statement; }
    MYSQL_BIND* GetBind() { return &bind; }
    std::string getQueryString(std::string const& sql) { return sql; }
    void ClearParameters() { bound=false; }
};
struct PreparedStatement {
    static int alive;
    uint32 m_index;
    explicit PreparedStatement(uint32 index) : m_index(index) { ++alive; }
    ~PreparedStatement() { --alive; }
    void BindParameters(MySQLPreparedStatement* s) { s->bound=true; }
};
int PreparedStatement::alive=0;
enum SQLElementDataType { SQL_ELEMENT_RAW, SQL_ELEMENT_PREPARED };
struct SQLElementData {
    union Element { PreparedStatement* stmt; char const* query; } element;
    SQLElementDataType type;
};
class Transaction {
public:
    std::list<SQLElementData> m_queries;
    bool _cleanedUp;
    Transaction(); ~Transaction();
    void Append(char const*); void Append(PreparedStatement*);
    size_t GetSize() const; void Cleanup();
};
using SQLTransaction=std::shared_ptr<Transaction>;
struct QueryInfo { std::string query; };
struct Info {
    std::string database="fixture", host="local", port_or_socket="0";
#if HAS_RECONNECT_CONTROL
    std::shared_ptr<DatabaseReconnectControl> reconnectControl=std::make_shared<DatabaseReconnectControl>();
#endif
};
class MySQLConnection {
public:
    Engine& engine;
    MYSQL* m_Mysql=nullptr;
    bool m_reconnecting=false;
    unsigned m_connectionFlags=0;
    Info m_connectionInfo;
    std::map<uint32,QueryInfo> m_queries;
    std::vector<MySQLPreparedStatement*> m_stmts{nullptr,nullptr};
    bool m_transactionActive=false;
    uint32 m_lastExecuteError=0;
    explicit MySQLConnection(Engine& e) : engine(e) { m_queries[0].query="A"; m_queries[1].query="B"; Open(); }
    ~MySQLConnection() { for (auto* s:m_stmts) delete s; delete m_Mysql; }
    bool Open() {
        ++engine.opens;
        m_Mysql=new MYSQL{&engine,0,0,true,false,{}};
        for (unsigned i=0;i<2;++i) m_stmts[i]=new MySQLPreparedStatement(m_Mysql,m_queries[i].query);
        return true;
    }
    bool Execute(char const*); bool Execute(PreparedStatement*);
    bool _HandleMySQLErrno(uint32);
    MySQLPreparedStatement* GetPreparedStatement(uint32);
    uint32 GetLastError() { return mysql_errno(m_Mysql); }
    int ExecuteTransaction(SQLTransaction&);
'''

TASK = r'''
};
class TransactionTask {
public:
    MySQLConnection* m_conn=nullptr;
    SQLTransaction m_trans;
    std::function<void()> m_Callback;
    TransactionTask(SQLTransaction, std::function<void()>&&);
    bool Execute();
};
'''

TEST = r'''
SQLTransaction batch(bool prepared) {
    auto trans=std::make_shared<Transaction>();
    trans->Append("A");
    if (prepared) trans->Append(new PreparedStatement(1)); else trans->Append("B");
    return trans;
}
void check(Engine& engine, bool prepared, bool success, std::vector<int> expected,
           bool recover=false, bool missing=false, bool nullHandle=false) {
    {
        MySQLConnection connection(engine);
        if (missing) { delete connection.m_stmts[1]; connection.m_stmts[1]=nullptr; }
        if (nullHandle) {
            for (auto*& s:connection.m_stmts) { delete s; s=nullptr; }
            delete connection.m_Mysql; connection.m_Mysql=nullptr;
        }
        auto trans=batch(prepared);
        auto state=std::make_shared<std::atomic<int>>(0);
        auto writes=std::make_shared<std::atomic<uint32>>(0);
        {
            auto receipt=std::make_shared<FelsoriaDynamicLifecycle::CommitReceipt>(state,writes);
            TransactionTask task(trans,[receipt] { receipt->Committed(); });
            receipt.reset(); task.m_conn=&connection; task.Execute();
        }
        if (state->load()!=(success ? 1 : -1) || engine.committed!=expected || engine.autocommitWrites) {
            std::cerr << "receipt=" << state->load() << " expected=" << (success ? 1 : -1)
                      << " autocommit writes=" << engine.autocommitWrites << " committed:";
            for (int value:engine.committed) std::cerr << ' ' << value;
            std::cerr << std::endl;
        }
        assert(state->load()==(success ? 1 : -1));
        assert(writes->load()==0 && !connection.m_transactionActive);
        assert(engine.committed==expected);
        assert(engine.autocommitWrites==0);
        if (recover) {
            auto second=batch(false);
            assert(connection.ExecuteTransaction(second)==0);
            expected.push_back(1); expected.push_back(2);
            assert(engine.committed==expected && engine.opens==2 && engine.autocommitWrites==0);
            assert(state->load()==-1); // No late false success on the earlier receipt.
        }
    }
    assert(PreparedStatement::alive==0);
}
void boundary(std::string const& sql, uint32 code, bool after=false) {
    Engine e; e.fault={sql,code,1,-1,false,false,after};
    check(e,false,false,after ? std::vector<int>{1,2} : std::vector<int>{});
}
void middle(bool prepared, bool bind=false) {
    Engine e; e.fault={"B",CR_SERVER_LOST,1,int(prepared),bind,false,false};
    check(e,prepared,false,{},true);
    assert(e.opens==2);
}
void statementErrors() {
    for (bool bind:{false,true}) {
        Engine duplicate; duplicate.fault={"B",ER_DUP_ENTRY,1,1,bind,true,false};
        check(duplicate,true,false,{});
        Engine deadlock; deadlock.fault={"B",ER_LOCK_DEADLOCK,1,1,bind,true,false};
        check(deadlock,true,true,{1,2}); assert(deadlock.starts==2);
    }
    Engine exhausted; exhausted.fault={"B",ER_LOCK_DEADLOCK,6,1,false,true,false};
    check(exhausted,true,false,{}); assert(exhausted.starts==6);
    Engine missing; check(missing,true,false,{},false,true);
    Engine zero; zero.fault={"B",0,1,-1,false,false,false}; check(zero,false,false,{});
    Engine null; check(null,false,false,{},false,false,true);
}
void preservedBehavior() {
    Engine raw; check(raw,false,true,{1,2});
    Engine prepared; check(prepared,true,true,{1,2});
    Engine beginReconnect; beginReconnect.fault={"START TRANSACTION",CR_SERVER_LOST,1,-1,false,false,false};
    check(beginReconnect,true,true,{1,2}); assert(beginReconnect.opens==2);
    Engine commitDeadlock; commitDeadlock.fault={"COMMIT",ER_LOCK_DEADLOCK,1,-1,false,false,false};
    check(commitDeadlock,false,true,{1,2}); assert(commitDeadlock.starts==2);
    for (bool preparedWrite:{false,true}) {
        Engine engine; engine.fault={"A",CR_SERVER_LOST,1,int(preparedWrite),false,false,false};
        MySQLConnection connection(engine);
        PreparedStatement statement(0);
        assert(preparedWrite ? connection.Execute(&statement) : connection.Execute("A"));
        assert(engine.committed==std::vector<int>{1} && engine.opens==2 && engine.autocommitWrites==1);
    }
    Engine rollback; rollback.fault={"B",ER_DUP_ENTRY,1,-1,false,false,false}; rollback.rollbackError=CR_SERVER_LOST;
    MySQLConnection connection(rollback); auto trans=batch(false);
    assert(connection.ExecuteTransaction(trans)==ER_DUP_ENTRY);
    assert(!connection.m_transactionActive);
    Engine emptyEngine; MySQLConnection emptyConnection(emptyEngine);
    auto empty=std::make_shared<Transaction>(); assert(emptyConnection.ExecuteTransaction(empty)==-1);
}
int main(int argc,char** argv) {
    std::string mode=argc>1 ? argv[1] : "all";
    if (mode=="all" || mode=="begin") boundary("START TRANSACTION",ER_DUP_ENTRY);
    if (mode=="all" || mode=="commit") boundary("COMMIT",ER_DUP_ENTRY);
    if (mode=="all" || mode=="middle") middle(false);
    if (mode=="all") {
        middle(true); middle(true,true);
        boundary("COMMIT",CR_SERVER_LOST);
        boundary("COMMIT",CR_SERVER_LOST,true); // Lost reply after actual commit remains unconfirmed.
        statementErrors(); preservedBehavior();
        for (int i=0;i<1000;++i) {
            Engine e; check(e,true,true,{1,2});
            boundary("COMMIT",CR_SERVER_LOST,true);
        }
    }
    assert(PreparedStatement::alive==0);
    std::cout << "PASS production transaction error paths: " << mode
              << "; BEGIN/COMMIT/body faults, prepared errors, confirmed receipts, recovery and 1000 cycles\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', choices=['all', 'begin', 'commit', 'middle'], default='all')
    args = cli.parse_args()
    directory = args.source_root / 'src/common/Database'
    source = (directory / 'MySQLConnection.cpp').read_text(encoding='latin-1')
    header = (directory / 'MySQLConnection.h').read_text(encoding='latin-1')
    signatures = ['bool MySQLConnection::Execute(const char* sql)',
                  'bool MySQLConnection::Execute(PreparedStatement* stmt)',
                  'void MySQLConnection::RollbackTransaction()',
                  'int MySQLConnection::ExecuteTransaction(SQLTransaction& transaction)',
                  'MySQLPreparedStatement* MySQLConnection::GetPreparedStatement(uint32 index)',
                  'bool MySQLConnection::_HandleMySQLErrno(uint32 errNo)']
    declarations = ''
    for method in ['BeginTransaction', 'CommitTransaction']:
        kind = 'bool' if re.search(r'bool\s+' + method + r'\(', header) else 'void'
        declarations += f'    {kind} {method}();\n'
        signatures.append(f'{kind} MySQLConnection::{method}()')
    declarations += '    void RollbackTransaction();\n'
    transaction = (directory / 'Transaction.cpp').read_text(encoding='latin-1')
    transaction = transaction[transaction.index('void Transaction::Append(const char* sql)'):]
    control = directory / 'DatabaseReconnectControl.h'
    program = '#define HAS_RECONNECT_CONTROL ' + str(int(control.exists())) + '\n' + PREFIX + declarations + TASK + '\n'.join(function(source, s) for s in signatures) + '\n' + transaction + TEST
    with tempfile.TemporaryDirectory(prefix='felsoria-transaction-errors-') as name:
        tmp = Path(name)
        shutil.copyfile(args.source_root / 'src/server/game/PlayerBot/FelsoriaDynamicLifecycle.h', tmp / 'FelsoriaDynamicLifecycle.h')
        if control.exists():
            shutil.copyfile(control, tmp / control.name)
        cpp, binary = tmp / 'errors.cpp', tmp / 'errors'
        cpp.write_text(program)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(cpp), '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(binary), args.case], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
