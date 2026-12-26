#!/usr/bin/env python3
"""Exercise the production signal-thread owner with a deterministic service model.

No OS signal is sent. The model tests independent dispatch while network workers
are blocked, and thread cleanup on normal/early exit. Real Boost/Windows wiring
is compiled by the full Windows job.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

TEST = r'''
#include "ServerSignalThread.h"
#include "DatabaseReconnectControl.h"
#include <cassert>
#include <functional>
#include <future>
#include <queue>
#include <vector>
#include <iostream>
using namespace std::chrono;
struct Service {
    std::mutex mutex;
    std::condition_variable changed;
    std::queue<std::function<void()>> jobs;
    bool stopped=false;
    std::atomic<int> running{0};
    void post(std::function<void()> job) { std::lock_guard<std::mutex> l(mutex); jobs.push(job); changed.notify_one(); }
    void stop() { std::lock_guard<std::mutex> l(mutex); stopped=true; changed.notify_all(); }
    void run() {
        ++running;
        std::unique_lock<std::mutex> l(mutex);
        while (!stopped) {
            changed.wait(l,[&] { return stopped || !jobs.empty(); });
            if (stopped) break;
            auto job=jobs.front(); jobs.pop(); l.unlock(); job(); l.lock();
        }
        --running;
    }
};
void cycle() {
    Service network, signals;
    DatabaseReconnectControl database;
    std::atomic<int> blocked{0};
    for (int i=0;i<2;++i) network.post([&] { ++blocked; assert(database.WaitForRetry(hours(1))); });
    std::thread a([&] { network.run(); }),b([&] { network.run(); });
    auto deadline=steady_clock::now()+seconds(3);
    while (blocked<2 && steady_clock::now()<deadline) std::this_thread::yield();
    assert(blocked==2);
    std::promise<void> dispatched;
    {
        ServerSignalThread<Service> owner(signals);
        signals.post([&] { database.RequestStop(); network.stop(); dispatched.set_value(); });
        assert(dispatched.get_future().wait_for(seconds(1))==std::future_status::ready);
        owner.Stop(); owner.Stop(); // Idempotent join; the signal service is not the blocked network service.
    }
    a.join(); b.join();
    assert(signals.running==0 && network.running==0);
}
void earlyReturn(Service& signals) { ServerSignalThread<Service> owner(signals); }
int main() {
    for (int i=0;i<100;++i) cycle();
    Service signals;
    earlyReturn(signals);
    assert(signals.running==0 && signals.stopped);
    std::cout << "PASS signal-thread owner: independent dispatch past two blocked network workers, 100 cycles, early exit and repeated Stop\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    # The former signal wait kept the network executor alive during DB startup.
    # Its replacement must be registered before any network run thread starts.
    for server in ['worldserver', 'bnetserver']:
        source = (ROOT / 'src/server' / server / 'Main.cpp').read_text()
        assert source.index('boost::asio::io_service::work networkWork(_ioService);') < source.index('std::vector<std::thread> threadPool;')
    with tempfile.TemporaryDirectory(prefix='felsoria-signal-owner-') as name:
        tmp = Path(name)
        for directory, header in [('Utilities', 'ServerSignalThread.h'), ('Database', 'DatabaseReconnectControl.h')]:
            shutil.copyfile(ROOT / 'src/common' / directory / header, tmp / header)
        (tmp / 'test.cpp').write_text(TEST)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        binary = tmp / 'signals'
        subprocess.run(command + ['-I', str(tmp), str(tmp / 'test.cpp'), '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(binary)], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
