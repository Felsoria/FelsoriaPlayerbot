#ifndef FELSORIA_BALANCE_DRUID_ROTATION_H
#define FELSORIA_BALANCE_DRUID_ROTATION_H

#include "AreaTrigger.h"
#include "BotAITool.h"
#include "Config.h"
#include "Creature.h"
#include "DB2Stores.h"
#include "FelsoriaCombatPolicy.h"
#include "Player.h"
#include "Spell.h"
#include "SpellAuras.h"
#include "SpellMgr.h"
#include "Timer.h"
#include "WorldSession.h"
#include <algorithm>
#include <list>

namespace BalanceDruidRotation
{
constexpr uint32 Specialization = 102;
constexpr uint32 MoonkinForm = 24858;
constexpr uint32 Moonfire = 8921;
constexpr uint32 MoonfireAura = 164812;
constexpr uint32 Sunfire = 93402;
constexpr uint32 SunfireAura = 164815;
constexpr uint32 SunfireSplash = 231050;
constexpr uint32 Starsurge = 78674;
constexpr uint32 Starfall = 191034;
constexpr uint32 SolarWrath = 190984;
constexpr uint32 Wrath = 5176;
constexpr uint32 LunarStrike = 194153;
constexpr uint32 SolarEmpowerment = 164545;
constexpr uint32 LunarEmpowerment = 164547;
constexpr uint32 NewMoon = 202767;
constexpr uint32 HalfMoon = 202768;
constexpr uint32 FullMoon = 202771;
constexpr uint32 CelestialAlignment = 194223;
constexpr uint32 Incarnation = 102560;
constexpr uint32 StellarDrift = 202354;
constexpr uint32 AstralCommunion = 202359;

struct Pack
{
    unsigned Targets = 1;
    bool SafeSplash = true;
};

inline bool IsInMoonkinForm(Player const* bot)
{
    return bot->HasAura(MoonkinForm) || bot->HasAura(Incarnation);
}

inline Pack PvePack(Player* bot, Unit* target, Unit* center = nullptr)
{
    Pack pack;
    if (!center)
        center = target;
    std::list<Creature*> creatures;
    center->GetCreatureListInGrid(creatures, 15.0f);
    for (Creature* creature : creatures)
    {
        if (creature == target || !creature->isAlive() || !bot->InSamePhase(creature) ||
            !bot->IsValidAttackTarget(creature))
            continue;
        Unit* victim = creature->getVictim();
        Player* defending = victim ? victim->GetCharmerOrOwnerPlayerOrPlayerItself() : nullptr;
        if (BotUtility::IsCombatControl(creature) ||
            !(defending && (defending == bot || (bot->GetGroup() && defending->GetGroup() == bot->GetGroup()))))
            pack.SafeSplash = false;
        else if (center->GetDistance(creature) <= 8.0f)
            ++pack.Targets;
    }
    return pack;
}

inline SpellInfo const* Resolve(Player* bot, uint32 learnedSpell)
{
    if (!bot->HasSpell(learnedSpell))
        return nullptr;
    SpellInfo const* base = sSpellMgr->GetSpellInfo(learnedSpell);
    return base && !base->IsPassive() ? bot->GetCastSpellInfo(base, learnedSpell) : nullptr;
}

inline bool NeedsDot(Player* bot, Unit* enemy, uint32 auraId, uint32 spellId)
{
    auto aura = enemy->GetAura(auraId, bot->GetGUID());
    if (!aura && auraId != spellId)
        aura = enemy->GetAura(spellId, bot->GetGUID());
    // MaxDuration can include a previous refresh. Prefer the spell's base duration.
    SpellInfo const* info = sSpellMgr->GetSpellInfo(auraId);
    int32 const baseDuration = info ? info->GetMaxDuration() : 0;
    return !aura || (aura->GetDuration() >= 0 &&
        aura->GetDuration() <= (baseDuration > 0 ? baseDuration : aura->GetMaxDuration()) * 3 / 10);
}

inline bool StarfallCovers(Player* bot, Unit* enemy)
{
    std::list<AreaTrigger*> areas;
    bot->GetAreaObjectList(areas, Starfall);
    for (AreaTrigger* area : areas)
        if (area->GetMap() == enemy->GetMap() && area->GetDuration() > 2000 && area->GetDistance(enemy) <= area->GetRadius())
            return true;
    return false;
}

inline bool Run(Player* bot, Unit* enemy, BotBGAIMovement* movement, FelsoriaCombatPolicy::RetryBook& retry,
    Pack pack, bool majorCooldown, char const* mode)
{
    if (!enemy || !enemy->IsInWorld() || !enemy->isAlive() || enemy->GetMap() != bot->GetMap() ||
        !bot->InSamePhase(enemy) || !bot->IsValidAttackTarget(enemy) || BotUtility::IsCombatControl(enemy) ||
        !bot->canSeeOrDetect(enemy) || bot->HasUnitState(UNIT_STATE_CASTING))
        return false;

    PowerTypeEntry const* powerType = sDB2Manager.GetPowerType(POWER_LUNAR_POWER);
    int32 const scale = powerType ? std::max<int32>(1, powerType->DisplayModifier) : 1;
    int32 const rawPower = bot->GetPower(POWER_LUNAR_POWER);
    int32 const power = rawPower / scale;
    int32 const headroom = (bot->GetMaxPower(POWER_LUNAR_POWER) - rawPower) / scale;
    uint32 const now = getMSTime();
    bool const audit = sConfigMgr->GetIntDefault("PlayerBot.CombatSpellAudit", 0) != 0;
    auto castInfo = [&](SpellInfo const* spell, Unit* target, uint32 repeatDelay = 0)
    {
        if (!spell || !retry.Ready(spell->Id, now) || !bot->HasChargesForSpell(spell))
            return false;
        if (target != bot)
        {
            float const distance = bot->GetDistance(target);
            float const maxRange = bot->GetSpellMaxRangeForTarget(target, spell);
            if ((maxRange > 0.0f && distance > maxRange) || distance < bot->GetSpellMinRangeForTarget(target, spell) ||
                !bot->IsWithinLOSInMap(target) || target->IsImmunedToDamage(spell))
                return false;
        }
        if (BotUtility::PrepareBotCast(bot, spell, target, movement) != SPELL_CAST_OK)
            return false;

        TriggerCastData data;
        data.triggerFlags = TRIGGERED_NONE;
        Spell* cast = new Spell(bot, spell, data);
        SpellCastTargets targets;
        targets.SetUnitTarget(target);
        targets.SetDst(*target);
        SpellCastResult const result = cast->prepare(&targets);
        if (result != SPELL_CAST_OK)
        {
            retry.Record(spell->Id, now, BotUtility::CombatRetryDelay(result));
            return false;
        }
        if (repeatDelay)
            retry.Record(spell->Id, now, repeatDelay);
        if (audit)
            TC_LOG_INFO(LOG_FILTER_PLAYER, "BALANCE_ROTATION_CAST account=%u mode=%s spell=%u name=%s astral=%d target=%s",
                bot->GetSession()->GetAccountId(), mode, spell->Id, spell->SpellName ? spell->SpellName : "?", power, target->GetName());
        return true;
    };
    auto cast = [&](uint32 id, Unit* target, uint32 repeatDelay = 0)
    {
        return castInfo(Resolve(bot, id), target, repeatDelay);
    };

    if (!IsInMoonkinForm(bot) && cast(MoonkinForm, bot))
        return true;
    bool const manyTargets = pack.SafeSplash && pack.Targets >= (bot->HasSpell(StellarDrift) ? 2u : 3u);
    SpellInfo const* starfall = manyTargets ? Resolve(bot, Starfall) : nullptr;
    if (starfall && power >= 60 && !StarfallCovers(bot, enemy) && castInfo(starfall, enemy))
        return true;
    if (power >= 90 && cast(Starsurge, enemy))
        return true;
    // Check the applied auras, not the action-bar IDs. Back off after an immune or missed application.
    if (NeedsDot(bot, enemy, MoonfireAura, Moonfire) && cast(Moonfire, enemy, 3500))
        return true;
    if ((pack.SafeSplash || !bot->HasAura(SunfireSplash)) && NeedsDot(bot, enemy, SunfireAura, Sunfire) &&
        cast(Sunfire, enemy, 3500))
        return true;
    if (majorCooldown && power >= 40 && (cast(Incarnation, bot) || cast(CelestialAlignment, bot)))
        return true;

    bool const empowered = bot->HasAura(CelestialAlignment) || bot->HasAura(Incarnation);
    int32 const solarGain = empowered ? 15 : 10;
    int32 const lunarGain = empowered ? 23 : 15;
    auto solar = bot->GetAura(SolarEmpowerment);
    auto lunar = bot->GetAura(LunarEmpowerment);
    if (lunar && lunar->GetStackAmount() >= 3 && pack.SafeSplash && headroom >= lunarGain && cast(LunarStrike, enemy))
        return true;
    if (solar && solar->GetStackAmount() >= 3 && headroom >= solarGain && cast(SolarWrath, enemy))
        return true;
    if (power >= 40 && (headroom < lunarGain || empowered) && !starfall && cast(Starsurge, enemy))
        return true;
    if (headroom >= 75 && cast(AstralCommunion, bot))
        return true;

    // New Moon is the learned spell. Its action-bar override selects the current phase.
    if (SpellInfo const* moon = Resolve(bot, NewMoon))
    {
        int32 const gain = moon->Id == FullMoon ? 40 : moon->Id == HalfMoon ? 20 : 10;
        if ((moon->Id != FullMoon || pack.SafeSplash) && headroom >= gain && castInfo(moon, enemy))
            return true;
    }
    if (lunar && pack.SafeSplash && headroom >= lunarGain && cast(LunarStrike, enemy))
        return true;
    if (solar && headroom >= solarGain && cast(SolarWrath, enemy))
        return true;
    if (!starfall && power >= 40 && cast(Starsurge, enemy))
        return true;
    if (pack.SafeSplash && pack.Targets >= 3 && cast(LunarStrike, enemy))
        return true;
    return cast(SolarWrath, enemy) || cast(Wrath, enemy) || (pack.SafeSplash && cast(LunarStrike, enemy));
}
}

#endif
