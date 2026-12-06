#ifndef FELSORIA_HUNTER_ROTATION_H
#define FELSORIA_HUNTER_ROTATION_H

#include "BotAITool.h"
#include "Pet.h"
#include "Player.h"
#include "SpellAuras.h"
#include "SpellMgr.h"
#include <list>

namespace HunterRotation
{
constexpr uint32 BeastMastery = 253;
constexpr uint32 Marksmanship = 254;
constexpr uint32 Survival = 255;
constexpr uint32 BeastCleave = 118455;
constexpr uint32 MongooseBite = 190928;
constexpr uint32 MongooseFury = 190931;

// A PvE cleave must not touch crowd control or an encounter another player owns.
inline unsigned EngagedPveTargets(Player* hunter, Unit* target)
{
    std::list<Creature*> creatures;
    target->GetCreatureListInGrid(creatures, 12.0f);
    unsigned engaged = 1;
    for (Creature* creature : creatures)
    {
        if (creature == target || !creature->isAlive() || !hunter->InSamePhase(creature) ||
            !hunter->IsValidAttackTarget(creature))
            continue;
        Unit* victim = creature->getVictim();
        Player const* owner = victim ? victim->GetCharmerOrOwnerPlayerOrPlayerItself() : nullptr;
        if (!owner || (owner != hunter && (!hunter->GetGroup() || owner->GetGroup() != hunter->GetGroup())) ||
            BotUtility::IsCombatControl(creature))
            return 0;
        if (target->GetDistance(creature) <= 8.0f)
            ++engaged;
    }
    return engaged;
}

inline bool NeedsBeastCleave(Player* hunter, Unit* target, unsigned engaged)
{
    Pet* pet = hunter->GetPet();
    if (engaged < 3 || !pet || !pet->isAlive() || !pet->IsInWorld() || pet->GetMap() != target->GetMap() ||
        !pet->InSamePhase(target) || !pet->IsWithinMeleeRange(target))
        return false;
    Aura const* cleave = pet->GetAura(BeastCleave, hunter->GetGUID());
    return !cleave || (cleave->GetDuration() >= 0 && cleave->GetDuration() <= 1500);
}

inline bool ShouldSpendMongooseBite(Player* hunter)
{
    SpellInfo const* spell = sSpellMgr->GetSpellInfo(MongooseBite);
    if (!spell || !hunter->HasSpell(MongooseBite) || !hunter->HasChargesForSpell(spell))
        return false;
    // Build enough charges for a burst before starting Mongoose Fury.
    return hunter->HasAura(MongooseFury) || !spell->Categories.ChargeCategory ||
        hunter->GetChargesForSpell(spell) >= 2;
}
}

#endif
