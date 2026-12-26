#!/usr/bin/env python3
"""Exercise the full FunctionProcessor source with only a Define.h type adapter.

One owner thread consumes the active list. Producers may enqueue work and
observers may inspect SizeQueue concurrently; no server or network is used.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

DEFINE = r'''
#pragma once
#include <atomic>
#include <cstdint>
#include <functional>
#include <mutex>
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
'''

TEST = r'''
#include "FunctionProcessor.h"
#include <cassert>
#include <chrono>
#include <future>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
using namespace std::chrono;

class Probe : public FunctionProcessor {
public:
    std::unique_lock<std::recursive_mutex> HoldQueueLock() {
        return std::unique_lock<std::recursive_mutex>(m_queue_lock);
    }
};

void lockContract(bool sizeQuery) {
    Probe processor;
    auto lock = processor.HoldQueueLock();
    std::promise<void> entered;
    auto started = entered.get_future();
    auto worker = std::async(std::launch::async, [&] {
        entered.set_value();
        if (sizeQuery) assert(processor.SizeQueue() == 0);
        else processor.AddFunctionsFromQueue();
    });
    started.wait();
    bool returnedWithoutLock = worker.wait_for(milliseconds(100)) == std::future_status::ready;
    lock.unlock();
    if (worker.wait_for(seconds(5)) != std::future_status::ready)
        std::terminate();
    worker.get();
    if (returnedWithoutLock)
        throw std::logic_error(sizeQuery ? "SizeQueue bypassed the queue mutex" : "empty drain bypassed the queue mutex");
    // The existing recursive-lock contract must also survive const queries.
    auto held = processor.HoldQueueLock();
    FunctionProcessor const& constant = processor;
    assert(constant.SizeQueue() == 0);
}

void orderingAndTiming() {
    FunctionProcessor processor;
    std::vector<int> seen;
    assert(processor.Empty() && processor.Size() == 0 && processor.SizeQueue() == 0);
    processor.AddDelayedEvent(20, [&] { seen.push_back(3); });
    processor.AddDelayedEvent(10, [&] { seen.push_back(1); });
    processor.AddDelayedEvent(10, [&] { seen.push_back(2); });
    assert(processor.Empty() && processor.SizeQueue() == 3);
    processor.Update(9);
    assert(seen.empty() && processor.Size() == 3 && processor.SizeQueue() == 0);
    processor.Update(1);
    assert((seen == std::vector<int>{1, 2}));
    assert(processor.CalculateTime(5) == 15 && processor.Size() == 1);
    processor.Update(10);
    assert((seen == std::vector<int>{1, 2, 3}));
    assert(processor.Empty());
}

void callbackAdmission() {
    FunctionProcessor processor;
    std::vector<int> seen;
    processor.AddDelayedEvent(0, [&] {
        seen.push_back(1);
        // A different producer can enqueue while the callback is running.
        auto producer = std::async(std::launch::async, [&] {
            processor.AddDelayedEvent(0, [&] { seen.push_back(3); });
            assert(processor.SizeQueue() == 1);
        });
        if (producer.wait_for(seconds(5)) != std::future_status::ready)
            std::terminate();
        producer.get();
    });
    processor.AddDelayedEvent(0, [&] { seen.push_back(2); });
    processor.Update(0);
    assert((seen == std::vector<int>{1, 2}) && processor.SizeQueue() == 1);
    processor.Update(0);
    assert((seen == std::vector<int>{1, 2, 3}));
}

void cancellationAndLifetime() {
    std::weak_ptr<int> cancelled, pending;
    {
        FunctionProcessor processor;
        auto token = std::make_shared<int>(1);
        cancelled = token;
        processor.AddDelayedEvent(100, [token] { throw std::logic_error("cancelled callback ran"); });
        token.reset();
        processor.Update(1);
        processor.AddDelayedEvent(0, [] { throw std::logic_error("pending cancelled callback ran"); });
        processor.KillAllFunctions();
        assert(!cancelled.expired()); // existing cancellation is deferred
        processor.Update(1);
        assert(cancelled.expired() && processor.Empty() && processor.SizeQueue() == 0);
        auto later = std::make_shared<int>(2);
        pending = later;
        processor.AddDelayedEvent(100, [later] { });
        later.reset();
        assert(!pending.expired());
    }
    assert(pending.expired());
}

void concurrentDelivery() {
    constexpr int producers = 8, each = 1000, total = producers * each;
    FunctionProcessor processor;
    FunctionProcessor const& constant = processor;
    std::atomic<bool> go{false}, stopObservers{false};
    std::atomic<int> producersDone{0};
    std::vector<int> seen(total, 0); // only the owner thread reads/writes this
    int completed = 0;
    std::vector<std::thread> senders, observers;
    for (int p = 0; p < producers; ++p) senders.emplace_back([&, p] {
        while (!go.load(std::memory_order_acquire)) std::this_thread::yield();
        for (int i = 0; i < each; ++i) {
            int id = p * each + i;
            processor.AddFunction([&, id] { ++seen[id]; ++completed; }, 0);
            if (i % 16 == 0) std::this_thread::yield();
        }
        ++producersDone;
    });
    for (int i = 0; i < 2; ++i) observers.emplace_back([&] {
        while (!go.load(std::memory_order_acquire)) std::this_thread::yield();
        while (!stopObservers.load(std::memory_order_acquire)) {
            assert(constant.SizeQueue() <= total);
            std::this_thread::yield();
        }
    });
    go.store(true, std::memory_order_release);
    auto deadline = steady_clock::now() + seconds(20);
    while ((producersDone != producers || completed != total) && steady_clock::now() < deadline) {
        processor.Update(0);
        std::this_thread::yield();
    }
    for (auto& sender : senders) sender.join();
    processor.Update(0);
    stopObservers.store(true, std::memory_order_release);
    for (auto& observer : observers) observer.join();
    assert(completed == total && processor.Empty() && constant.SizeQueue() == 0);
    for (auto value : seen) assert(value == 1);
}

void repeatedLifecycle() {
    for (int cycle = 0; cycle < 200; ++cycle) {
        FunctionProcessor processor;
        int completed = 0;
        auto token = std::make_shared<int>(cycle);
        std::weak_ptr<int> weak = token;
        for (int i = 0; i < 5; ++i)
            processor.AddDelayedEvent(0, [&, token] { ++completed; });
        token.reset();
        processor.Update(0);
        assert(completed == 5 && weak.expired());
        assert(processor.Empty() && processor.SizeQueue() == 0);
    }
}

int main(int argc, char** argv) {
    try {
        std::string mode = argc > 1 ? argv[1] : "all";
        if (mode == "empty-lock") lockContract(false);
        else if (mode == "size-lock") lockContract(true);
        else if (mode == "concurrent") concurrentDelivery();
        else {
            lockContract(false); lockContract(true); orderingAndTiming();
            callbackAdmission(); cancellationAndLifetime(); concurrentDelivery(); repeatedLifecycle();
        }
        std::cout << "PASS FunctionProcessor " << mode << ": queue locking, 8000 exact deliveries, 200 lifecycles when all selected\n";
    } catch (std::exception const& error) {
        std::cerr << "FAIL FunctionProcessor: " << error.what() << '\n';
        return 1;
    }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sanitizers', action='store_true')
    group.add_argument('--thread-sanitizer', action='store_true')
    parser.add_argument('--source-directory', type=Path, help='Saved directory containing original cpp/header')
    parser.add_argument('--case', choices=['all', 'empty-lock', 'size-lock', 'concurrent'], default='all')
    args = parser.parse_args()
    source = args.source_directory or ROOT / 'src/common/Utilities'
    with tempfile.TemporaryDirectory(prefix='felsoria-function-queue-') as name:
        temporary = Path(name)
        for filename in ['FunctionProcessor.cpp', 'FunctionProcessor.h']:
            shutil.copyfile(source / filename, temporary / filename)
        (temporary / 'Define.h').write_text(DEFINE)
        (temporary / 'test.cpp').write_text(TEST)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread', '-I', str(temporary)]
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        if args.thread_sanitizer:
            command += ['-fsanitize=thread', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie']
        executable = temporary / 'processor-test'
        subprocess.run(command + [str(temporary / 'FunctionProcessor.cpp'), str(temporary / 'test.cpp'), '-o', str(executable)], check=True)
        environment = os.environ.copy()
        environment.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        environment.setdefault('TSAN_OPTIONS', 'halt_on_error=1')
        subprocess.run([str(executable), args.case], check=True, env=environment, timeout=40)


if __name__ == '__main__':
    main()
