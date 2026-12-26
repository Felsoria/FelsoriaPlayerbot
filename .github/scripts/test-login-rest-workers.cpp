#include "LoginRESTWorkers.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <future>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <thread>

void drainWaitsForRequests()
{
    std::promise<void> release, started, draining;
    auto gate = release.get_future().share();
    auto startedFuture = started.get_future();
    auto drainingFuture = draining.get_future();
    std::atomic<bool> databaseAlive{true};
    std::atomic<bool> usedAfterShutdown{false};
    auto acceptor = std::async(std::launch::async, [&]
    {
        LoginRESTWorkers workers(2);
        workers.Dispatch([&]
        {
            started.set_value();
            gate.wait();
            if (!databaseAlive.load()) usedAfterShutdown = true;
        });
        startedFuture.wait();
        draining.set_value();
        workers.Drain();
        databaseAlive = false; // Main closes the database only after Run joins.
    });
    drainingFuture.wait();
    assert(acceptor.wait_for(std::chrono::milliseconds(25)) == std::future_status::timeout);
    release.set_value();
    acceptor.get();
    assert(!databaseAlive && !usedAfterShutdown);
}

void destructorWaitsDuringUnwind()
{
    std::promise<void> release, started, unwinding;
    auto gate = release.get_future().share();
    auto startedFuture = started.get_future();
    auto unwindingFuture = unwinding.get_future();
    std::atomic<bool> completed{false};
    auto acceptor = std::async(std::launch::async, [&]
    {
        try
        {
            LoginRESTWorkers workers(1);
            workers.Dispatch([&] { started.set_value(); gate.wait(); completed = true; });
            startedFuture.wait();
            unwinding.set_value();
            throw std::runtime_error("test acceptor failure");
        }
        catch (std::runtime_error const&) { assert(completed); }
    });
    unwindingFuture.wait();
    assert(acceptor.wait_for(std::chrono::milliseconds(25)) == std::future_status::timeout);
    release.set_value();
    acceptor.get();
    assert(completed);
}

void capacityBlocksAndRequestsAreReclaimed()
{
    std::promise<void> release, startedFirst, startedSecond, dispatchingThird;
    auto gate = release.get_future().share();
    auto first = startedFirst.get_future();
    auto second = startedSecond.get_future();
    auto third = dispatchingThird.get_future();
    std::atomic<unsigned> live{0}, peak{0}, finished{0};
    auto work = [&](std::promise<void>* started)
    {
        auto count = ++live;
        auto previous = peak.load();
        while (previous < count && !peak.compare_exchange_weak(previous, count)) { }
        if (started) started->set_value();
        gate.wait();
        --live;
        ++finished;
    };
    auto acceptor = std::async(std::launch::async, [&]
    {
        LoginRESTWorkers workers(2);
        workers.Dispatch([&] { work(&startedFirst); });
        workers.Dispatch([&] { work(&startedSecond); });
        first.wait();
        second.wait();
        dispatchingThird.set_value();
        workers.Dispatch([&] { work(nullptr); });
        workers.Drain();

        // Completed futures must release captured request contexts during churn.
        for (unsigned i = 0; i < 200; ++i)
        {
            auto context = std::make_shared<unsigned>(i);
            std::weak_ptr<unsigned> lifetime = context;
            std::promise<void> done;
            auto doneFuture = done.get_future();
            workers.Dispatch([context, &done] { done.set_value(); });
            context.reset();
            doneFuture.wait();
            workers.Drain();
            assert(lifetime.expired());
        }
    });
    third.wait();
    assert(acceptor.wait_for(std::chrono::milliseconds(25)) == std::future_status::timeout);
    assert(peak == 2 && finished == 0);
    release.set_value();
    acceptor.get();
    assert(peak <= 2 && live == 0 && finished == 3);
}

void completedRequestIsReapedBeforeNextAdmission()
{
    LoginRESTWorkers workers(1);
    auto context = std::make_shared<unsigned>(42);
    std::weak_ptr<unsigned> lifetime = context;
    std::promise<void> done;
    auto completed = done.get_future();
    workers.Dispatch([context, &done] { done.set_value(); });
    context.reset();
    completed.wait();
    workers.Dispatch([] { });
    assert(lifetime.expired());
    workers.Drain();
}

int main()
{
    drainWaitsForRequests();
    destructorWaitsDuringUnwind();
    capacityBlocksAndRequestsAreReclaimed();
    completedRequestIsReapedBeforeNextAdmission();
    std::cout << "PASS REST workers: shutdown drain, unwind, bounded concurrency and request-context reclamation\n";
}
