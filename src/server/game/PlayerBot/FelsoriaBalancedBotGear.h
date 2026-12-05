#ifndef FELSORIA_BALANCED_BOT_GEAR_V1_H
#define FELSORIA_BALANCED_BOT_GEAR_V1_H

#include <algorithm>
#include <cstdint>

namespace FelsoriaBalancedGear
{
    enum class Profile : uint8_t { World, Normal, Heroic, Mythic, Battleground };
    struct Band { uint32_t Min, Max; };

    inline Band Defaults(Profile profile)
    {
        switch (profile)
        {
            case Profile::Normal: return {825, 865};
            case Profile::Heroic: return {865, 900};
            case Profile::Mythic: return {900, 925};
            case Profile::Battleground: return {880, 920};
            default: return {810, 865};
        }
    }

    inline char const* Name(Profile profile)
    {
        switch (profile)
        {
            case Profile::Normal: return "RDF.Normal";
            case Profile::Heroic: return "RDF.Heroic";
            case Profile::Mythic: return "Mythic";
            case Profile::Battleground: return "BG";
            default: return "World";
        }
    }

    inline Band Normalize(int32_t minimum, int32_t maximum)
    {
        uint32_t const cap = uint32_t(std::max(700, std::min(1000, maximum)));
        return {uint32_t(std::max(700, std::min(int32_t(cap), minimum))), cap};
    }

    // Stable per character and slot; repeated logins don't reroll the gear.
    inline uint32_t Target(Band band, uint32_t guid, uint32_t slot, Profile profile)
    {
        uint32_t hash = guid ^ (0x9e3779b9u * (slot + 1)) ^ (0x85ebca6bu * (uint32_t(profile) + 1));
        hash ^= hash >> 16; hash *= 0x7feb352du;
        hash ^= hash >> 15; hash *= 0x846ca68bu; hash ^= hash >> 16;
        return band.Min + hash % (band.Max - band.Min + 1);
    }

    inline uint32_t Distance(uint32_t a, uint32_t b) { return a > b ? a - b : b - a; }
    inline bool WithinCap(Band band, uint32_t level) { return level <= band.Max; }
}
#endif
