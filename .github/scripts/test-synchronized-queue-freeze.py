#!/usr/bin/env python3
"""Local queue/pool shutdown regression, with no sockets or database.

The gap test substitutes only condition_variable's type in a copied production
header to pause after a false predicate and before atomic unlock/wait. The
native tests use the unmodified header and all three production pool sources;
only the CDS thread registration API is an instrumented fixture.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

GAP = r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <future>
#include <iostream>
#include <mutex>
#include <thread>
using namespace std::chrono;
std::promise<void> gapReady, releaseGap;
std::shared_future<void> gapRelease = releaseGap.get_future().share();
std::atomic<bool> armed{true};
class ControlledConditionVariable {
public:
 template<class Predicate> void wait(std::unique_lock<std::mutex>& lock, Predicate predicate) {
  while (!predicate()) {
   if (armed.exchange(false)) { gapReady.set_value(); gapRelease.wait(); }
   native.wait(lock);
  }
 }
 void notify_all() { native.notify_all(); }
 void notify_one() { native.notify_one(); }
 static ControlledConditionVariable* active;
 ControlledConditionVariable() { active = this; }
private:
 std::condition_variable native;
};
ControlledConditionVariable* ControlledConditionVariable::active = nullptr;
#include "GapQueue.hpp"
int main() {
 Trinity::SynchronizedQueue<int> queue;
 std::promise<bool> popResult;
 auto popped = popResult.get_future();
 auto atGap = gapReady.get_future();
 std::thread consumer([&] { int value = 0; popResult.set_value(queue.pop(value)); });
 if (atGap.wait_for(seconds(5)) != std::future_status::ready) std::_Exit(2);
 std::promise<void> freezeEntered, freezeFinished;
 auto entered = freezeEntered.get_future(), finished = freezeFinished.get_future();
 std::thread stopper([&] { freezeEntered.set_value(); queue.freeze(); freezeFinished.set_value(); });
 entered.wait();
 // Fixed freeze cannot finish while the consumer still holds the queue mutex.
 bool prematureFreeze = finished.wait_for(milliseconds(200)) == std::future_status::ready;
 releaseGap.set_value();
 bool woke = popped.wait_for(seconds(2)) == std::future_status::ready;
 if (!woke) {
  // Test-only cleanup for the old header after its notification was lost.
  ControlledConditionVariable::active->notify_all();
  if (popped.wait_for(seconds(2)) != std::future_status::ready) std::_Exit(2);
 }
 bool result = popped.get();
 consumer.join(); stopper.join();
 if (prematureFreeze || !woke || result) {
  std::cerr << "FAIL freeze publication/notification gap; cleanup joined both test threads\n";
  return 1;
 }
 std::cout << "PASS controlled predicate/wait gap: freeze waits for mutex, pop wakes false\n";
}
'''

NATIVE = r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#include "SynchronizedQueue.hpp"
#include "ThreadPoolMgr.hpp"
#include "AchievPoolMgr.hpp"
#include "ThreadPoolMap.hpp"
std::atomic<int> fixtureAttached{0}, fixtureDetached{0};
class Countdown {
 std::mutex mutex;
 std::condition_variable ready;
 int left;
public:
 explicit Countdown(int n) : left(n) { }
 void done() { std::lock_guard<std::mutex> lock(mutex); if (!--left) ready.notify_all(); }
 void wait() { std::unique_lock<std::mutex> lock(mutex); assert(ready.wait_for(lock, std::chrono::seconds(10), [&] { return left == 0; })); }
};
void semantics() {
 Trinity::SynchronizedQueue<int> queue;
 int value = -1;
 assert(!queue.try_pop(value) && value == -1 && !queue.frozen());
 for (int i = 0; i < 10; ++i) assert(queue.push(i));
 for (int i = 0; i < 10; ++i) { assert(queue.pop(value)); assert(value == i); }
 assert(queue.push(41)); queue.freeze(); queue.freeze();
 assert(queue.frozen() && !queue.push(99) && !queue.pop(value));
 // Existing explicit-drain semantics survive freeze.
 assert(queue.try_pop(value) && value == 41 && !queue.try_pop(value));
 Trinity::SynchronizedQueue<std::unique_ptr<int>> owning;
 assert(owning.push(std::unique_ptr<int>(new int(7))));
 std::unique_ptr<int> item;
 assert(owning.pop(item) && *item == 7); owning.freeze();
}
void emptyStops() {
 for (int cycle = 0; cycle < 100; ++cycle) {
  Trinity::SynchronizedQueue<int> queue;
  std::vector<std::thread> consumers;
  for (int i = 0; i < 8; ++i) consumers.emplace_back([&] { int value = 0; assert(!queue.pop(value)); });
  // Both already-sleeping and not-yet-entered workers must exit.
  std::thread first([&] { queue.freeze(); });
  std::thread second([&] { queue.freeze(); });
  first.join(); second.join();
  for (auto& thread : consumers) thread.join();
 }
}
void concurrentDelivery() {
 constexpr int producers = 8, perProducer = 1000, total = producers * perProducer;
 Trinity::SynchronizedQueue<int> queue;
 std::vector<std::atomic<int>> seen(total);
 for (auto& value : seen) value.store(0);
 Countdown delivered(total);
 std::vector<std::thread> workers, senders;
 for (int i = 0; i < 8; ++i) workers.emplace_back([&] { int value; while (queue.pop(value)) { assert(value >= 0 && value < total); ++seen[value]; delivered.done(); } });
 for (int p = 0; p < producers; ++p) senders.emplace_back([&, p] { for (int i = 0; i < perProducer; ++i) assert(queue.push(p * perProducer + i)); });
 for (auto& thread : senders) thread.join();
 delivered.wait(); queue.freeze();
 for (auto& thread : workers) thread.join();
 for (auto& value : seen) assert(value.load() == 1);
}
template<class Pool> void poolLifecycle(Pool& pool) {
 std::atomic<int> ran{0};
 pool.start(4);
 for (int batch = 0; batch < 4; ++batch) {
  for (int i = 0; i < 100; ++i) pool.schedule([&] { ++ran; });
  pool.wait(); assert(ran == (batch + 1) * 100);
 }
 pool.stop(); pool.stop();
 pool.schedule([&] { assert(false); }); // stopped pool rejects later work
 assert(ran == 400);
}
int main() {
 semantics(); emptyStops(); concurrentDelivery();
 poolLifecycle(*Trinity::ThreadPoolMgr::instance());
 poolLifecycle(*Trinity::AchievPoolMgr::instance());
 for (int cycle = 0; cycle < 50; ++cycle) { ThreadPoolMap pool; poolLifecycle(pool); }
 assert(fixtureAttached == 208 && fixtureDetached == fixtureAttached);
 std::cout << "PASS native queue: FIFO, ownership, freeze/drain, 100 repeated stops, 8000 exact deliveries; all three real pools and 50 map pool lifecycles, 208 balanced CDS registrations\n";
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sanitizer = parser.add_mutually_exclusive_group()
    sanitizer.add_argument('--sanitizers', action='store_true')
    sanitizer.add_argument('--thread-sanitizer', action='store_true')
    parser.add_argument('--queue-header', type=Path, help='Alternative saved header for baseline comparison')
    parser.add_argument('--only-gap', action='store_true')
    args = parser.parse_args()
    header = args.queue_header or ROOT / 'src/common/Threading/SynchronizedQueue.hpp'
    source = header.read_text()
    assert source.count('std::condition_variable waitCond_;') == 1
    with tempfile.TemporaryDirectory(prefix='felsoria-queue-freeze-') as name:
        tmp = Path(name)
        (tmp / 'SynchronizedQueue.hpp').write_bytes(header.read_bytes())
        (tmp / 'GapQueue.hpp').write_text(source.replace('std::condition_variable waitCond_;', 'ControlledConditionVariable waitCond_;'))
        (tmp / 'gap.cpp').write_text(GAP)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread', '-I', str(tmp)]
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        if args.thread_sanitizer:
            command += ['-fsanitize=thread', '-fno-omit-frame-pointer']
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        env.setdefault('TSAN_OPTIONS', 'halt_on_error=1')
        subprocess.run(command + [str(tmp / 'gap.cpp'), '-o', str(tmp / 'gap')], check=True)
        subprocess.run([str(tmp / 'gap')], env=env, check=True, timeout=15)
        if args.only_gap:
            return
        sources = []
        for folder, stem in [('src/common/Threading', 'ThreadPoolMgr'), ('src/common/Threading', 'AchievPoolMgr'), ('src/server/game/Maps', 'ThreadPoolMap')]:
            for suffix in ['.hpp', '.cpp']:
                shutil.copyfile(ROOT / folder / (stem + suffix), tmp / (stem + suffix))
            sources.append(str(tmp / (stem + '.cpp')))
        (tmp / 'fixture-cds.h').write_text('#pragma once\n#include <atomic>\nextern std::atomic<int> fixtureAttached, fixtureDetached;\nnamespace cds { namespace threading { struct Manager { static void attachThread(){++fixtureAttached;} static void detachThread(){++fixtureDetached;} }; } }\n')
        for stub in ['cds/init.h', 'cds/gc/hp.h']:
            p = tmp / stub
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('#include "fixture-cds.h"\n')
        (tmp / 'native.cpp').write_text(NATIVE)
        subprocess.run(command + [str(tmp / 'native.cpp'), *sources, '-o', str(tmp / 'native')], check=True)
        subprocess.run([str(tmp / 'native')], env=env, check=True, timeout=60)


if __name__ == '__main__':
    main()
