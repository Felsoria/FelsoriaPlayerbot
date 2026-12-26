#!/usr/bin/env python3
"""Compile unchanged DB worker, operation and queue sources with tracked fixtures.

MySQL and CDS attachment are fixtures. A wrapper around the production queue
provides a deterministic gate after Pop, before the worker cancellation check.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

QUEUE = r'''
#pragma once
#include <functional>
#define ProducerConsumerQueue ActualProducerConsumerQueue
#if defined(__GNUC__) && __GNUC__ >= 14 && !defined(__clang__)
// Keep the production queue unchanged; its old constructor spelling is C++14.
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wtemplate-id-cdtor"
#endif
#include "ActualProducerConsumerQueue.h"
#if defined(__GNUC__) && __GNUC__ >= 14 && !defined(__clang__)
#pragma GCC diagnostic pop
#endif
#undef ProducerConsumerQueue
template<class T> struct ProducerConsumerQueue : ActualProducerConsumerQueue<T> {
    std::function<void(T const&)> afterPop;
    std::function<void()> afterCancel;
    void WaitAndPop(T& value) {
        ActualProducerConsumerQueue<T>::WaitAndPop(value);
        if (afterPop) afterPop(value);
    }
    void Cancel() {
        ActualProducerConsumerQueue<T>::Cancel();
        if (afterCancel) afterCancel();
    }
};
'''

CDS = r'''
#pragma once
#include <atomic>
#include <cassert>
namespace cds { namespace threading {
struct Manager {
    static std::atomic<int>& attached() { static std::atomic<int> n{0}; return n; }
    static std::atomic<int>& joins() { static std::atomic<int> n{0}; return n; }
    static std::atomic<int>& leaves() { static std::atomic<int> n{0}; return n; }
    static bool& local() { static thread_local bool n = false; return n; }
    static void attachThread() { assert(!local()); local() = true; ++attached(); ++joins(); }
    static void detachThread() { assert(local()); local() = false; --attached(); ++leaves(); }
};
}}
'''

TEST = r'''
#include "DatabaseWorker.h"
#include "MySQLConnection.h"
#include <cds/init.h>
#include <cassert>
#include <chrono>
#include <future>
#include <iostream>
#include <string>
#include <vector>
using namespace std::chrono;
using Manager = cds::threading::Manager;
struct Operation : SQLOperation {
    static std::atomic<int> alive, destroyed, executed;
    std::function<void()> hook;
    std::vector<int> payload;
    explicit Operation(std::function<void()> f = [] {}) : hook(f), payload(128, 42) { ++alive; }
    ~Operation() override { --alive; ++destroyed; }
    bool Execute() override {
        assert(m_conn && Manager::local() && payload.at(127) == 42);
        ++executed;
        hook();
        return true;
    }
};
std::atomic<int> Operation::alive{0}, Operation::destroyed{0}, Operation::executed{0};
template<class F> void eventually(F predicate) {
    auto deadline = steady_clock::now() + seconds(3);
    while (!predicate() && steady_clock::now() < deadline) std::this_thread::sleep_for(milliseconds(1));
    assert(predicate());
}
void noResources() {
    assert(Operation::alive == 0);
    assert(Manager::attached() == 0);
    assert(Manager::joins() == Manager::leaves());
}
void normal() {
    ProducerConsumerQueue<SQLOperation*> queue;
    MySQLConnection connection;
    {
        DatabaseWorker worker(&queue, &connection);
        queue.Push(new Operation);
        eventually([] { return Operation::alive == 0; });
    }
    noResources();
}
void poppedCancellation() {
    ProducerConsumerQueue<SQLOperation*> queue;
    MySQLConnection connection;
    std::promise<void> popped, resume;
    auto resumeFuture = resume.get_future().share();
    queue.afterPop = [&](SQLOperation* operation) {
        assert(operation);
        popped.set_value();
        resumeFuture.wait();
    };
    queue.afterCancel = [&] { resume.set_value(); };
    int beforeExecuted = Operation::executed, beforeDestroyed = Operation::destroyed;
    queue.Push(new Operation);
    auto worker = std::make_unique<DatabaseWorker>(&queue, &connection);
    assert(popped.get_future().wait_for(seconds(3)) == std::future_status::ready);
    // The operation is outside the queue; cancellation can no longer delete it.
    assert(queue.Empty() && Operation::alive == 1);
    worker.reset();
    assert(Operation::executed == beforeExecuted);
    assert(Operation::destroyed == beforeDestroyed + 1);
    noResources();
}
void activeAndQueuedCancellation() {
    ProducerConsumerQueue<SQLOperation*> queue;
    MySQLConnection connection;
    std::promise<void> active, resume, cancelled;
    auto resumeFuture = resume.get_future().share();
    queue.afterCancel = [&] { cancelled.set_value(); };
    queue.Push(new Operation([&] { active.set_value(); resumeFuture.wait(); }));
    auto worker = std::make_unique<DatabaseWorker>(&queue, &connection);
    assert(active.get_future().wait_for(seconds(3)) == std::future_status::ready);
    int beforeDestroyed = Operation::destroyed;
    for (int i = 0; i < 20; ++i) queue.Push(new Operation);
    auto stopped = std::async(std::launch::async, [&] { worker.reset(); });
    assert(cancelled.get_future().wait_for(seconds(3)) == std::future_status::ready);
    assert(Operation::destroyed == beforeDestroyed + 20);
    assert(Operation::alive == 1 && stopped.wait_for(milliseconds(5)) == std::future_status::timeout);
    resume.set_value();
    assert(stopped.wait_for(seconds(3)) == std::future_status::ready);
    stopped.get();
    assert(Operation::destroyed == beforeDestroyed + 21);
    noResources();
}
int main(int argc, char** argv) {
    std::string mode = argc > 1 ? argv[1] : "all";
    if (mode == "all" || mode == "popped") poppedCancellation();
    if (mode == "all" || mode == "normal") normal();
    if (mode == "all" || mode == "queued") activeAndQueuedCancellation();
    if (mode == "all") for (int i = 0; i < 200; ++i) normal();
    std::cout << "PASS production DB worker: " << mode << "; " << Manager::joins()
              << " threads attached/detached, " << Operation::destroyed << " operations released\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', choices=['all', 'normal', 'popped', 'queued'], default='all')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-db-worker-') as name:
        tmp = Path(name)
        for f in ['DatabaseWorker.cpp', 'DatabaseWorker.h', 'SQLOperation.h']:
            shutil.copyfile(args.source_root / 'src/common/Database' / f, tmp / f)
        completion = args.source_root / 'src/common/Database' / 'DatabaseTaskCompletion.h'
        if completion.exists():
            shutil.copyfile(completion, tmp / completion.name)
        shutil.copyfile(args.source_root / 'src/common/Threading/ProducerConsumerQueue.h', tmp / 'ActualProducerConsumerQueue.h')
        fixtures = {'ProducerConsumerQueue.h': QUEUE, 'cds/init.h': CDS, 'cds/gc/hp.h': '#pragma once\n',
                    'Define.h': '#pragma once\n', 'DatabaseEnv.h': '#pragma once\n',
                    'MySQLThreading.h': '#pragma once\n',
                    'MySQLConnection.h': '#pragma once\nclass MySQLConnection {};\n',
                    'QueryResult.h': '#pragma once\n#include <cstddef>\nclass ResultSet; class PreparedResultSet;\n',
                    'test.cpp': TEST}
        for f, text in fixtures.items():
            path = tmp / f
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        executable = tmp / 'worker'
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        command += ['-I', str(tmp), str(tmp / 'DatabaseWorker.cpp'), str(tmp / 'test.cpp'), '-o', str(executable)]
        subprocess.run(command, check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable), args.case], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
