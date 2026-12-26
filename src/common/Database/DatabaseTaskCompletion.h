/*
 * Copyright (C) 2008-2012 TrinityCore <http://www.trinitycore.org/>
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the
 * Free Software Foundation; either version 2 of the License, or (at your
 * option) any later version.
 */

#ifndef DATABASE_TASK_COMPLETION_H
#define DATABASE_TASK_COMPLETION_H

#include <algorithm>
#include <cassert>
#include <condition_variable>
#include <cstddef>
#include <memory>
#include <mutex>
#include <utility>
#include <vector>

class DatabaseTaskCompletion
{
public:
    void Add()
    {
        std::lock_guard<std::mutex> lock(_mutex);
        ++_pending;
    }

    void Complete()
    {
        bool finished;
        {
            std::lock_guard<std::mutex> lock(_mutex);
            assert(_pending);
            finished = --_pending == 0;
        }
        if (finished)
            _finished.notify_all();
    }

    bool Empty()
    {
        std::lock_guard<std::mutex> lock(_mutex);
        return _pending == 0;
    }

    void Wait()
    {
        std::unique_lock<std::mutex> lock(_mutex);
        _finished.wait(lock, [this] { return _pending == 0; });
    }

private:
    std::mutex _mutex;
    std::condition_variable _finished;
    std::size_t _pending = 0;
};

class DatabaseTaskCompletionTracker
{
public:
    std::shared_ptr<DatabaseTaskCompletion> Register()
    {
        std::lock_guard<std::mutex> lock(_mutex);
        _current->Add();
        return _current;
    }

    void Wait()
    {
        std::vector<std::shared_ptr<DatabaseTaskCompletion>> batches;
        {
            std::lock_guard<std::mutex> lock(_mutex);
            PruneFinished();
            auto next = std::make_shared<DatabaseTaskCompletion>();
            _sealed.push_back(_current);
            _current = std::move(next);
            batches = _sealed;
        }

        // Later submissions use a new batch; every older unfinished batch remains included.
        for (auto const& batch : batches)
            batch->Wait();

        std::lock_guard<std::mutex> lock(_mutex);
        PruneFinished();
    }

private:
    // Called only with _mutex held. A sealed batch cannot receive more work.
    void PruneFinished()
    {
        _sealed.erase(std::remove_if(_sealed.begin(), _sealed.end(),
            [](std::shared_ptr<DatabaseTaskCompletion> const& batch) { return batch->Empty(); }), _sealed.end());
    }

    std::mutex _mutex;
    std::shared_ptr<DatabaseTaskCompletion> _current = std::make_shared<DatabaseTaskCompletion>();
    std::vector<std::shared_ptr<DatabaseTaskCompletion>> _sealed;
};

#endif
