#!/usr/bin/env python3
"""Exercise production ScheduleReset with the production recursive mutex.

Only the surrounding manager/event types and logging are test fixtures. Each
scenario runs in a separate process with a timeout so a leaked lock fails the
test instead of hanging CI. This does not replace dungeon integration testing.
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
    source = (root / 'src/server/game/Instances/InstanceSaveMgr.cpp').read_text(encoding='latin-1')
    schedule = function(source, 'void InstanceSaveManager::ScheduleReset(')
    equality = function(source, 'bool InstanceSaveManager::InstResetEvent::operator==')
    return r'''
#include "safe_ptr.h"
#include <cassert>
#include <chrono>
#include <ctime>
#include <future>
#include <iostream>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <utility>

static unsigned missingEvents = 0;
#define TC_LOG_ERROR(...) (++missingEvents)

struct InstanceSaveManager {
    struct InstResetEvent {
        unsigned type, mapid, instanceId;
        bool operator==(InstResetEvent const& other) const;
    };
    using ResetTimeQueue = std::multimap<time_t, InstResetEvent>;
    ResetTimeQueue m_resetTimeQueue;
    sf::contention_free_shared_mutex<> _resetTimeLock;
    void ScheduleReset(bool add, time_t time, InstResetEvent event);
};
''' + equality + '\n' + schedule + r'''

int main(int argc, char** argv) {
    assert(argc == 2);
    std::string const scenario = argv[1];
    InstanceSaveManager manager;
    InstanceSaveManager::InstResetEvent const first{0, 33, 100};
    InstanceSaveManager::InstResetEvent const survivor{0, 33, 200};
    manager.ScheduleReset(true, 10, first);
    manager.ScheduleReset(true, 20, survivor);

    if (scenario == "exact") {
        manager.ScheduleReset(false, 10, first);
        assert(manager.m_resetTimeQueue.size() == 1);
        assert(manager.m_resetTimeQueue.begin()->second == survivor);
    } else if (scenario == "fallback") {
        manager.ScheduleReset(false, 99, first);
        assert(manager.m_resetTimeQueue.size() == 1);
        assert(manager.m_resetTimeQueue.begin()->second == survivor);
    } else if (scenario == "missing") {
        manager.ScheduleReset(false, 10, {0, 33, 999});
        assert(manager.m_resetTimeQueue.size() == 2);
        assert(missingEvents == 1);
    } else if (scenario == "recursive") {
        std::promise<void> attempted, entered;
        auto attemptedFuture = attempted.get_future();
        auto enteredFuture = entered.get_future();
        std::thread worker;
        {
            // ScheduleReset must release only its own recursive lock level.
            std::lock_guard<decltype(manager._resetTimeLock)> outer(manager._resetTimeLock);
            manager.ScheduleReset(false, 10, first);
            worker = std::thread([&] {
                attempted.set_value();
                manager.ScheduleReset(true, 30, {0, 33, 300});
                entered.set_value();
            });
            attemptedFuture.wait();
            assert(enteredFuture.wait_for(std::chrono::milliseconds(25)) == std::future_status::timeout);
        }
        worker.join();
        assert(enteredFuture.wait_for(std::chrono::seconds(0)) == std::future_status::ready);
        assert(manager.m_resetTimeQueue.size() == 2);
        std::cout << "PASS recursive outer lock is retained and then released\n";
        return 0;
    } else {
        assert(scenario == "add");
    }

    // Same-thread re-entry would hide this bug because the mutex is recursive.
    auto const before = manager.m_resetTimeQueue.size();
    std::thread other([&] {
        manager.ScheduleReset(true, 30, {0, 33, 300});
    });
    other.join();
    assert(manager.m_resetTimeQueue.size() == before + 1);
    assert(missingEvents == (scenario == "missing" ? 1u : 0u));
    std::cout << "PASS " << scenario << ": another thread acquires the reset lock\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', choices=['add', 'exact', 'fallback', 'missing', 'recursive'])
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-reset-lock-') as tmp:
        source = Path(tmp) / 'reset-lock.cpp'
        binary = Path(tmp) / 'reset-lock'
        source.write_text(program(args.source_root))
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        # Keep legacy header warnings outside the scope of this lock regression.
        command += ['-isystem', str(args.source_root / 'src/common/Utilities'), str(source), '-o', str(binary)]
        subprocess.run(command, check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        for scenario in ([args.case] if args.case else ['add', 'exact', 'fallback', 'missing', 'recursive']):
            try:
                subprocess.run([str(binary), scenario], env=env, check=True, timeout=5)
            except subprocess.TimeoutExpired as error:
                raise SystemExit('FAIL ' + scenario + ': reset lock remains owned after ScheduleReset returned') from error


if __name__ == '__main__':
    main()
