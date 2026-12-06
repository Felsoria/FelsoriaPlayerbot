
#include "BotFieldClassAI.h"
#include "BotBGAIMovement.h"
#include "Item.h"
#include "Bag.h"
#include "Spell.h"
#include "FieldLegionRotation.h"
#include "CellImpl.h"
#include "GridNotifiersImpl.h"
#include "ObjectVisitors.hpp"

namespace
{
constexpr uint32 Outlaw = 260;
constexpr uint32 Subtlety = 261;
constexpr uint32 Stealth = 1784;
constexpr uint32 SaberSlash = 193315;
constexpr uint32 PistolShot = 185763;
constexpr uint32 BladeFlurry = 13877;
constexpr uint32 SliceAndDice = 5171;
constexpr uint32 RunThrough = 2098;
constexpr uint32 Backstab = 53;
constexpr uint32 Gloomblade = 200758;
constexpr uint32 Eviscerate = 196819;

bool HasSafeRoguePack(Player* bot, Unit* target, float radius, unsigned additionalTargets)
{
    std::list<Unit*> nearby;
    Trinity::AnyUnfriendlyUnitInObjectRangeCheck check(bot, bot, radius);
    Trinity::UnitListSearcher<Trinity::AnyUnfriendlyUnitInObjectRangeCheck> searcher(bot, nearby, check);
    Trinity::VisitNearbyObject(bot, radius, searcher);
    unsigned engaged = 0;
    for (Unit* unit : nearby)
    {
        if (unit == target || !bot->IsWithinLOSInMap(unit) || unit->isTotem() ||
            unit->isSpiritService() || unit->GetCreatureType() == CREATURE_TYPE_CRITTER)
            continue;
        if (unit->GetCharmerOrOwnerPlayerOrPlayerItself() || BotUtility::IsCombatControl(unit))
            return false;
        Unit* victim = unit->getVictim();
        Player* defender = victim ? victim->GetCharmerOrOwnerPlayerOrPlayerItself() : nullptr;
        if (defender != bot && !(defender && bot->GetGroup() && defender->GetGroup() == bot->GetGroup()))
            return false;
        if (bot->IsValidAttackTarget(unit))
            ++engaged;
    }
    return engaged >= additionalTargets;
}

bool NeedsOutlawBuff(Player* bot)
{
    if (bot->HasSpell(SliceAndDice))
    {
        Aura const* aura = bot->GetAura(SliceAndDice);
        return !aura || (aura->GetDuration() >= 0 && aura->GetDuration() <= 3000);
    }

    constexpr uint32 LoadedDice = 240837;
    constexpr uint32 rollBuffs[] = {193356, 193357, 193358, 193359, 199600, 199603};
    unsigned activeBuffs = 0;
    for (uint32 spell : rollBuffs)
        if (Aura const* aura = bot->GetAura(spell))
            if (aura->GetDuration() < 0 || aura->GetDuration() > 3000)
                ++activeBuffs;

    // Felsoria guarantees two buffs with Loaded Dice. Keep any result that already has two.
    return activeBuffs == 0 || (activeBuffs == 1 && bot->HasAura(LoadedDice));
}
}

bool FieldRogueAI::ProcessWorldLegionCombat(Unit* target)
{
    bool const outlaw = me->HasSpell(RunThrough) && FieldLegionRotation::Applies(me, target, Outlaw, SaberSlash);
    bool const subtlety = me->HasSpell(Eviscerate) && (FieldLegionRotation::Applies(me, target, Subtlety, Backstab) ||
        FieldLegionRotation::Applies(me, target, Subtlety, Gloomblade));
    if (!outlaw && !subtlety)
        return false;

    bool const canFight = FieldLegionRotation::CanFight(me, target);
    bool const inMelee = canFight && me->IsWithinMeleeRange(target);
    bool const safeCleave = outlaw && inMelee && (me->HasSpell(BladeFlurry) || me->HasAura(BladeFlurry)) &&
        HasSafeRoguePack(me, target, NOMINAL_MELEE_RANGE, 1);
    if (outlaw && !safeCleave && me->HasAura(BladeFlurry))
        me->RemoveOwnedAura(BladeFlurry, me->GetGUID(), 0, AURA_REMOVE_BY_CANCEL);
    if (!canFight)
        return true;
    if (!me->HasAura(Stealth) && (BotUtility::TryCombatInterrupt(me, target, m_Movement) || CastCloakByNeed()))
        return true;

    constexpr uint32 DeeperStratagem = 193531;
    int32 const comboLimit = std::min(me->GetMaxPower(POWER_COMBO_POINTS), me->HasSpell(DeeperStratagem) ? 6 : 5);
    int32 const comboPoints = me->GetComboPoints();
    int32 const comboSpace = std::max(0, comboLimit - comboPoints);
    bool const spend = comboPoints > 0 && (comboSpace == 0 || (comboPoints >= 3 && target->GetHealthPct() < 20.0f));
    if (outlaw)
        ProcessWorldOutlaw(target, inMelee, safeCleave, comboSpace, spend);
    else
        ProcessWorldSubtlety(target, inMelee, comboSpace, spend);
    return true;
}

void FieldRogueAI::ProcessWorldOutlaw(Unit* target, bool inMelee, bool safeCleave, int32 comboSpace, bool spend)
{
    constexpr uint32 Ambush = 8676;
    constexpr uint32 Opportunity = 195627;
    constexpr uint32 Broadside = 193356;
    constexpr uint32 QuickDraw = 196938;
    constexpr uint32 RollTheBones = 193316;
    constexpr uint32 AdrenalineRush = 13750;
    auto cast = [&](uint32 spell, Unit* unit) {
        return FieldLegionRotation::Cast(me, unit, spell, m_Movement, m_RogueWorldRetry);
    };

    if (me->HasAura(Stealth) && !spend && cast(Ambush, target))
        return;
    if (inMelee && safeCleave && !me->HasAura(BladeFlurry) && cast(BladeFlurry, me))
        return;

    int32 const energy = me->GetPower(POWER_ENERGY);
    if (inMelee && target->GetHealthPct() >= 50.0f && me->GetMaxPower(POWER_ENERGY) - energy >= 35 &&
        cast(AdrenalineRush, me))
        return;

    if (spend && inMelee)
    {
        uint32 const upkeep = me->HasSpell(SliceAndDice) ? SliceAndDice : RollTheBones;
        if (target->GetHealthPct() >= 25.0f && NeedsOutlawBuff(me) && cast(upkeep, me))
            return;
        cast(RunThrough, target);
        return;
    }

    int32 const pistolPoints = 1 + me->HasAura(Broadside) + me->HasSpell(QuickDraw);
    if (!spend && comboSpace >= pistolPoints && me->HasAura(Opportunity) && cast(PistolShot, target))
        return;
    if (inMelee && comboSpace > 0)
        cast(SaberSlash, target);
}

void FieldRogueAI::ProcessWorldSubtlety(Unit* target, bool inMelee, int32 comboSpace, bool spend)
{
    constexpr uint32 ShadowDance = 185313;
    constexpr uint32 ShadowDanceAura = 185422;
    constexpr uint32 SymbolsOfDeath = 212283;
    constexpr uint32 Nightblade = 195452;
    constexpr uint32 Shadowstrike = 185438;
    constexpr uint32 ShurikenStorm = 197835;
    auto cast = [&](uint32 spell, Unit* unit, uint32 repeatDelay = 0) {
        return FieldLegionRotation::Cast(me, unit, spell, m_Movement, m_RogueWorldRetry, repeatDelay);
    };

    bool const stealthed = me->HasAura(Stealth) || me->HasAura(ShadowDanceAura) || me->HasAura(ShadowDance);
    if (spend && inMelee)
    {
        if (target->GetHealthPct() >= 25.0f && BalanceDruidRotation::NeedsDot(me, target, Nightblade, Nightblade) &&
            cast(Nightblade, target, 3500))
            return;
        cast(Eviscerate, target);
        return;
    }
    if (!spend && comboSpace > 0 && stealthed && cast(Shadowstrike, target))
        return;
    if (!inMelee)
        return;

    SpellInfo const* dance = BalanceDruidRotation::Resolve(me, ShadowDance);
    if (!stealthed && comboSpace >= 2 && target->GetHealthPct() >= 25.0f && me->HasSpell(Shadowstrike) &&
        dance && !me->HasSpellCooldown(dance->Id) && me->HasChargesForSpell(dance))
    {
        if (!me->HasAura(SymbolsOfDeath) && cast(SymbolsOfDeath, me))
            return;
        if (me->GetPower(POWER_ENERGY) < 55 || cast(ShadowDance, me))
            return;
    }

    if (comboSpace >= 3 && me->HasSpell(ShurikenStorm) && HasSafeRoguePack(me, target, 10.0f, 2) &&
        cast(ShurikenStorm, me))
        return;
    if (comboSpace > 0 && !cast(Gloomblade, target))
        cast(Backstab, target);
}

void FieldRogueAI::UpdateTalentType()
{
	m_BotTalentType = me->FindTalentType();// PlayerBotSetting::FindPlayerTalentType(me);
}

void FieldRogueAI::ResetBotAI()
{
	BotFieldAI::ResetBotAI();
    m_RogueWorldRetry.Clear();
	m_IsUpedPoison = 0;
	UpdateTalentType();
	InitializeSpells(me);
}

void FieldRogueAI::OnLevelUp(uint32 talentType)
{
	if (talentType < 3)
		m_BotTalentType = talentType;
	InitializeSpells(me);
	m_IsUpedPoison = 0;
}

uint32 FieldRogueAI::GetEnergyPowerPer()
{
	float per = (float)me->GetPower(POWER_ENERGY) / (float)me->GetMaxPower(POWER_ENERGY);
	return (uint32)(per * 100);
}

uint32 FieldRogueAI::GetPoisonEntryByWeaponType(EquipmentSlots equipSlot)
{
	if (equipSlot == EQUIPMENT_SLOT_MAINHAND)
	{
		uint32 level = me->getLevel();
		if (level < 20)
			return 0;
		else if (level < 28)
			return 6947;
		else if (level < 36)
			return 6949;
		else if (level < 44)
			return 6950;
		else if (level < 52)
			return 8926;
		else if (level < 60)
			return 8927;
		else if (level < 68)
			return 8928;
		else if (level < 73)
			return 21927;
		else if (level < 79)
			return 43230;
		else
			return 43231;
	}
	else if (equipSlot == EQUIPMENT_SLOT_OFFHAND)
	{
		uint32 level = me->getLevel();
		if (level < 20)
			return 0;
		else if (level < 30)
			return 6947;
		else if (level < 38)
			return 2892;
		else if (level < 46)
			return 2893;
		else if (level < 54)
			return 8984;
		else if (level < 60)
			return 8985;
		else if (level < 70)
			return 20844;
		else if (level < 80)
			return 22054;
		else
			return 43233;
		//return 3775;
	}
	return 0;
}

bool FieldRogueAI::ProcessUpPoison()
{
	if (m_IsUpedPoison >= 2)
		return false;
	if (me->HasUnitState(UNIT_STATE_CASTING))
		return true;
	if (me->getLevel() < 20)
	{
		++m_IsUpedPoison;
		return false;
	}
	++m_IsUpedPoison;
	std::lock_guard<std::mutex> lock(m_ItemLock);
	//for (uint8 i = INVENTORY_SLOT_BAG_START; i < INVENTORY_SLOT_BAG_END; ++i)
	//{
	//	if (Bag* pBag = me->GetBagByPos(i))
	//	{
	//		for (uint32 j = 0; j < pBag->GetBagSize(); j++)
	//		{
	//			Item* pItem = pBag->GetItemByPos(uint8(j));
	//			if (!pItem)
	//				continue;
	//			me->DestroyItem(i, uint8(j), true);
	//		}
	//	}
	//}
	EquipmentSlots equipSlot = (m_IsUpedPoison <= 1) ? EquipmentSlots::EQUIPMENT_SLOT_MAINHAND : EquipmentSlots::EQUIPMENT_SLOT_OFFHAND;
	Item* pWeaponItem = me->GetItemByPos(255, equipSlot);
	if (!pWeaponItem)
		return false;
	uint32 poisonEntry = GetPoisonEntryByWeaponType(equipSlot);
	if (poisonEntry == 0)
		return false;
	Item* itemInst = BotUtility::FindItemFromAllBag(me, poisonEntry);
	if (!itemInst)
		itemInst = BotUtility::StoreNewItemByEntry(me, poisonEntry);
	if (!itemInst)
		return false;
	//ItemTemplate const* pTemplate = sObjectMgr->GetItemTemplate(poisonEntry);
	//if (!pTemplate)
	//	return false;
	//uint32 count = 1;
	//uint32 noSpaceForCount = 0;
	//ItemPosCountVec dest;
	//InventoryResult msg = me->CanStoreNewItem(NULL_BAG, NULL_SLOT, dest, pTemplate->ItemId, count, &noSpaceForCount);
	//if (msg != EQUIP_ERR_OK)
	//	count -= noSpaceForCount;
	//if (count <= 0 || dest.empty())
	//	return false;
	//Item* itemInst = me->StoreNewItem(dest, pTemplate->ItemId, true, Item::GenerateItemRandomPropertyId(pTemplate->ItemId));
	//if (!itemInst)
	//	return false;

	SpellCastTargets targets;
	targets.SetTargetMask(TARGET_FLAG_ITEM);
	targets.SetItemTarget(pWeaponItem);
	targets.SetSrc(me->GetPosition());
	targets.SetDst(me->GetPosition());
	targets.Update(me);
	me->CastItemUseSpell(itemInst, targets, 0, ObjectGuid::Empty);
	return true;
}

bool FieldRogueAI::ProcessNormalSpell()
{
    if (me->GetSpecializationId() == Outlaw && me->GetMap() && !me->GetMap()->Instanceable() &&
        !me->IsInCombat() && me->HasAura(BladeFlurry))
        me->RemoveOwnedAura(BladeFlurry, me->GetGUID(), 0, AURA_REMOVE_BY_CANCEL);
	if (!me->IsMounted() && ProcessUpPoison())
		return true;
	Unit* pUnit = me->GetSelectedUnit();
	if (pUnit && pUnit->IsAlive())
	{
		if (!me->IsInCombat() && TryCastSpell(RogueGuard_Sneak, me) == SpellCastResult::SPELL_CAST_OK)
		{
			OnCastSneak();
			return false;
		}
	}
	else
	{
		if (me->HasAura(RogueGuard_Sneak))
		{
			me->RemoveOwnedAura(RogueGuard_Sneak, ObjectGuid::Empty, 0, AURA_REMOVE_BY_CANCEL);
		}
	}
	if (!me->HasAura(RogueGuard_Sneak) && TryUpMount())
		return true;
	return false;
}

bool FieldRogueAI::ProcessSneakSpell(Unit* pTarget)
{
	if (!pTarget || !me->HasAura(RogueGuard_Sneak))
		return false;
	Unit* pNoSappedUnit = HasAuraMechanic(pTarget, Mechanics::MECHANIC_SAPPED) ? NULL : pTarget;
	NearUnitVec& enemys = RangeEnemyListByHasAura(0, NEEDFLEE_CHECKRANGE);
	for (Unit* player : enemys)
	{
		if (player == pTarget || player->IsInCombat())
			continue;
		if (HasAuraMechanic(player, Mechanics::MECHANIC_SAPPED))
			continue;
		if (TryCastSpell(RogueSneak_Stick, player) == SpellCastResult::SPELL_CAST_OK)
			return true;
		if (!pNoSappedUnit)
			pNoSappedUnit = player;
	}

	if (pNoSappedUnit && pNoSappedUnit != pTarget)
	{
		me->SetSelection(pNoSappedUnit->GetGUID());
		pTarget = pNoSappedUnit;
	}
	if (RogueSneak_Premeditate && TryCastSpell(RogueSneak_Premeditate, pTarget) == SpellCastResult::SPELL_CAST_OK)
		return true;
	if (!HasAuraMechanic(pTarget, Mechanics::MECHANIC_STUN))
	{
		if (TryCastSpell(RogueSneak_Surprise, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return true;
	}
	else
	{
		if (TryCastSpell(RogueSneak_Ambush, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return true;
		if (TryCastSpell(RogueSneak_Surprise, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return true;
	}
	return false;
}

bool FieldRogueAI::ProcessMeleeBlind(Unit* pTarget)
{
	NearUnitVec& enemys = RangeEnemyListByTargetIsMe(NEEDFLEE_CHECKRANGE);
	for (Unit* player : enemys)
	{
		if (player == pTarget || !CanBlind(pTarget))
			continue;
		if (me->HasAura(RogueFlag_Dance))
		{
			if (TryCastSpell(RogueSneak_Surprise, pTarget) == SpellCastResult::SPELL_CAST_OK)
				return true;
		}
		else if (m_BotTalentType == 2 && RogueAssist_ShadowDance)
		{
			if (TryCastSpell(RogueAssist_ShadowDance, me) == SpellCastResult::SPELL_CAST_OK)
				return true;
		}
		if (TryCastSpell(RogueAssist_Blind, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return true;
		return false;
	}
	return false;
}

void FieldRogueAI::ProcessMeleeSpell(Unit* pTarget)
{
    if (ProcessWorldLegionCombat(pTarget))
        return;

	if (me->GetSelectedUnit() && !me->IsInCombat() && TryCastSpell(RogueGuard_Sneak, me) == SpellCastResult::SPELL_CAST_OK)
	{
		OnCastSneak();
		return;
	}
	if (!CanStartSpell())
		return;
	if (ProcessSneakSpell(pTarget))
		return;
	if (ProcessMeleeBlind(pTarget))
		return;
	NearUnitVec& enemys = RangeEnemyListByTargetIsMe(NEEDFLEE_CHECKRANGE);
	if (enemys.size() > 1 && TryCastSpell(RogueGuard_Dodge, me) == SpellCastResult::SPELL_CAST_OK)
		return;
	if (RangeEnemyListByNonAura(0, NEEDFLEE_CHECKRANGE).size() > 2)
	{
		//if (RogueAOE_AllDance && TryCastSpell(RogueAOE_AllDance, pTarget) == SpellCastResult::SPELL_CAST_OK)
		//	return;
		if (RogueAOE_Knife && TryCastSpell(RogueAOE_Knife, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
	}

	if (CastCloakByNeed())
		return;
	if (m_BotTalentType == 0 && RogueAssist_NextCrit)
		TryCastSpell(RogueAssist_NextCrit, pTarget);
	if (CanConsumeCombo(pTarget))
	{
		if (pTarget->GetTargetGUID() == me->GetGUID())
		{
			if (RogueAttack_Stun && !HasAuraMechanic(pTarget, Mechanics::MECHANIC_STUN))
			{
				if (TryCastSpell(RogueAttack_Stun, pTarget) == SpellCastResult::SPELL_CAST_OK)
					return;
			}
		}
		if (RogueAttack_PoisonDmg /*&& pTarget->HasAuraState(AuraStateType::AURA_STATE_DEADLY_POISON, NULL, me)*/)
		{
			if (TryCastSpell(RogueAttack_PoisonDmg, pTarget) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
		if (pTarget->HasAura(RogueAttack_Separate))
		{
			if (TryCastSpell(RogueAttack_Damage, pTarget) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
		else
		{
			if (TryCastSpell(RogueAttack_Separate, pTarget) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
	}
	else
	{
		//if (RogueAttack_PoisonAtt && !HasAuraMechanic(pTarget, Mechanics::MECHANIC_SNARE))
		//{
		//	if (TryCastSpell(RogueAttack_PoisonAtt, pTarget) == SpellCastResult::SPELL_CAST_OK)
		//		return;
		//}
		if (m_BotTalentType == 0 && RogueAttack_Injure && TryCastSpell(RogueAttack_Injure, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
		if (m_BotTalentType == 2 && RogueAttack_Ghost && TryCastSpell(RogueAttack_Ghost, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
		if (m_BotTalentType == 2 && RogueAttack_Blood)
		{
			if (TryCastSpell(RogueAttack_Blood, pTarget) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
		else if (m_BotTalentType != 0 && RogueAttack_BackAtt && TryCastSpell(RogueAttack_BackAtt, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
		if (TryCastSpell(RogueAttack_EvilAtt, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
	}
}

void FieldRogueAI::ProcessRangeSpell(Unit* pTarget)
{
    if (ProcessWorldLegionCombat(pTarget))
        return;

	if (me->GetSelectedUnit() != pTarget)
		return;
	if (me->GetSelectedUnit() && me->GetDistance(pTarget) < 20)
	{
		if (!me->IsInCombat() && TryCastSpell(RogueGuard_Sneak, me) == SpellCastResult::SPELL_CAST_OK)
		{
			OnCastSneak();
			return;
		}
		if (ProcessSneakSpell(pTarget))
			return;
		if (ProcessMeleeBlind(pTarget))
			return;
	}
	if (RogueAssist_ShadowFlash)
	{
		if (me->HasAura(RogueGuard_Sneak) || (!HasAuraMechanic(me, Mechanics::MECHANIC_ROOT) && !HasAuraMechanic(me, Mechanics::MECHANIC_STUN)))
		{
			if (TryCastSpell(RogueAssist_ShadowFlash, pTarget) == SpellCastResult::SPELL_CAST_OK)
			{
				OnCastFlash(pTarget);
				return;
			}
		}
	}
	uint8 combo = me->GetComboPoints();
	if (RogueRange_Throw && pTarget->HasUnitState(UNIT_STATE_CASTING) && combo > 0)
	{
		if (TryCastSpell(RogueRange_Throw, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
	}
	else if (RogueRange_Throw && combo > 2)
	{
		if (TryCastSpell(RogueRange_Throw, pTarget) == SpellCastResult::SPELL_CAST_OK)
			return;
	}
	if (CastCloakByNeed())
		return;
}

void FieldRogueAI::ProcessFlee()
{
	FleeMovement();
	if (!me->IsInCombat() && TryCastSpell(RogueGuard_Sneak, me) == SpellCastResult::SPELL_CAST_OK)
	{
		OnCastSneak();
		return;
	}
	if (me->HasAura(RogueGuard_Sneak))
		return;

	if (CastCloakByNeed())
		return;
	NearUnitVec& enemys = RangeEnemyListByTargetIsMe(NEEDFLEE_CHECKRANGE);
	for (Unit* player : enemys)
	{
		if (!HasAuraMechanic(player, Mechanics::MECHANIC_CHARM) && !HasAuraMechanic(player, Mechanics::MECHANIC_DISORIENTED))
		{
			if (TryCastSpell(RogueAssist_Blind, player) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
		//if (!HasAuraMechanic(player, Mechanics::MECHANIC_KNOCKOUT))
		//{
		//	if (TryCastSpell(RogueAssist_Paralyze, player) == SpellCastResult::SPELL_CAST_OK)
		//		return;
		//}
		if (me->HasAura(RogueFlag_Dance) && !HasAuraMechanic(player, Mechanics::MECHANIC_STUN))
		{
			if (TryCastSpell(RogueSneak_Surprise, player) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
	}
	if (enemys.size() > 1)
	{
		if (TryCastSpell(RogueGuard_Sprint, me) == SpellCastResult::SPELL_CAST_OK)
			return;
		if (TryCastSpell(RogueGuard_Dodge, me) == SpellCastResult::SPELL_CAST_OK)
			return;
		if (!HasAuraMechanic(me, Mechanics::MECHANIC_BLEED))
		{
			if (TryCastSpell(RogueGuard_Disappear, me) == SpellCastResult::SPELL_CAST_OK)
			{
				me->AttackStop();
				return;
			}
		}
		if (m_BotTalentType == 2)
		{
			if (RogueAssist_ShadowDance && !me->HasAura(RogueFlag_Dance) && TryCastSpell(RogueAssist_ShadowDance, me) == SpellCastResult::SPELL_CAST_OK)
				return;
			if (RogueAssist_ReadyCD && TryCastSpell(RogueAssist_ReadyCD, me) == SpellCastResult::SPELL_CAST_OK)
				return;
		}
	}
}

bool FieldRogueAI::CastCloakByNeed()
{
	if (!RogueGuard_ShadowCloak)
		return false;
	if (HasAuraMechanic(me, Mechanics::MECHANIC_ROOT))
	{
		if (TryCastSpell(RogueGuard_ShadowCloak, me) == SpellCastResult::SPELL_CAST_OK)
			return true;
	}
	if (HasAuraMechanic(me, Mechanics::MECHANIC_SNARE))
	{
		if (TryCastSpell(RogueGuard_ShadowCloak, me) == SpellCastResult::SPELL_CAST_OK)
			return true;
	}

	return false;
}

bool FieldRogueAI::CanBlind(Unit* pTarget)
{
	if (/*HasAuraMechanic(pTarget, Mechanics::MECHANIC_KNOCKOUT) ||*/
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_BLEED) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_BANISH) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_FEAR) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_ROOT) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_STUN) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_SLEEP) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_SAPPED))
		return false;
	return true;
}

bool FieldRogueAI::CanConsumeCombo(Unit* pTarget)
{
	uint8 combo = me->GetComboPoints();
	if (combo == 0)
		return false;
	float targetLife = pTarget->GetHealthPct();
	if (targetLife < 3)
		return true;
	else if (targetLife < 10 && combo > 2)
		return true;
	else if (combo >= 5)
		return true;
	return false;
}

bool FieldRogueAI::CanStartSpell()
{
	//if (m_BotTalentType == 0)
	//	return GetEnergyPowerPer() >= 60;
	return GetEnergyPowerPer() >= 60;
}

void FieldRogueAI::OnCastSneak()
{
	NearUnitVec& enemys = RangeEnemyListByTargetIsMe(BOTAI_SEARCH_RANGE);
	for (Unit* player : enemys)
	{
		player->SetTarget(ObjectGuid::Empty);
		//player->SetSelection(ObjectGuid::Empty);
	}
}

void FieldRogueAI::OnCastFlash(Unit* pTarget)
{
	me->GetMotionMaster()->Clear();
	Position& pos = pTarget->GetPosition();
	me->TeleportTo(me->GetMapId(), pos.GetPositionX(), pos.GetPositionY(), pos.GetPositionZ(), me->GetOrientation());
	WorldSession* pSession = me->GetSession();
    WorldPacket opcode2(CMSG_MOVE_TELEPORT_ACK);
    WorldPackets::Movement::MoveTeleportAck pakcet(std::move(opcode2));
    pakcet.MoverGUID = me->GetGUID();
    pSession->HandleMoveTeleportAck(pakcet);
	m_Movement->SyncPosition(pos, true);
}

void FieldRogueAI::UpEnergy()
{
	uint32 max = me->GetMaxPower(Powers::POWER_ENERGY);
	uint32 power = me->GetPower(Powers::POWER_ENERGY);
	me->SetPower(Powers::POWER_ENERGY, (max / 30) + power);
}
