#!/usr/bin/env python3
"""Test real SQL workers/queue/operations and extracted pool submission/wait methods.

MySQL and CDS attachment are fixtures shared with the worker regression. Queue
wrappers expose deterministic scheduling and allocation-failure boundaries.
No SQL instance or worldserver is started.
"""
import argparse
import os
from pathlib import Path
import runpy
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
#include "DatabaseWorker.h"
#include "MySQLConnection.h"
#include <cds/init.h>
#include <cassert>
#include <chrono>
#include <ctime>
#include <future>
#include <iostream>
#include <memory>
#include <string>
#if HAS_COMPLETION
#include "DatabaseTaskCompletion.h"
#endif
using namespace std::chrono;
using Manager = cds::threading::Manager;
template<class T> class DatabaseWorkerPool {
public:
    ProducerConsumerQueue<SQLOperation*>* _queue;
#if HAS_COMPLETION
    DatabaseTaskCompletionTracker _asyncCompletion;
    auto CurrentBatch() {
        auto batch = _asyncCompletion.Register();
        batch->Complete();
        return batch;
    }
#endif
    explicit DatabaseWorkerPool(ProducerConsumerQueue<SQLOperation*>* queue) : _queue(queue) {}
'''

TEST = r'''
};
using Pool = DatabaseWorkerPool<MySQLConnection>;
struct Operation : SQLOperation {
    static std::atomic<int> alive, executed, destroyed;
    std::function<void()> hook;
    explicit Operation(std::function<void()> f = [] {}) : hook(f) { ++alive; }
    ~Operation() override { --alive; ++destroyed; }
    bool Execute() override { ++executed; hook(); return false; } // Completion is independent of SQL success.
};
std::atomic<int> Operation::alive{0}, Operation::executed{0}, Operation::destroyed{0};
template<class F> void eventually(F predicate) {
    auto deadline = steady_clock::now() + seconds(3);
    while (!predicate() && steady_clock::now() < deadline) std::this_thread::sleep_for(milliseconds(1));
    assert(predicate());
}
void ready(std::future<void>& f) { assert(f.wait_for(seconds(3)) == std::future_status::ready); f.get(); }
void blocked(std::future<void>& f) { assert(f.wait_for(milliseconds(20)) == std::future_status::timeout); }
void clean() { assert(Operation::alive == 0 && Manager::attached() == 0); }
void activeWork() {
    ProducerConsumerQueue<SQLOperation*> queue;
    Pool pool(&queue);
    MySQLConnection connection;
    std::promise<void> entered, resume;
    auto gate = resume.get_future().share();
    auto worker = std::make_unique<DatabaseWorker>(&queue, &connection);
    pool.Enqueue(new Operation([&] { entered.set_value(); gate.wait(); }));
    assert(entered.get_future().wait_for(seconds(3)) == std::future_status::ready);
    assert(queue.Empty());
    auto waiter = std::async(std::launch::async, [&] { pool.WaitExecution(); });
    blocked(waiter); // The original implementation returns while this SQL operation is running.
    resume.set_value();
    ready(waiter);
    worker.reset();
    clean();
}
double cpuSeconds() {
    timespec t{};
    assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t) == 0);
    return t.tv_sec + t.tv_nsec / 1e9;
}
void sleepingWait() {
    ProducerConsumerQueue<SQLOperation*> queue;
    Pool pool(&queue);
    pool.Enqueue(new Operation);
    std::promise<void> entered;
    auto waiter = std::async(std::launch::async, [&] {
        auto cpu = cpuSeconds();
        auto wall = steady_clock::now();
        entered.set_value();
        pool.WaitExecution();
        return std::make_pair(cpuSeconds() - cpu, duration<double>(steady_clock::now() - wall).count());
    });
    assert(entered.get_future().wait_for(seconds(3)) == std::future_status::ready);
    assert(waiter.wait_for(milliseconds(180)) == std::future_status::timeout);
    unsigned probes = queue.emptyChecks;
    queue.Cancel(); // Queued cancellation is a completion, not SQL success.
    assert(waiter.wait_for(seconds(3)) == std::future_status::ready);
    auto timing = waiter.get();
    std::cout << "wait probes=" << probes << " CPU=" << timing.first << "s wall=" << timing.second << "s" << std::endl;
    assert(probes < 128);
    assert(timing.first < timing.second * 0.5 + 0.002);
    clean();
}
#if HAS_COMPLETION
std::future<void> capturedWait(Pool& pool) {
    auto before = pool.CurrentBatch();
    auto waiter = std::async(std::launch::async, [&] { pool.WaitExecution(); });
    // Observe the public tracker boundary without modifying production code or sleeping for a guessed duration.
    eventually([&] { return pool.CurrentBatch() != before; });
    return waiter;
}
void outOfOrderAndLaterWork(bool overlapping) {
    ProducerConsumerQueue<SQLOperation*> queue;
    Pool pool(&queue);
    MySQLConnection a, b;
    auto workerA = std::make_unique<DatabaseWorker>(&queue, &a);
    auto workerB = std::make_unique<DatabaseWorker>(&queue, &b);
    std::promise<void> enteredA, enteredB, enteredC, releaseA, releaseB, releaseC;
    auto gateA = releaseA.get_future().share(), gateB = releaseB.get_future().share(), gateC = releaseC.get_future().share();
    pool.Enqueue(new Operation([&] { enteredA.set_value(); gateA.wait(); }));
    pool.Enqueue(new Operation([&] { enteredB.set_value(); gateB.wait(); }));
    assert(enteredA.get_future().wait_for(seconds(3)) == std::future_status::ready);
    assert(enteredB.get_future().wait_for(seconds(3)) == std::future_status::ready);
    auto first = capturedWait(pool);
    releaseB.set_value();
    blocked(first); // Finishing the later worker cannot substitute for the earlier operation.
    pool.Enqueue(new Operation([&] { enteredC.set_value(); gateC.wait(); }));
    assert(enteredC.get_future().wait_for(seconds(3)) == std::future_status::ready);
    if (overlapping) {
        auto second = capturedWait(pool);
        releaseC.set_value();
        blocked(second); // A later waiter still includes unfinished work from the older batch.
        releaseA.set_value();
        ready(first);
        ready(second);
    } else {
        releaseA.set_value();
        ready(first); // New submissions cannot prolong an older wait indefinitely.
        auto second = capturedWait(pool);
        blocked(second);
        releaseC.set_value();
        ready(second);
    }
    workerA.reset();
    workerB.reset();
    clean();
}
void cancelledAfterPop() {
    ProducerConsumerQueue<SQLOperation*> queue;
    Pool pool(&queue);
    MySQLConnection connection;
    std::promise<void> popped, resume;
    auto gate = resume.get_future().share();
    queue.afterPop = [&](SQLOperation* operation) { assert(operation); popped.set_value(); gate.wait(); };
    queue.afterCancel = [&] { resume.set_value(); };
    auto before = Operation::executed.load();
    pool.Enqueue(new Operation);
    auto worker = std::make_unique<DatabaseWorker>(&queue, &connection);
    assert(popped.get_future().wait_for(seconds(3)) == std::future_status::ready);
    auto waiter = capturedWait(pool);
    blocked(waiter);
    worker.reset();
    ready(waiter);
    assert(Operation::executed == before);
    clean();
}
void failedSubmissionAndBatchCleanup() {
    ProducerConsumerQueue<SQLOperation*> queue;
    Pool pool(&queue);
    queue.rejectPush = true;
    bool threw = false;
    try { pool.Enqueue(new Operation); } catch (std::runtime_error const&) { threw = true; }
    assert(threw && Operation::alive == 0);
    pool.WaitExecution();
    queue.rejectPush = false;
    for (int i = 0; i < 1000; ++i) {
        std::weak_ptr<DatabaseTaskCompletion> previous = pool.CurrentBatch();
        pool.Enqueue(new Operation);
        SQLOperation* raw = nullptr;
        assert(queue.Pop(raw));
        raw->call();
        delete raw;
        pool.WaitExecution();
        assert(previous.expired()); // Completed batches do not accumulate.
    }
    // A queued operation's shared completion state can outlive its tracker safely.
    { Pool temporary(&queue); temporary.Enqueue(new Operation); }
    queue.Cancel();
    clean();
}
#endif
int main(int argc, char** argv) {
    std::string mode = argc > 1 ? argv[1] : "all";
    if (mode == "all" || mode == "early") activeWork();
    if (mode == "all" || mode == "spin") sleepingWait();
#if HAS_COMPLETION
    if (mode == "all") {
        outOfOrderAndLaterWork(false);
        outOfOrderAndLaterWork(true);
        cancelledAfterPop();
        failedSubmissionAndBatchCleanup();
    }
#endif
    std::cout << "PASS production DB completion: " << mode << "; " << Operation::destroyed << " operations released\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', choices=['all', 'early', 'spin'], default='all')
    args = cli.parse_args()
    support = runpy.run_path(str(ROOT / '.github/scripts/test-db-worker-cleanup.py'))
    queue = support['QUEUE'].replace('    void WaitAndPop(T& value) {', r'''
    std::atomic<unsigned> emptyChecks{0};
    bool rejectPush = false;
    bool Empty() { ++emptyChecks; return ActualProducerConsumerQueue<T>::Empty(); }
    void Push(T const& value) {
        if (rejectPush) throw std::runtime_error("injected queue allocation failure");
        ActualProducerConsumerQueue<T>::Push(value);
    }
    void WaitAndPop(T& value) {''').replace('#include <functional>', '#include <functional>\n#include <stdexcept>')
    directory = args.source_root / 'src/common/Database'
    completion = directory / 'DatabaseTaskCompletion.h'
    source = (directory / 'DatabaseWorkerPool.h').read_text(encoding='latin-1')
    program = '#define HAS_COMPLETION ' + str(int(completion.exists())) + '\n' + PREFIX
    program += function(source, 'void WaitExecution()') + '\n' + function(source, 'void Enqueue(SQLOperation* op)') + TEST
    with tempfile.TemporaryDirectory(prefix='felsoria-db-completion-') as name:
        tmp = Path(name)
        for f in ['DatabaseWorker.cpp', 'DatabaseWorker.h', 'SQLOperation.h']:
            shutil.copyfile(directory / f, tmp / f)
        if completion.exists():
            shutil.copyfile(completion, tmp / completion.name)
        shutil.copyfile(args.source_root / 'src/common/Threading/ProducerConsumerQueue.h', tmp / 'ActualProducerConsumerQueue.h')
        fixtures = {'ProducerConsumerQueue.h': queue, 'cds/init.h': support['CDS'],
                    'cds/gc/hp.h': '#pragma once\n', 'Define.h': '#pragma once\n',
                    'DatabaseEnv.h': '#pragma once\n', 'MySQLThreading.h': '#pragma once\n',
                    'MySQLConnection.h': '#pragma once\nclass MySQLConnection {};\n',
                    'QueryResult.h': '#pragma once\n#include <cstddef>\nclass ResultSet; class PreparedResultSet;\n',
                    'test.cpp': program}
        for f, text in fixtures.items():
            path = tmp / f
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        executable = tmp / 'completion'
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + ['-I', str(tmp), str(tmp / 'DatabaseWorker.cpp'),
                                 str(tmp / 'test.cpp'), '-o', str(executable)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable), args.case], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
