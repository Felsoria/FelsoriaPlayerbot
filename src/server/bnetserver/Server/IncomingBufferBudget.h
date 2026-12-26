// Project Felsoria. Licensed under GPL version 2 or later.
#ifndef FELSORIA_INCOMING_BUFFER_BUDGET_H
#define FELSORIA_INCOMING_BUFFER_BUDGET_H

#include <atomic>
#include <cassert>
#include <cstdint>
#include <memory>

namespace Battlenet
{
class IncomingBufferReservation;

class IncomingBufferBudget
{
    friend class IncomingBufferReservation;
public:
    explicit IncomingBufferBudget(std::uint64_t limit) : _limit(limit) { }
    std::uint64_t Used() const { return _used.load(std::memory_order_relaxed); }
    std::uint64_t Limit() const { return _limit; }

private:
    bool TryReserve(std::uint64_t bytes)
    {
        auto used = _used.load(std::memory_order_relaxed);
        for (;;)
        {
            if (bytes > _limit - used)
                return false;
            if (_used.compare_exchange_weak(used, used + bytes,
                std::memory_order_acquire, std::memory_order_relaxed))
                return true;
        }
    }

    void Release(std::uint64_t bytes)
    {
        auto previous = _used.fetch_sub(bytes, std::memory_order_release);
        assert(previous >= bytes);
        (void)previous;
    }

    std::uint64_t const _limit;
    std::atomic<std::uint64_t> _used{0};
};

// Owns framing-byte credits, not arbitrary memory retained by RPC callbacks.
// Session releases its buffers before returning credits. State outlives users.
class IncomingBufferReservation
{
public:
    explicit IncomingBufferReservation(std::shared_ptr<IncomingBufferBudget> const& budget) : _budget(budget) { assert(_budget); }
    ~IncomingBufferReservation() { Release(); }
    IncomingBufferReservation(IncomingBufferReservation const&) = delete;
    IncomingBufferReservation& operator=(IncomingBufferReservation const&) = delete;

    bool TryAdd(std::uint64_t bytes)
    {
        if (!bytes)
            return true;
        if (!_budget->TryReserve(bytes))
            return false;
        _bytes += bytes;
        return true;
    }

    void Release()
    {
        if (_bytes)
        {
            _budget->Release(_bytes);
            _bytes = 0;
        }
    }

    std::uint64_t Bytes() const { return _bytes; }

private:
    std::shared_ptr<IncomingBufferBudget> _budget;
    std::uint64_t _bytes = 0;
};
}
#endif
