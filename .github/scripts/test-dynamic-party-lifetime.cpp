// Project Felsoria. Licensed under GPL version 2 or later.
// Test the production registry directly. Allocation accounting measures retained
// bytes, not RSS; no worldserver, Group fixture, database or network is started.
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdlib>
#include <future>
#include <iostream>
#include <limits>
#include <memory>
#include <new>
#include <string>
#include <thread>
#include "FelsoriaDynamicPartyRegistry.h"

namespace {
std::atomic<std::size_t> liveBytes{0};
struct alignas(std::max_align_t) Allocation { std::size_t size; };
}
void* operator new(std::size_t size)
{
    if (size > std::numeric_limits<std::size_t>::max() - sizeof(Allocation)) throw std::bad_alloc();
    auto* allocation = static_cast<Allocation*>(std::malloc(sizeof(Allocation) + size));
    if (!allocation) throw std::bad_alloc();
    allocation->size = size;
    liveBytes.fetch_add(size);
    return allocation + 1;
}
void operator delete(void* pointer) noexcept
{
    if (!pointer) return;
    auto* allocation = static_cast<Allocation*>(pointer) - 1;
    liveBytes.fetch_sub(allocation->size);
    std::free(allocation);
}
void* operator new[](std::size_t size) { return ::operator new(size); }
void operator delete[](void* pointer) noexcept { ::operator delete(pointer); }
void operator delete(void* pointer, std::size_t) noexcept { ::operator delete(pointer); }
void operator delete[](void* pointer, std::size_t) noexcept { ::operator delete(pointer); }

#ifndef HAS_PARTY_LIFETIME
#define HAS_PARTY_LIFETIME 1
#endif
using Registry = FelsoriaDynamicPartyRegistry::Registry;
#if HAS_PARTY_LIFETIME
using Lifetime = FelsoriaDynamicPartyRegistry::Lifetime;
#else
// Baseline adapter leaves the original registry completely unchanged.
using Lifetime = int;
#endif
using Ticket = std::shared_ptr<Lifetime>;
Ticket ticket() { return std::make_shared<Lifetime>(); }
bool observe(Registry& registry, std::uint64_t group, Ticket const& life,
    std::vector<std::uint32_t> members = {1, 2, 3},
    std::map<std::uint32_t, std::uint32_t> humans = {{1, 101}})
{
#if HAS_PARTY_LIFETIME
    return registry.Observe(group, life, std::move(members), std::move(humans));
#else
    (void)life;
    return registry.Observe(group, std::move(members), std::move(humans));
#endif
}
bool close(Registry& registry, std::uint64_t group, Ticket const& life)
{
#if HAS_PARTY_LIFETIME
    return registry.Close(group, life);
#else
    (void)life;
    return registry.Close(group);
#endif
}

void retention()
{
    Registry registry;
    auto before = liveBytes.load();
    for (std::uint64_t group = 1; group <= 20000; ++group)
    {
        auto life = ticket();
        std::weak_ptr<Lifetime> weak = life;
        if (group % 2) assert(observe(registry, group, life));
        assert(close(registry, group, life) == bool(group % 2));
        assert(!observe(registry, group, life));
        life.reset();
        assert(weak.expired());
    }
    auto after = liveBytes.load();
    std::cout << "retained bytes after 20000 tracked/untracked disbands: " << after - before << std::endl;
    assert(after == before); // Registry is still alive: no historical closed-ID allocation may remain.
}

void membership()
{
    Registry registry;
    auto life = ticket();
    assert(!observe(registry, 0, life));
    assert(observe(registry, 42, life));
    assert(!observe(registry, 42, life));
    assert(registry.Contains(42) && registry.Protects(2) && registry.Protects(3, 42));
    assert(!registry.Protects(1) && !registry.Protects(2, 43));
    assert(registry.Owners(2).at(1) == 101);
    // Disconnected/loading human owners remain while their native membership remains.
    assert(!observe(registry, 42, life, {1, 2, 3}, {}));
    assert(registry.Owners(2).at(1) == 101);
    assert(!observe(registry, 42, life, {1, 2, 3}, {{99, 999}}));
    assert(registry.Remove(42, 3) && !registry.Protects(3) && registry.Protects(2));
    assert(observe(registry, 42, life, {1, 2, 4}, {{4, 104}}));
    assert(registry.Owners(2).size() == 2 && !registry.Protects(4));
    assert(registry.Remove(42, 1) && registry.Protects(2));
    assert(registry.Remove(42, 4) && !registry.Protects(2) && !registry.Contains(42));
    assert(observe(registry, 42, life));
    assert(registry.Forget(42) && !registry.Protects(2));
    assert(observe(registry, 42, life)); // Forget is not terminal close (BG/BF/LFG exclusion).
    assert(close(registry, 42, life) && !close(registry, 42, life));
    assert(!registry.Contains(42) && registry.Owners(2).empty());
    assert(!observe(registry, 42, life));
}

void delayed()
{
    Registry registry;
    auto old = ticket();
    auto pending = old;
    assert(observe(registry, 42, old));
    assert(close(registry, 42, old));
    old.reset(); // The observation's token outlives the originating Group owner.
    assert(!observe(registry, 42, pending));
    auto current = ticket();
    assert(observe(registry, 42, current));
    assert(!observe(registry, 42, pending));
    assert(!close(registry, 42, pending)); // An old close cannot erase a later lifetime.
    assert(registry.Protects(2, 42));
    auto wrong = ticket();
    assert(!observe(registry, 42, wrong, {5, 6}, {{5, 105}}));
    assert(registry.Owners(2).at(1) == 101 && registry.Owners(6).empty());
    assert(close(registry, 42, current));
#if HAS_PARTY_LIFETIME
    assert(!observe(registry, 42, {}));
    assert(!close(registry, 42, {}));
#endif
}

void concurrent()
{
    Registry registry;
    for (std::uint64_t group = 1; group <= 300; ++group)
    {
        auto life = ticket();
        std::promise<void> start;
        auto gate = start.get_future().share();
        std::thread observer([&] { gate.wait(); for (int i = 0; i < 10; ++i) observe(registry, group, life); });
        std::thread closer([&] { gate.wait(); close(registry, group, life); });
        start.set_value();
        observer.join(); closer.join();
        assert(!registry.Contains(group) && !registry.Protects(2));
        assert(!observe(registry, group, life));
    }
}

int main(int argc, char** argv)
{
    auto mode = argc > 1 ? std::string(argv[1]) : "all";
    if (mode == "all" || mode == "retention") retention();
    if (mode == "all" || mode == "membership") membership();
    if (mode == "all" || mode == "delayed") delayed();
    if (mode == "all" || mode == "concurrent") concurrent();
    std::cout << "PASS production party registry: " << mode << '\n';
}
