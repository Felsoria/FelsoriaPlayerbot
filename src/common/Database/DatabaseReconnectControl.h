/* Project Felsoria. Licensed under GPL version 2 or later. */
#ifndef DATABASE_RECONNECT_CONTROL_H
#define DATABASE_RECONNECT_CONTROL_H

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <memory>
#include <mutex>

class DatabaseReconnectControl
{
    struct WaitState
    {
        std::mutex mutex;
        std::condition_variable changed;
        std::atomic<bool> processStopping{false};
    };

    static std::shared_ptr<WaitState> SharedWaitState()
    {
        static auto state = std::make_shared<WaitState>();
        return state;
    }

public:
    bool StopRequested() const
    {
        return _stopping.load() || _wait->processStopping.load();
    }

    void RequestStop()
    {
        {
            std::lock_guard<std::mutex> lock(_wait->mutex);
            _stopping.store(true);
        }
        _wait->changed.notify_all();
    }

    bool WaitForRetry(std::chrono::milliseconds delay)
    {
        std::unique_lock<std::mutex> lock(_wait->mutex);
        return _wait->changed.wait_for(lock, delay, [this] { return StopRequested(); });
    }

    static void RequestProcessStop()
    {
        auto state = SharedWaitState();
        {
            std::lock_guard<std::mutex> lock(state->mutex);
            state->processStopping.store(true);
        }
        state->changed.notify_all();
    }

    static bool ProcessStopRequested()
    {
        return SharedWaitState()->processStopping.load();
    }

private:
    // Keep the wait state alive through the lifetime of every pool/connection control.
    std::shared_ptr<WaitState> _wait = SharedWaitState();
    std::atomic<bool> _stopping{false};
};

#endif
