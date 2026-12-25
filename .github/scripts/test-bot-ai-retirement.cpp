#include "FelsoriaDeferredBotAI.h"
#include <atomic>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <thread>
#include <vector>

struct TestClock
{
    using duration = std::chrono::milliseconds;
    using time_point = std::chrono::time_point<TestClock, duration>;
    static std::atomic<std::int64_t> tick;
    static time_point now() { return time_point(duration(tick.load())); }
};
std::atomic<std::int64_t> TestClock::tick{0};

struct TestAI
{
    static std::atomic<int> alive;
    static std::atomic<int> destroyed;
    bool* insideCall;
    explicit TestAI(bool* inCall = nullptr) : insideCall(inCall) { ++alive; }
    ~TestAI()
    {
        assert(!insideCall || !*insideCall);
        --alive;
        ++destroyed;
    }
};
std::atomic<int> TestAI::alive{0};
std::atomic<int> TestAI::destroyed{0};

void retire(EventProcessor& events, TestAI* ai)
{
    Felsoria::RetireBotAI<TestAI, TestClock>(events, ai);
}

void delayAndOverdue()
{
    for (std::int64_t start : {std::int64_t(0), std::int64_t(UINT32_MAX) - 2})
    {
        TestClock::tick = start;
        EventProcessor events;
        retire(events, new TestAI);
        events.Update(0);
        TestClock::tick = start + 4999;
        events.Update(4999);
        assert(TestAI::alive == 1);
        TestClock::tick = start + 5001;
        events.Update(2);
        assert(TestAI::alive == 0);
    }
    TestClock::tick = 0;
    EventProcessor events;
    retire(events, new TestAI);
    TestClock::tick = 60000;
    events.Update(60000);
    assert(TestAI::alive == 0); // A missed manager tick must not strand the AI.
}

void cleanupInsideOldAI()
{
    for (bool firstEventTick : {false, true})
    {
        TestClock::tick = 0;
        bool insideCall = true;
        EventProcessor events;
        retire(events, new TestAI(&insideCall));
        if (firstEventTick)
            events.Update(0);
        events.KillAllEvents(false); // Native teleport/logout cleanup.
        assert(TestAI::alive == 1); // Must not delete the AI executing this cleanup.
        insideCall = false;
        TestClock::tick = 10000;
        events.Update(10000);
        assert(TestAI::alive == 0);
    }
}

void ownerDestructionAndChurn()
{
    TestClock::tick = 0;
    {
        EventProcessor events;
        retire(events, nullptr);
        for (int i = 0; i < 10000; ++i)
            retire(events, new TestAI);
        // Final destruction must drain both not-yet-dispatched and scheduled events.
    }
    assert(TestAI::alive == 0);
    {
        EventProcessor events;
        for (int i = 0; i < 10000; ++i)
            retire(events, new TestAI);
        events.Update(0);
    }
    assert(TestAI::alive == 0);
}

void concurrentProducers()
{
    TestClock::tick = 0;
    EventProcessor events;
    std::atomic<bool> stop{false};
    std::thread owner([&]
    {
        while (!stop.load())
        {
            events.Update(1);
            std::this_thread::yield();
        }
    });
    std::vector<std::thread> producers;
    for (int worker = 0; worker < 8; ++worker)
        producers.emplace_back([&]
        {
            for (int i = 0; i < 1000; ++i)
                retire(events, new TestAI);
        });
    for (auto& thread : producers)
        thread.join();
    stop = true;
    owner.join();
    assert(TestAI::alive == 8000);
    TestClock::tick = 60000;
    events.Update(60000);
    assert(TestAI::alive == 0);
}

int main()
{
    delayAndOverdue();
    cleanupInsideOldAI();
    ownerDestructionAndChurn();
    concurrentProducers();
    assert(TestAI::alive == 0);
    assert(TestAI::destroyed == 28005);
    std::cout << "PASS owner-event AI retirement: delay, 32-bit boundary, overdue tick, "
                 "teleport cleanup, owner destruction, 20000 churn and 8000 concurrent retirements\n";
}
