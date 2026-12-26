#!/usr/bin/env python3
"""Exercise unchanged production pool methods with real mutexes and tracked fixtures.

Connections and SQL results are fixtures; no MySQL instance is started. Close's
existing requirement that all pool users have exited remains in force.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


FIXTURES = r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <ctime>
#include <functional>
#include <future>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#define ASSERT(value) assert(value)
using uint8 = std::uint8_t;
constexpr int ER_LOCK_DEADLOCK = 1213;
using namespace std::chrono;
struct PreparedStatement { unsigned rows = 1; };
struct ResultSet {
    unsigned rows;
    explicit ResultSet(unsigned n = 1) : rows(n) {}
    unsigned GetRowCount() const { return rows; }
    bool NextRow() { return rows != 0; }
};
using PreparedResultSet = ResultSet;
using QueryResult = std::shared_ptr<ResultSet>;
using PreparedQueryResult = std::shared_ptr<PreparedResultSet>;
struct Transaction { unsigned cleanups = 0; void Cleanup() { ++cleanups; } };
using SQLTransaction = std::shared_ptr<Transaction>;
struct PingOperation {};
struct MySQLConnection {
    std::mutex mutex;
    std::atomic<unsigned> probes{0}, unlocks{0}, actions{0}, active{0};
    std::function<void()> hook = [] {};
    bool success = true;
    int transactionError = 0;
    bool LockIfReady() { ++probes; return mutex.try_lock(); }
    void Unlock() { ++unlocks; mutex.unlock(); }
    void action() {
        assert(active.fetch_add(1) == 0);
        ++actions;
        hook();
        assert(active.fetch_sub(1) == 1);
    }
    bool Execute(char const*) { action(); return success; }
    bool Execute(PreparedStatement*) { action(); return success; }
    ResultSet* Query(char const* sql) {
        action();
        return std::string(sql) == "null" ? nullptr : new ResultSet(std::string(sql) == "empty" ? 0 : 1);
    }
    PreparedResultSet* Query(PreparedStatement* stmt) { action(); return new PreparedResultSet(stmt->rows); }
    int ExecuteTransaction(SQLTransaction&) { action(); return transactionError; }
    void Ping() { action(); }
};
template<class T> struct Pool {
    enum { IDX_ASYNC, IDX_SYNCH, IDX_SIZE };
    std::vector<std::vector<T*>> _connections;
    unsigned _connectionCount[2] = {0, 0};
    std::mutex _syncConnectionMutex;
    std::condition_variable _syncConnectionAvailable;
    explicit Pool(std::vector<T*> connections) : _connections(IDX_SIZE) {
        _connections[IDX_SYNCH] = connections;
        _connectionCount[IDX_SYNCH] = connections.size();
    }
    void Enqueue(PingOperation* op) { delete op; }
'''

TEST = r'''
};
double cpuSeconds() {
    timespec t{};
    assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t) == 0);
    return t.tv_sec + t.tv_nsec / 1e9;
}
template<class F> void eventually(F predicate) {
    auto deadline = steady_clock::now() + seconds(3);
    while (!predicate() && steady_clock::now() < deadline) std::this_thread::sleep_for(milliseconds(1));
    assert(predicate());
}
void noBusyWait() {
    MySQLConnection a, b;
    Pool<MySQLConnection> pool({&a, &b});
    auto* heldA = pool.GetFreeConnection();
    auto* heldB = pool.GetFreeConnection();
    auto before = a.probes.load() + b.probes.load();
    auto waiter = std::async(std::launch::async, [&] {
        auto cpu = cpuSeconds();
        auto wall = steady_clock::now();
        auto* connection = pool.GetFreeConnection();
        double used = cpuSeconds() - cpu;
        double elapsed = duration<double>(steady_clock::now() - wall).count();
        pool.release(connection);
        return std::make_pair(used, elapsed);
    });
    eventually([&] { return a.probes.load() + b.probes.load() > before; });
    assert(waiter.wait_for(milliseconds(180)) == std::future_status::timeout);
    unsigned extra = a.probes.load() + b.probes.load() - before;
    pool.release(heldA);
    assert(waiter.wait_for(seconds(3)) == std::future_status::ready);
    auto timing = waiter.get();
    pool.release(heldB);
    std::cout << "blocked probes=" << extra << " waiter CPU=" << timing.first << "s wall=" << timing.second << "s" << std::endl;
    assert(extra < 128); // A sleeping borrower scans once, not millions of times.
    assert(timing.first < timing.second * 0.5 + 0.002);
}
void anotherConnectionIsFree() {
    MySQLConnection a, b;
    Pool<MySQLConnection> pool({&a, &b});
    auto* held = pool.GetFreeConnection();
    auto waiter = std::async(std::launch::async, [&] {
        auto* free = pool.GetFreeConnection();
        assert(free != held);
        pool.release(free);
    });
    assert(waiter.wait_for(seconds(3)) == std::future_status::ready);
    waiter.get();
    pool.release(held);
}
void releasePaths() {
    MySQLConnection connection;
    Pool<MySQLConnection> pool({&connection});
    for (unsigned mode = 0; mode < 9; ++mode) {
        std::promise<void> entered, resume;
        auto resumeFuture = resume.get_future().share();
        std::atomic<bool> first{true};
        connection.hook = [&] { if (first.exchange(false)) { entered.set_value(); resumeFuture.wait(); } };
        connection.transactionError = mode == 7 ? ER_LOCK_DEADLOCK : mode == 8 ? 99 : 0;
        auto owner = std::async(std::launch::async, [&] {
            switch (mode) {
            case 0: pool.DirectExecute("write"); break;
            case 1: pool.DirectExecute(new PreparedStatement); break;
            case 2: assert(pool.Query("read")); break;
            case 3: assert(pool.Query("read", pool.GetFreeConnection())); break;
            case 4: assert(pool.Query(new PreparedStatement)); break;
            case 5: pool.KeepAlive(); break;
            default: {
                auto transaction = std::make_shared<Transaction>();
                pool.DirectCommitTransaction(transaction);
                assert(transaction->cleanups == (mode == 6 ? 0u : 1u));
            }
            }
        });
        assert(entered.get_future().wait_for(seconds(3)) == std::future_status::ready);
        unsigned before = connection.probes;
        auto waiter = std::async(std::launch::async, [&] {
            auto* borrowed = pool.GetFreeConnection();
            pool.release(borrowed);
        });
        eventually([&] { return connection.probes > before; });
        assert(waiter.wait_for(milliseconds(5)) == std::future_status::timeout);
        resume.set_value();
        assert(owner.wait_for(seconds(3)) == std::future_status::ready);
        owner.get();
        assert(waiter.wait_for(seconds(3)) == std::future_status::ready);
        waiter.get();
    }
    connection.hook = [] {};
    assert(!pool.Query("empty") && !pool.Query("null"));
    assert(!pool.Query(new PreparedStatement{0}));
    connection.success = false;
    pool.DirectExecute("failed write");
    pool.DirectExecute(new PreparedStatement);
    // Both failed writes must return the connection, too.
    auto* borrowed = pool.GetFreeConnection();
    pool.release(borrowed);
}
void contestedCycles() {
    MySQLConnection a, b;
    Pool<MySQLConnection> pool({&a, &b});
    std::vector<std::future<void>> workers;
    for (unsigned i = 0; i < 8; ++i)
        workers.push_back(std::async(std::launch::async, [&] {
            for (unsigned j = 0; j < 1000; ++j) pool.DirectExecute("write");
        }));
    for (auto& worker : workers) {
        assert(worker.wait_for(seconds(10)) == std::future_status::ready);
        worker.get();
    }
    assert(a.actions + b.actions == 8000 && a.unlocks + b.unlocks == 8000);
}
int main(int argc, char**) {
    if (argc > 1) {
        Pool<MySQLConnection> empty({});
        empty.GetFreeConnection(); // Invalid configuration must fail, not wait forever.
        return 1;
    }
    noBusyWait();
    anotherConnectionIsFree();
    releasePaths();
    contestedCycles();
    std::cout << "PASS production pool borrowing/release: blocked CPU, every sync release path, free alternative, 8000 contested operations\n";
}
'''


def program(root):
    source = (root / 'src/common/Database/DatabaseWorkerPool.h').read_text(encoding='latin-1')
    signatures = ['T* GetFreeConnection()', 'void DirectExecute(const char* sql)',
                  'void DirectExecute(PreparedStatement* stmt)',
                  'QueryResult Query(const char* sql, MySQLConnection* conn = NULL)',
                  'PreparedQueryResult Query(PreparedStatement* stmt)',
                  'void DirectCommitTransaction(SQLTransaction& transaction)', 'void KeepAlive()']
    methods = '\n'.join(function(source, signature) for signature in signatures)
    if 'void ReleaseConnection(MySQLConnection* connection)' in source:
        methods += '\n' + function(source, 'void ReleaseConnection(MySQLConnection* connection)')
        methods += '\nvoid release(T* connection) { ReleaseConnection(connection); }\n'
        assert source.count('->Unlock();') == 1, 'A synchronous release bypasses notification'
    else:
        methods += '\nvoid release(T* connection) { connection->Unlock(); }\n'
    return FIXTURES + methods + TEST


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-connection-wait-') as tmp:
        source, executable = Path(tmp) / 'wait.cpp', Path(tmp) / 'wait'
        source.write_text(program(args.source_root))
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(source), '-o', str(executable)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable)], env=env, check=True, timeout=30)
        if 'ASSERT(num_cons);' in (args.source_root / 'src/common/Database/DatabaseWorkerPool.h').read_text(encoding='latin-1'):
            invalid = subprocess.run([str(executable), '--empty-pool'], env=env,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=3)
            assert invalid.returncode != 0 and b'num_cons' in invalid.stderr
            print('PASS zero synchronous connections fail the pool precondition without waiting')


if __name__ == '__main__':
    main()
