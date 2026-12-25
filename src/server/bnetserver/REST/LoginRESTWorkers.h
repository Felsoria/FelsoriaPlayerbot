#ifndef FELSORIA_LOGIN_REST_WORKERS_H
#define FELSORIA_LOGIN_REST_WORKERS_H

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <functional>
#include <future>
#include <utility>
#include <vector>

// Used only by the REST acceptor thread. Handlers own their request context and
// report their own errors. All admitted handlers finish before Drain returns.
class LoginRESTWorkers
{
public:
    explicit LoginRESTWorkers(std::size_t limit) : _limit(std::max(std::size_t(1), limit)) { }
    LoginRESTWorkers(LoginRESTWorkers const&) = delete;
    LoginRESTWorkers& operator=(LoginRESTWorkers const&) = delete;
    ~LoginRESTWorkers() { Drain(); }

    void Dispatch(std::function<void()> handler)
    {
        Reap();
        if (_requests.size() >= _limit)
        {
            // Apply backpressure instead of creating an unbounded thread set.
            _requests.front().wait();
            Reap();
        }
        _requests.emplace_back(std::async(std::launch::async, std::move(handler)));
    }

    void Drain()
    {
        for (auto& request : _requests)
            request.wait();
        _requests.clear();
    }

private:
    void Reap()
    {
        _requests.erase(std::remove_if(_requests.begin(), _requests.end(), [](std::future<void>& request)
        {
            return request.wait_for(std::chrono::seconds(0)) == std::future_status::ready;
        }), _requests.end());
    }

    std::size_t const _limit;
    std::vector<std::future<void>> _requests;
};

#endif
