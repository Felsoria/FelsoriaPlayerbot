// Direct tests of the unchanged-in-fixture Timer.h and Duration.h headers.
// The core normally supplies these integer aliases before including Timer.h.
#include <cassert>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <limits>
#include <string>
using uint32 = std::uint32_t;
using int32 = std::int32_t;
#include "Timer.h"

namespace {
void defaultReset()
{
    IntervalTimer timer;
    assert(timer.GetInterval() == 0 && timer.GetCurrent() == 0 && timer.Passed());
    timer.Reset();
    assert(timer.GetCurrent() == 0 && timer.Passed());
    timer.SetCurrent(25);
    timer.Reset();
    assert(timer.GetCurrent() == 0 && timer.GetInterval() == 0);
}

void defaultPassReset()
{
    IntervalTimer timer;
    assert(timer.OnTimerPassReset());
    assert(timer.GetCurrent() == 0 && timer.Passed());
    timer.SetCurrent(25);
    assert(timer.OnTimerPassReset());
    assert(timer.GetCurrent() == 0);
}

void positiveTiming()
{
    IntervalTimer timer;
    timer.SetInterval(100);
    timer.Update(40);
    timer.Reset();
    assert(timer.GetCurrent() == 40 && !timer.Passed());
    timer.Update(30);
    assert(!timer.OnTimerPassReset() && timer.GetCurrent() == 70);
    timer.Update(50);
    assert(timer.OnTimerPassReset() && timer.GetCurrent() == 20 && !timer.Passed());
    timer.Update(80);
    timer.Reset();
    assert(timer.GetCurrent() == 0 && !timer.Passed());
    timer.Update(275);
    assert(timer.OnTimerPassReset() && timer.GetCurrent() == 75);
}

void intervalOneAndLargeValues()
{
    IntervalTimer timer;
    timer.SetInterval(1);
    timer.SetCurrent(std::numeric_limits<time_t>::max());
    timer.Reset();
    assert(timer.GetCurrent() == 0);
    timer.SetInterval(std::numeric_limits<time_t>::max());
    timer.SetCurrent(std::numeric_limits<time_t>::max() - 1);
    assert(!timer.OnTimerPassReset());
    timer.Update(1); // reaches, but does not overflow, the time_t limit
    assert(timer.OnTimerPassReset() && timer.GetCurrent() == 0);
}

void zeroAndPositiveReconfiguration()
{
    IntervalTimer timer;
    timer.SetInterval(100);
    timer.Update(75);
    timer.SetInterval(0);
    timer.Reset(); // same SetInterval/Reset sequence used during config reload
    assert(timer.Passed() && timer.GetCurrent() == 0);
    timer.Update(17);
    assert(timer.OnTimerPassReset() && timer.GetCurrent() == 0);
    timer.SetInterval(100);
    timer.Update(99);
    assert(!timer.OnTimerPassReset());
    timer.Update(1);
    assert(timer.OnTimerPassReset() && timer.GetCurrent() == 0);
}

void negativeCurrentStillDefers()
{
    IntervalTimer timer;
    timer.SetCurrent(-5);
    assert(!timer.Passed() && !timer.OnTimerPassReset());
    timer.Reset();
    assert(timer.GetCurrent() == -5);
    timer.Update(0); // existing Update clamps a negative current to zero
    assert(timer.Passed() && timer.OnTimerPassReset() && timer.GetCurrent() == 0);
}

void nonzeroSignedCompatibility()
{
    IntervalTimer timer;
    timer.SetInterval(-7); // preserve pre-existing signed, nonzero behavior
    timer.SetCurrent(8);
    timer.Reset();
    assert(timer.GetCurrent() == 1);
    timer.SetCurrent(8);
    assert(timer.OnTimerPassReset() && timer.GetCurrent() == 1);
}

void repeatedZeroTicks()
{
    IntervalTimer explicitReset, passAndReset;
    int calls = 0;
    for (int tick = 0; tick < 2000; ++tick)
    {
        explicitReset.Update(17);
        if (explicitReset.Passed())
        {
            ++calls;
            explicitReset.Reset();
        }
        passAndReset.Update(17);
        if (passAndReset.OnTimerPassReset())
            ++calls;
        assert(explicitReset.GetCurrent() == 0 && passAndReset.GetCurrent() == 0);
    }
    assert(calls == 4000);
}
}

int main(int argc, char** argv)
{
    const std::string mode = argc > 1 ? argv[1] : "all";
    if (mode == "zero-reset") defaultReset();
    else if (mode == "zero-pass-reset") defaultPassReset();
    else if (mode == "positive")
    {
        positiveTiming();
        intervalOneAndLargeValues();
        nonzeroSignedCompatibility();
    }
    else
    {
        assert(mode == "all");
        defaultReset();
        defaultPassReset();
        positiveTiming();
        intervalOneAndLargeValues();
        zeroAndPositiveReconfiguration();
        negativeCurrentStillDefers();
        nonzeroSignedCompatibility();
        repeatedZeroTicks();
    }
    std::cout << "PASS IntervalTimer " << mode << '\n';
}
