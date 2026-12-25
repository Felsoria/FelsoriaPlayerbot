#ifndef FELSORIA_DEFERRED_BOT_AI_H
#define FELSORIA_DEFERRED_BOT_AI_H

#include "EventProcessor.h"
#include <chrono>
#include <memory>
#include <utility>

namespace Felsoria
{
// Reclaim on the owning unit's event thread, never the world manager thread.
template<class AI, class Clock = std::chrono::steady_clock>
class DeferredBotAIEvent final : public BasicEvent
{
public:
    DeferredBotAIEvent(EventProcessor& events, std::unique_ptr<AI> ai)
        : _events(events), _ai(std::move(ai)),
          _expires(Clock::now() + std::chrono::milliseconds(5000)) { }

    bool Execute(uint64 eventTime, uint32 /*diff*/) override
    {
        auto const now = Clock::now();
        if (now < _expires)
        {
            auto const remaining = std::chrono::duration_cast<std::chrono::milliseconds>(_expires - now).count();
            _events.AddEvent(this, eventTime + uint64(remaining) + 1, false);
            return false;
        }
        return true; // Event destruction releases the retired AI exactly once.
    }

    // Teleport cleanup can run inside the old AI's own UpdateAI call. It may
    // abort this event, but must defer destruction until a later event tick
    // or final unit destruction, when that call has returned.
    bool IsDeletable() const override { return false; }

private:
    EventProcessor& _events;
    std::unique_ptr<AI> _ai;
    typename Clock::time_point _expires;
};

template<class AI, class Clock = std::chrono::steady_clock>
void RetireBotAI(EventProcessor& events, AI* ai)
{
    if (!ai)
        return;
    auto event = std::make_unique<DeferredBotAIEvent<AI, Clock>>(events, std::unique_ptr<AI>(ai));
    // Do not read EventProcessor's owner-thread time from a producer thread.
    // The first owner tick computes the remaining monotonic-clock delay.
    events.AddEvent(event.get(), 0, false);
    event.release();
}
}

#endif
