#!/usr/bin/env python3
"""Compile the actual scheduler with small Common/Random/Errors adapters.

No server, database, network input or scheduler source rewriting is used.
The optional/type adapters replace broad core dependencies, not queue logic.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

COMMON = r'''
#pragma once
#include <algorithm>
#include <cstdint>
#include <experimental/optional>
#include <functional>
using uint32 = std::uint32_t;
template<class T> using Optional = std::experimental::optional<T>;
namespace boost { constexpr auto none = std::experimental::nullopt; }
'''

RANDOM = r'''
#pragma once
#include <cstdint>
inline std::uint32_t urand(std::uint32_t minimum, std::uint32_t) { return minimum; }
'''

TEST = r'''
#include "TaskScheduler.h"
#include <cassert>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std::chrono;

struct Token { };
struct Observation {
    std::weak_ptr<Token> token;
    int calls = 0;
};
struct CancelAndObserve {
    TaskScheduler* scheduler;
    Observation* observation;
    std::shared_ptr<Token> token;
    void operator()() const {
        // Save non-owning pointers before cancellation, without retaining token.
        auto* owner = scheduler;
        auto* result = observation;
        owner->CancelAll();
        // Fail before Dispatch returns to its pop on the original implementation.
        if (result->token.expired())
            throw std::logic_error("running callback lost its captured owner during CancelAll");
        ++result->calls;
    }
};

void ownership() {
    TaskScheduler scheduler;
    Observation observation;
    auto token = std::make_shared<Token>();
    observation.token = token;
    scheduler.Async(CancelAndObserve{&scheduler, &observation, token});
    token.reset();
    assert(!observation.token.expired());
    scheduler.Update(0);
    assert(observation.calls == 1 && observation.token.expired());
}

void fifo() {
    TaskScheduler scheduler;
    std::vector<int> order;
    scheduler.Async([&] { order.push_back(1); scheduler.Async([&] { order.push_back(4); }); });
    scheduler.Async([&] { order.push_back(2); });
    scheduler.Schedule(milliseconds(0), [&](TaskContext) { order.push_back(5); });
    scheduler.Async([&] { order.push_back(3); });
    scheduler.Update(0, [&] { order.push_back(6); });
    assert((order == std::vector<int>{1, 2, 3, 4, 5, 6}));
    scheduler.Update(0);
    assert(order.size() == 6);
}

void cancellation() {
    TaskScheduler scheduler;
    int calls = 0, success = 0;
    scheduler.Async([&] { ++calls; scheduler.CancelAll(); });
    scheduler.Async([] { throw std::logic_error("cancelled async executed"); });
    scheduler.Schedule(milliseconds(0), [](TaskContext) { throw std::logic_error("cancelled timer executed"); });
    scheduler.Update(0, [&] { ++success; });
    assert(calls == 1 && success == 1);
    scheduler.Update(0);
    assert(calls == 1);
}

void replacement() {
    TaskScheduler scheduler;
    std::vector<int> order;
    scheduler.Async([&] {
        order.push_back(1);
        scheduler.CancelAll();
        scheduler.Async([&] { order.push_back(2); });
        scheduler.Async([&] { order.push_back(3); });
        scheduler.Schedule(milliseconds(0), [&](TaskContext) { order.push_back(4); });
    });
    scheduler.Async([] { throw std::logic_error("old pending task survived CancelAll"); });
    scheduler.Update(0);
    assert((order == std::vector<int>{1, 2, 3, 4}));
}

void nestedUpdate() {
    TaskScheduler scheduler;
    std::vector<int> order;
    scheduler.Async([&] {
        order.push_back(1);
        scheduler.Update(0);
        order.push_back(4);
    });
    scheduler.Async([&] { order.push_back(2); });
    scheduler.Async([&] { order.push_back(3); });
    scheduler.Update(0);
    assert((order == std::vector<int>{1, 2, 3, 4}));
}

void validator() {
    bool ready = false;
    TaskScheduler scheduler([&] { return ready; });
    int calls = 0, success = 0;
    scheduler.Async([&] { ++calls; ready = false; });
    scheduler.Async([&] { ++calls; });
    scheduler.Update(0, [&] { ++success; });
    assert(calls == 0 && success == 0);
    ready = true;
    scheduler.Update(0, [&] { ++success; });
    assert(calls == 1 && success == 0);
    ready = true;
    scheduler.Update(0, [&] { ++success; });
    assert(calls == 2 && success == 1);
}

void groupsAndTimers() {
    TaskScheduler scheduler;
    int repeats = 0, cancelled = 0, delayed = 0;
    scheduler.Schedule(milliseconds(5), 1u, [&](TaskContext context) {
        ++repeats;
        if (context.GetRepeatCounter() < 2) context.Repeat();
    });
    scheduler.Schedule(milliseconds(5), 2u, [&](TaskContext) { ++cancelled; });
    scheduler.Schedule(milliseconds(5), 3u, [&](TaskContext) { ++delayed; });
    scheduler.Async([&] { scheduler.CancelGroup(2u); scheduler.DelayGroup(3u, milliseconds(10)); });
    scheduler.Update(5);
    assert(repeats == 1 && cancelled == 0 && delayed == 0);
    scheduler.Update(10);
    assert(repeats == 3 && cancelled == 0 && delayed == 1);
}

void exceptionOwnership() {
    TaskScheduler scheduler;
    auto token = std::make_shared<Token>();
    std::weak_ptr<Token> weak = token;
    int following = 0;
    scheduler.Async([token] { throw std::runtime_error("expected callback exception"); });
    token.reset();
    scheduler.Async([&] { ++following; });
    bool propagated = false;
    try { scheduler.Update(0); }
    catch (std::runtime_error const&) { propagated = true; }
    assert(propagated && weak.expired() && following == 0);
    scheduler.Update(0);
    assert(following == 1); // consumed failing callback is not invoked twice
}

void pendingDestruction() {
    std::weak_ptr<Token> weak;
    {
        TaskScheduler scheduler;
        auto token = std::make_shared<Token>();
        weak = token;
        scheduler.Async([token] { });
        token.reset();
        assert(!weak.expired());
    }
    assert(weak.expired());
}

void repetitions() {
    TaskScheduler scheduler;
    for (int i = 0; i < 1000; ++i) {
        int calls = 0;
        auto token = std::make_shared<Token>();
        std::weak_ptr<Token> weak = token;
        scheduler.Async([&, token] {
            scheduler.CancelAll();
            assert(!weak.expired());
            ++calls;
            scheduler.Async([&] { ++calls; });
        });
        token.reset();
        scheduler.Async([] { throw std::logic_error("cancelled repeated task executed"); });
        scheduler.Update(0);
        assert(calls == 2 && weak.expired());
    }
}

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string(argv[1]) == "ownership") {
            ownership();
            std::cout << "PASS running Async callback retains captured owner\n";
            return 0;
        }
        ownership(); fifo(); cancellation(); replacement(); nestedUpdate();
        validator(); groupsAndTimers(); exceptionOwnership(); pendingDestruction(); repetitions();
        std::cout << "PASS 10 scheduler cases, including 1000 repeated cancel/requeue lifecycles\n";
    } catch (std::exception const& error) {
        std::cerr << "FAIL scheduler invariant: " << error.what() << '\n';
        return 1;
    }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sanitizers', action='store_true')
    parser.add_argument('--source', type=Path, help='Alternative scheduler cpp, for saved-baseline checks')
    parser.add_argument('--only-ownership', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-scheduler-async-') as name:
        temporary = Path(name)
        source = args.source or ROOT / 'src/common/Utilities/TaskScheduler.cpp'
        shutil.copyfile(source, temporary / 'TaskScheduler.cpp')
        shutil.copyfile(ROOT / 'src/common/Utilities/TaskScheduler.h', temporary / 'TaskScheduler.h')
        (temporary / 'Common.h').write_text(COMMON)
        (temporary / 'Random.h').write_text(RANDOM)
        (temporary / 'Errors.h').write_text('#pragma once\n#include <cassert>\n#define ASSERT(condition) assert(condition)\n')
        (temporary / 'test.cpp').write_text(TEST)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-D_GLIBCXX_ASSERTIONS', '-I', str(temporary)]
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        executable = temporary / 'scheduler-test'
        subprocess.run(command + [str(temporary / 'TaskScheduler.cpp'), str(temporary / 'test.cpp'), '-o', str(executable)], check=True)
        environment = os.environ.copy()
        environment.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        arguments = [str(executable)]
        if args.only_ownership:
            arguments.append('ownership')
        subprocess.run(arguments, check=True, env=environment, timeout=30)


if __name__ == '__main__':
    main()
