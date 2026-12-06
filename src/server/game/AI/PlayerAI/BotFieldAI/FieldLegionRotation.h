#ifndef FELSORIA_FIELD_LEGION_ROTATION_H
#define FELSORIA_FIELD_LEGION_ROTATION_H

#include "BalanceDruidRotation.h"
#include "Map.h"

namespace FieldLegionRotation
{
inline bool Applies(Player* bot, Unit* enemy, uint32 specialization, uint32 baselineSpell)
{
    return enemy && enemy->ToCreature() && !enemy->GetCharmerOrOwnerPlayerOrPlayerItself() &&
        bot->GetMap() && !bot->GetMap()->Instanceable() && bot->GetSpecializationId() == specialization &&
        bot->HasSpell(baselineSpell);
}

inline bool CanFight(Player* bot, Unit* enemy)
{
    return enemy->IsInWorld() && enemy->isAlive() && enemy->GetMap() == bot->GetMap() &&
        bot->InSamePhase(enemy) && bot->IsValidAttackTarget(enemy) && bot->canSeeOrDetect(enemy) &&
        !BotUtility::IsCombatControl(enemy) && !bot->HasUnitState(UNIT_STATE_CASTING);
}

inline bool Cast(Player* bot, Unit* target, uint32 spellId, BotBGAIMovement* movement,
    FelsoriaCombatPolicy::RetryBook& retry, uint32 repeatDelay = 0, bool playerCast = false)
{
    SpellInfo const* info = BalanceDruidRotation::Resolve(bot, spellId);
    uint32 const now = getMSTime();
    if (!info || !retry.Ready(info->Id, now) || !bot->HasChargesForSpell(info))
        return false;
    if (target != bot)
    {
        float const distance = bot->GetDistance(target);
        float const maxRange = bot->GetSpellMaxRangeForTarget(target, info);
        if ((maxRange > 0.0f && distance > maxRange) || distance < bot->GetSpellMinRangeForTarget(target, info) ||
            !bot->IsWithinLOSInMap(target) || target->IsImmunedToDamage(info))
            return false;
    }
    if (BotUtility::PrepareBotCast(bot, info, target, movement) != SPELL_CAST_OK)
        return false;

    SpellCastTargets targets;
    targets.SetUnitTarget(target);
    targets.SetDst(*target);
    TriggerCastData castData;
    castData.triggerFlags = TRIGGERED_NONE;
    // The core uses the player-cast flag for Combo Strikes, Hit Combo and spell procs.
    castData.replaced = playerCast;
    Spell* spell = new Spell(bot, info, castData);
    SpellCastResult const result = spell->prepare(&targets);
    if (result != SPELL_CAST_OK)
    {
        retry.Record(info->Id, now, BotUtility::CombatRetryDelay(result));
        return false;
    }
    if (repeatDelay)
        retry.Record(info->Id, now, repeatDelay);
    if (sConfigMgr->GetIntDefault("PlayerBot.CombatSpellAudit", 0))
        TC_LOG_INFO(LOG_FILTER_PLAYER, "FIELD_LEGION_ROTATION_CAST account=%u spec=%u spell=%u target=%s",
            bot->GetSession()->GetAccountId(), bot->GetSpecializationId(), info->Id, target->GetName());
    return true;
}
}

#endif
