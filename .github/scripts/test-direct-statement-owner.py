#!/usr/bin/env python3
"""Compile production DirectExecute overloads against tracked statement fixtures.

The connection models successful/failed execution and internal retries. This
checks proxy ownership, not MySQL transaction or reconnect behavior.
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


def program(root):
    source = (root / 'src/common/Database/DatabaseWorkerPool.h').read_text(encoding='latin-1')
    prepared = function(source, 'void DirectExecute(PreparedStatement* stmt)')
    raw = function(source, 'void DirectExecute(const char* sql)')
    release = (function(source, 'void ReleaseConnection(MySQLConnection* connection)')
               if 'void ReleaseConnection(MySQLConnection* connection)' in source else '')
    return r'''
#include <cassert>
#include <iostream>
#include <memory>
#include <mutex>
#include <condition_variable>
#include <stdexcept>
#include <vector>

struct PreparedStatement {
    static int alive, destroyed;
    std::vector<int> parameters;
    explicit PreparedStatement() : parameters(128, 42) { ++alive; }
    ~PreparedStatement() { --alive; ++destroyed; }
};
int PreparedStatement::alive = 0;
int PreparedStatement::destroyed = 0;

struct Connection {
    bool locked = false, succeeds = true;
    unsigned attempts = 1, executed = 0, rawExecuted = 0, unlocks = 0;
    bool Execute(PreparedStatement* statement) {
        assert(locked);
        for (unsigned i = 0; i < attempts; ++i) {
            assert(PreparedStatement::alive == 1);
            assert(statement->parameters.at(127) == 42);
            ++executed;
        }
        return succeeds;
    }
    bool Execute(char const* sql) { assert(locked && sql); ++rawExecuted; return succeeds; }
    void Unlock() { assert(locked); locked = false; ++unlocks; }
};
using MySQLConnection = Connection;

template<class T> struct Pool {
    std::mutex _syncConnectionMutex;
    std::condition_variable _syncConnectionAvailable;
    T connection;
    bool failAcquire = false;
    T* GetFreeConnection() {
        if (failAcquire) throw std::runtime_error("test connection acquisition failure");
        assert(!connection.locked);
        connection.locked = true;
        return &connection;
    }
''' + prepared + '\n' + raw + '\n' + release + r'''
};

int main() {
    Pool<Connection> pool;
    for (bool success : {true, false}) {
        pool.connection.succeeds = success;
        for (unsigned retries : {1u, 3u}) {
            pool.connection.attempts = retries;
            for (int i = 0; i < 10000; ++i) {
                auto before = PreparedStatement::destroyed;
                pool.DirectExecute(new PreparedStatement);
                assert(!pool.connection.locked);
                assert(PreparedStatement::alive == 0);
                assert(PreparedStatement::destroyed == before + 1);
            }
        }
    }
    assert(pool.connection.executed == 80000 && pool.connection.unlocks == 40000);
    pool.failAcquire = true;
    try { pool.DirectExecute(new PreparedStatement); assert(false); }
    catch (std::runtime_error const&) { }
    assert(PreparedStatement::alive == 0 && PreparedStatement::destroyed == 40001);
    pool.failAcquire = false;

    // The string overload borrows its buffer and remains unchanged.
    char sql[] = "UPDATE fixture SET value=1";
    pool.DirectExecute(sql);
    pool.DirectExecute(static_cast<char const*>(nullptr));
    assert(pool.connection.rawExecuted == 1 && pool.connection.unlocks == 40001);
    assert(sql[0] == 'U');
    std::cout << "PASS DirectExecute proxy ownership: 40000 success/failure/retry cycles, acquisition failure and unchanged raw SQL borrowing\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-direct-statement-') as tmp:
        source = Path(tmp) / 'ownership.cpp'
        executable = Path(tmp) / 'ownership'
        source.write_text(program(args.source_root))
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(source), '-o', str(executable)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable)], env=env, check=True, timeout=15)


if __name__ == '__main__':
    main()
