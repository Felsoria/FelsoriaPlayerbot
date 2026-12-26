#!/usr/bin/env python3
"""Test production reconnect/close helpers and shutdown hooks against C API fixtures.

Connection, worker join and SDK boundaries are models; no MySQL instance or OS
service is controlled. Both prepared Execute and Query error paths are exercised.
"""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

TEST = r'''
void stopFromOtherTranslationUnit();
template<class F> void eventually(F predicate) {
    auto end=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while (!predicate() && std::chrono::steady_clock::now()<end) std::this_thread::yield();
    assert(predicate());
}
void ready(std::future<bool>& result) {
    assert(result.wait_for(std::chrono::seconds(1))==std::future_status::ready);
    assert(!result.get());
}
void cancel(bool prepared, bool binding=false, bool querying=false, bool successfulOpen=false) {
    Engine engine;
    auto connection=std::make_unique<MySQLConnection>(engine);
    engine.fault={prepared ? "B" : "A",CR_SERVER_LOST,1,int(prepared),binding,false,false};
    engine.failedOpens=successfulOpen ? 0 : 100;
    std::promise<void> entered, resume;
    auto gate=resume.get_future().share();
    engine.openHook=[&] { entered.set_value(); if (successfulOpen) gate.wait(); };
    PreparedStatement statement(1);
    auto result=std::async(std::launch::async,[&] {
        if (!prepared) return connection->Execute("A");
        if (!querying) return connection->Execute(&statement);
        MYSQL_RES* metadata=nullptr; uint64 rows=0; uint32 fields=0;
        return connection->_Query(&statement,&metadata,&rows,&fields).res;
    });
    assert(entered.get_future().wait_for(std::chrono::seconds(1))==std::future_status::ready);
    assert(result.wait_for(std::chrono::milliseconds(20))==std::future_status::timeout);
    connection->m_connectionInfo.reconnectControl->RequestStop();
    if (successfulOpen) resume.set_value();
    ready(result);
    assert(!connection->m_reconnecting && engine.opens==2 && engine.committed.empty());
}
void recovery() {
    Engine engine; MySQLConnection connection(engine);
    engine.fault={"A",CR_SERVER_LOST,1,0,false,false,false};
    engine.failedOpens=1;
    auto started=std::chrono::steady_clock::now();
    assert(connection.Execute("A"));
    assert(std::chrono::steady_clock::now()-started>=std::chrono::milliseconds(2800));
    assert(engine.opens==3 && engine.committed==std::vector<int>{1});
}
void closeLifetime() {
    Engine engine;
    std::atomic<bool> derivedAlive{true};
    struct Derived : MySQLConnection {
        std::atomic<bool>& alive;
        Derived(Engine& e,std::atomic<bool>& a) : MySQLConnection(e),alive(a) {}
        ~Derived() override { alive=false; }
    };
    auto* connection=new Derived(engine,derivedAlive);
    engine.fault={"A",CR_SERVER_LOST,1,0,false,false,false}; engine.failedOpens=1;
    std::promise<void> entered, resume, finished;
    auto gate=resume.get_future().share();
    engine.openHook=[&] { entered.set_value(); gate.wait(); };
    connection->m_worker=new Worker([&] { assert(!connection->Execute("A")); finished.set_value(); });
    assert(entered.get_future().wait_for(std::chrono::seconds(1))==std::future_status::ready);
    auto closed=std::async(std::launch::async,[&] { connection->Close(); });
    assert(closed.wait_for(std::chrono::milliseconds(20))==std::future_status::timeout);
    assert(derivedAlive); // Close must join before starting the polymorphic destructor.
    resume.set_value();
    assert(closed.wait_for(std::chrono::seconds(1))==std::future_status::ready); closed.get();
    assert(finished.get_future().wait_for(std::chrono::seconds(1))==std::future_status::ready);
    assert(!derivedAlive);
}
void pools() {
    DatabaseWorkerPool<ClosedConnection> pool;
    auto original=pool._reconnectControl;
    pool.StopReconnecting();
    assert(pool.Open("fixture",1,1));
    assert(pool._connectionInfo.reconnectControl==original && original->StopRequested());
    ClosedConnection a{original}, b{original};
    pool._connections[0].push_back(&a); pool._connections[1].push_back(&b);
    pool._connectionCount[0]=pool._connectionCount[1]=1;
    pool.Close(); assert(a.closed && b.closed);
    DatabaseWorkerPool<ClosedConnection> fresh;
    ClosedConnection c{fresh._reconnectControl};
    fresh._connections[0].push_back(&c); fresh._connectionCount[0]=1;
    assert(!fresh._reconnectControl->StopRequested());
    fresh.Close(); assert(c.closed); // Close itself must stop reconnects before closing the first connection.
    DatabaseReconnectControl independent;
    auto started=std::chrono::steady_clock::now();
    assert(!independent.WaitForRetry(std::chrono::milliseconds(50)));
    assert(std::chrono::steady_clock::now()-started>=std::chrono::milliseconds(30));
    auto waiting=std::async(std::launch::async,[&] { return independent.WaitForRetry(std::chrono::hours(1)); });
    independent.RequestStop(); independent.RequestStop();
    assert(waiting.wait_for(std::chrono::seconds(1))==std::future_status::ready && waiting.get());
}
void process(std::string const& mode) {
    DatabaseReconnectControl a,b;
    auto first=std::async(std::launch::async,[&] { return a.WaitForRetry(std::chrono::hours(1)); });
    auto second=std::async(std::launch::async,[&] { return b.WaitForRetry(std::chrono::hours(1)); });
    if (mode=="world") WorldHooks::SignalHandler({},0);
    else if (mode=="bnet") BnetHooks::SignalHandler({},0);
    else if (mode=="service") ServiceControlHandler(SERVICE_CONTROL_STOP);
    else if (mode=="world-join") { std::vector<std::thread> empty; WorldHooks::ShutdownThreadPool(empty); }
    else if (mode=="bnet-join") { std::vector<std::thread> empty; BnetHooks::ShutdownThreadPool(empty); }
    else stopFromOtherTranslationUnit();
    assert(first.wait_for(std::chrono::seconds(1))==std::future_status::ready && first.get());
    assert(second.wait_for(std::chrono::seconds(1))==std::future_status::ready && second.get());
    assert(DatabaseReconnectControl::ProcessStopRequested());
    DatabaseReconnectControl late;
    assert(late.StopRequested());
}
int main(int argc,char** argv) {
    std::string mode=argc>1 ? argv[1] : "cancel";
    if (mode=="cancel") cancel(false);
    else if (mode=="prepared") { cancel(true); cancel(true,true); cancel(true,false,true); cancel(true,true,true); }
    else if (mode=="inflight") cancel(true,false,false,true);
    else if (mode=="recovery") recovery();
    else if (mode=="close") closeLifetime();
    else if (mode=="pools") pools();
    else process(mode);
    assert(PreparedStatement::alive==0);
    std::cout << "PASS production reconnect shutdown: " << mode << '\n';
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', default='all')
    args = cli.parse_args()
    support = runpy.run_path(str(ROOT / '.github/scripts/test-transaction-errors.py'))
    function = support['function']
    prefix = support['PREFIX']
    prefix = prefix.replace('unsigned opens=0, starts=0, autocommitWrites=0;',
                            'std::atomic<unsigned> opens{0}; unsigned starts=0, autocommitWrites=0;\n'
                            '    std::atomic<int> failedOpens{0}; std::function<void()> openHook=[] {};')
    prefix = prefix.replace('struct Info {', 'struct Info {\n    Info()=default; explicit Info(std::string const&) {}')
    prefix = prefix.replace('class MySQLConnection {', r'''
struct MYSQL_RES {};
MYSQL_RES* mysql_stmt_result_metadata(MYSQL_STMT*) { return nullptr; }
uint64 mysql_stmt_num_rows(MYSQL_STMT*) { return 0; }
uint32 mysql_stmt_field_count(MYSQL_STMT*) { return 0; }
struct QResult { bool res; MySQLPreparedStatement* stmt; QResult(bool r,MySQLPreparedStatement* s) : res(r),stmt(s) {} };
struct Worker { std::thread thread; explicit Worker(std::function<void()> f) : thread(f) {} ~Worker() { thread.join(); } };
class MySQLConnection {''')
    prefix = prefix.replace('    ~MySQLConnection() { for (auto* s:m_stmts) delete s; delete m_Mysql; }',
                            '    virtual ~MySQLConnection(); void Close(); Worker* m_worker=nullptr;\n'
                            '    QResult _Query(PreparedStatement*,MYSQL_RES**,uint64*,uint32*);')
    prefix = prefix.replace('    bool Open() {\n        ++engine.opens;',
                            '    virtual bool Open() {\n        ++engine.opens; engine.openHook();\n'
                            '        if (engine.failedOpens>0) { --engine.failedOpens; m_Mysql=nullptr; return false; }')
    directory = args.source_root / 'src/common/Database'
    source = (directory / 'MySQLConnection.cpp').read_text(encoding='latin-1')
    signatures = ['bool MySQLConnection::Execute(const char* sql)',
                  'bool MySQLConnection::Execute(PreparedStatement* stmt)',
                  'QResult MySQLConnection::_Query(PreparedStatement* stmt',
                  'MySQLPreparedStatement* MySQLConnection::GetPreparedStatement(uint32 index)',
                  'bool MySQLConnection::_HandleMySQLErrno(uint32 errNo)',
                  'MySQLConnection::~MySQLConnection()', 'void MySQLConnection::Close()']
    program = '#define HAS_RECONNECT_CONTROL 1\n#define LOG_FILTER_SQL_DRIVER 0\n#include <future>\n' + prefix + '};\n'
    program += '\n'.join(function(source, s) for s in signatures)
    pool_source = (directory / 'DatabaseWorkerPool.h').read_text(encoding='latin-1')
    program += r'''
using MySQLConnectionInfo=Info;
struct ClosedConnection {
    std::shared_ptr<DatabaseReconnectControl> control;
    bool closed=false;
    void Close() { assert(control->StopRequested()); closed=true; }
};
template<class T> struct DatabaseWorkerPool {
    enum { IDX_ASYNC,IDX_SYNCH,IDX_SIZE };
    Info _connectionInfo;
    std::shared_ptr<DatabaseReconnectControl> _reconnectControl=_connectionInfo.reconnectControl;
    std::vector<std::vector<T*>> _connections{IDX_SIZE};
    uint32 _connectionCount[2]={0,0};
    bool OpenConnections(int,unsigned) { return true; }
    char const* GetDatabaseName() { return "fixture"; }
'''
    if 'void StopReconnecting()' in pool_source:
        program += function(pool_source, 'void StopReconnecting()')
    else:
        program += 'void StopReconnecting() { _reconnectControl->RequestStop(); }\n'
    program += function(pool_source, 'bool Open(const std::string& infoString') + '\n' + function(pool_source, 'void Close()') + '\n};\n'
    world_header = (ROOT / 'src/server/game/World/World.h').read_text(encoding='latin-1')
    world = (ROOT / 'src/server/worldserver/Main.cpp').read_text(encoding='latin-1')
    bnet = (ROOT / 'src/server/bnetserver/Main.cpp').read_text(encoding='latin-1')
    service = (ROOT / 'src/common/Platform/ServiceWin32.cpp').read_text(encoding='latin-1')
    program += r'''
namespace boost { namespace system { struct error_code { bool operator!() const { return true; } }; } }
struct IoStop { void stop() { assert(DatabaseReconnectControl::ProcessStopRequested()); } };
namespace WorldHooks {
std::atomic<bool> m_stopEvent{false};
constexpr uint8 SHUTDOWN_EXIT_CODE=0;
struct World { static uint8 m_ExitCode; static uint8 GetExitCode() { return m_ExitCode; }
'''
    program += function(world_header, 'static void StopNow(') + '};\nuint8 World::m_ExitCode=0;\nIoStop _ioService;\n'
    program += function(world, 'void SignalHandler(const boost::system::error_code& error, int /*signalNumber*/)')
    program += function(world, 'void ShutdownThreadPool(std::vector<std::thread>& threadPool)\n{') + '\n}\nnamespace BnetHooks { IoStop _ioService;\n'
    program += function(bnet, 'void SignalHandler(boost::system::error_code const& error, int /*signalNumber*/)')
    program += function(bnet, 'void ShutdownThreadPool(std::vector<std::thread>& threadPool)\n{') + '\n}\n'
    program += r'''
#define WINAPI
using DWORD=uint32;
enum { SERVICE_CONTROL_INTERROGATE, SERVICE_CONTROL_SHUTDOWN, SERVICE_CONTROL_STOP, SERVICE_CONTROL_PAUSE,
       SERVICE_CONTROL_CONTINUE, SERVICE_STOP_PENDING, SERVICE_PAUSED, SERVICE_RUNNING };
struct Status { int dwCurrentState=0; } serviceStatus;
int m_ServiceStatus=1,serviceStatusHandle=0;
void SetServiceStatus(int,Status*) {}
'''
    program += function(service, 'void WINAPI ServiceControlHandler(') + TEST
    # Signal callbacks must run on their own service, whose owner is scoped after registration.
    for text in [world, bnet]:
        assert 'signal_set signals(signalService, SIGINT, SIGTERM)' in text
        assert text.index('signals.async_wait(SignalHandler)') < text.index('ServerSignalThread<boost::asio::io_service> signalThread')
    world_impl = (ROOT / 'src/server/game/World/World.cpp').read_text(encoding='latin-1')
    assert world_impl.count('StopNow(m_ExitCode)') == 2 and 'm_stopEvent = true' not in world_impl
    with tempfile.TemporaryDirectory(prefix='felsoria-reconnect-stop-') as name:
        tmp = Path(name)
        shutil.copyfile(ROOT / 'src/common/Database/DatabaseReconnectControl.h', tmp / 'DatabaseReconnectControl.h')
        shutil.copyfile(ROOT / 'src/server/game/PlayerBot/FelsoriaDynamicLifecycle.h', tmp / 'FelsoriaDynamicLifecycle.h')
        (tmp / 'test.cpp').write_text(program)
        (tmp / 'other.cpp').write_text('#include "DatabaseReconnectControl.h"\nvoid stopFromOtherTranslationUnit() { DatabaseReconnectControl::RequestProcessStop(); }\n')
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        executable = tmp / 'reconnect'
        subprocess.run(command + ['-I', str(tmp), str(tmp / 'test.cpp'), str(tmp / 'other.cpp'), '-o', str(executable)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        cases = ['cancel','prepared','inflight','recovery','close','pools','world','bnet','service','world-join','bnet-join','process'] if args.case == 'all' else [args.case]
        for case in cases:
            subprocess.run([str(executable), case], env=env, check=True, timeout=15)


if __name__ == '__main__':
    main()
