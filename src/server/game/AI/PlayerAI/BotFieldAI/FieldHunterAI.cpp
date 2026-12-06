
#include "BotFieldClassAI.h"
#include "BotBGAIMovement.h"
#include "Config.h"
#include "HunterRotation.h"
#include "PlayerBotSession.h"
#include "Pet.h"

void FieldHunterAI::UpdateTalentType()
{
	m_BotTalentType = me->FindTalentType();// PlayerBotSetting::FindPlayerTalentType(me);
}

void FieldHunterAI::ResetBotAI()
{
	BotFieldAI::ResetBotAI();
	m_IsSupplemented = false;
	UpdateTalentType();
	InitializeSpells(me);
	//if (Pet* pet = me->GetPet())
	//{
	//	if (pet->m_spells.empty())
	//		pet->InitPetCreateSpells();
	//	pet->FlushTalentsByPoints();
	//	pet->SettingAllSpellAutocast(true);
	//}
}

void FieldHunterAI::OnLevelUp(uint32 talentType)
{
	if (talentType < 3)
		m_BotTalentType = talentType;
    m_IsMeleeBot = IsMeleeBotAI();
    m_IsRangeBot = IsRangeBotAI();
	InitializeSpells(me);
	if (Pet* pet = me->GetPet())
	{
		pet->InitLevelupSpellsForLevel();
		pet->SettingAllSpellAutocast(true);
	}
	m_IsSupplemented = false;
}

bool FieldHunterAI::IsMeleeBotAI()
{
    return me->GetSpecializationId() == HunterRotation::Survival;
}

bool FieldHunterAI::IsRangeBotAI()
{
    return !IsMeleeBotAI();
}

bool FieldHunterAI::NeedFlee()
{
    if (IsMeleeBotAI())
        return false;
	if (m_Flee.Fleeing())
		return true;
	if (RangeEnemyListByTargetIsMe(NEEDFLEE_CHECKRANGE).size() > 0)
		return true;
	Unit* pTarget = me->GetSelectedUnit();
	if (!pTarget)
		return false;
	float fleeDistance = m_Flee.CalcMaxFleeDistance(pTarget);
	if (me->GetDistance(pTarget->GetPosition()) < fleeDistance)//BOTAI_FLEE_JUDGE)
		return true;
	return false;
}

void FieldHunterAI::ProcessFlee()
{
	FleeMovement();

	NearUnitVec& enemys = RangeEnemyListByTargetIsMe(NEEDFLEE_CHECKRANGE);
	if (enemys.empty())
		return;
	Unit* pRndPlayer = enemys[urand(0, enemys.size() - 1)];
	Pet* pPet = me->GetPet();
	if (pPet)
	{
		Unit* pPetTarget = pPet->GetVictim();
		bool isValidTarget = false;
		for (Unit* player : enemys)
		{
			if (pPetTarget == player)
			{
				isValidTarget = true;
				break;
			}
		}
		if (!isValidTarget)
		{
			PetAction(pPet, pRndPlayer);
		}
	}

	if (enemys.size() > 1 && TryCastSpell(HunterTrap_Ice, me) == SpellCastResult::SPELL_CAST_OK)
		return;
	else if (TryCastSpell(HunterTrap_Frozen, me) == SpellCastResult::SPELL_CAST_OK)
		return;
	//if (HunterIDLE_DragonAura)
	//{
	//	if (!me->HasAura(HunterIDLE_DragonAura) && TryCastSpell(HunterIDLE_DragonAura, me) == SpellCastResult::SPELL_CAST_OK)
	//		return;
	//}
	//else
	//{
	//	if (!me->HasAura(HunterIDLE_DodgeAura) && TryCastSpell(HunterIDLE_DodgeAura, me) == SpellCastResult::SPELL_CAST_OK)
	//		return;
	//}
	if (enemys.size() > 1 && TryCastSpell(HunterMelee_NoDamage, me) == SpellCastResult::SPELL_CAST_OK)
		return;
	if (m_BotTalentType == 2 && HunterMelee_BackRoot)
	{
		if (TryCastSpell(HunterMelee_BackRoot, pRndPlayer) == SpellCastResult::SPELL_CAST_OK)
			return;
	}
	if (!pRndPlayer->HasAura(HunterMelee_DecSpeed) && TryCastSpell(HunterMelee_DecSpeed, pRndPlayer) == SpellCastResult::SPELL_CAST_OK)
		return;
	bool hasRoot = HasRootMechanic();
	if (hasRoot && HunterAssist_ClearRoot && TryCastSpell(HunterAssist_ClearRoot, me) == SpellCastResult::SPELL_CAST_OK)
		return;
	if (m_BotTalentType == 0)
	{
		if (hasRoot && HunterAssist_PetRage && TryCastSpell(HunterAssist_PetRage, me) == SpellCastResult::SPELL_CAST_OK)
			return;
		if (TryCastSpell(HunterAssist_PetStun, pRndPlayer) == SpellCastResult::SPELL_CAST_OK)
			return;
	}
	if (enemys.size() > 1 && TryCastSpell(HunterAssist_FalseDead, me) == SpellCastResult::SPELL_CAST_OK)
		return;
	if (!me->HasAura(HunterMelee_NextAtt) && TryCastSpell(HunterMelee_NextAtt, pRndPlayer) == SpellCastResult::SPELL_CAST_OK)
		return;
	if (TryCastSpell(HunterMelee_MeleeAtt, pRndPlayer) == SpellCastResult::SPELL_CAST_OK)
		return;

	NearUnitVec& farEnemys = SearchFarEnemy(NEEDFLEE_CHECKRANGE + 1, BOTAI_RANGESPELL_DISTANCE);
	if (farEnemys.size() > 0)
	{
		for (Unit* enemy : farEnemys)
		{
			if (TargetIsSuppress(enemy))
				continue;
			if (enemy->GetHealthPct() < 20)
			{
				if (TryCastSpell(HunterShot_KillShot, enemy) == SpellCastResult::SPELL_CAST_OK)
					return;
			}
			if (enemy->HasUnitState(UNIT_STATE_CASTING))
			{
				if (m_BotTalentType == 2)
				{
					if (TryCastSpell(HunterShot_CharmShot, enemy) == SpellCastResult::SPELL_CAST_OK)
						return;
				}
				else if (m_BotTalentType == 1)
				{
					if (TryCastSpell(HunterShot_Silence, enemy) == SpellCastResult::SPELL_CAST_OK)
						return;
				}
			}
			if (m_BotTalentType == 1)
			{
				if (TryCastSpell(HunterShot_Aim, enemy) == SpellCastResult::SPELL_CAST_OK)
					return;
			}
			else if (m_BotTalentType == 2)
			{
				if (TryCastSpell(HunterShot_Explode, enemy) == SpellCastResult::SPELL_CAST_OK)
					return;
				if (TryCastSpell(HunterTrap_Shot, enemy) == SpellCastResult::SPELL_CAST_OK)
					return;
			}
			if (TryCastSpell(HunterShot_MgcShot, enemy) == SpellCastResult::SPELL_CAST_OK)
				return;
			return;
		}
	}
}

bool FieldHunterAI::ProcessNormalSpell()
{
	if (me->HasUnitState(UNIT_STATE_CASTING))
		return true;
	if (!m_IsSupplemented)
	{
		m_IsSupplemented = true;
		std::lock_guard<std::mutex> lock(m_ItemLock);
		me->SupplementAmmo();
		return true;
	}

	//if (me->GetPetGUID().IsEmpty() && CanCastSpell(HunterIDLE_SummonPet, me) == SpellCastResult::SPELL_CAST_OK)
	//	return false;
	if (!me->HasAura(m_UseMountID))
	{
		Pet* pPet = me->GetPet();
		if (pPet && !pPet->IsAlive())
		{
			m_Movement->ClearMovement();
			return TryCastSpell(HunterIDLE_RevivePet, me) == SpellCastResult::SPELL_CAST_OK;
		}
		else if (pPet && pPet->GetHealthPct() < 85 && !pPet->HasAura(HunterAssist_HealPet))
		{
			if (TryCastSpell(HunterAssist_HealPet, pPet) == SpellCastResult::SPELL_CAST_OK)
				return false;
		}
		else if (!pPet && TryCastSpell(HunterIDLE_SummonPet, me) == SpellCastResult::SPELL_CAST_OK)
		{
			return false;
		}
		else if (me->GetPetGUID().IsEmpty())
		{
			//TC_LOG_INFO("BotBGAI", "Hunter Ai check pet, is no pet!");
			if (m_OptionalPreparation.Begin(0x100000000ULL, getMSTime(), 15000))
                PlayerBotSetting::CheckHunterPet(me);
            return me->HasUnitState(UNIT_STATE_CASTING);
		}
		PetAction(pPet, NULL);
	}
	if (me->HasAura(m_UseMountID))
		return false;
	if (m_BotTalentType == 1)
	{
		if (HunterIDLE_ShotAura && !me->HasAura(HunterIDLE_ShotAura) && TryCastSpell(HunterIDLE_ShotAura, me) == SpellCastResult::SPELL_CAST_OK)
			return false;
	}
	//if (HunterIDLE_DragonAura)
	//{
	//	if (!me->HasAura(HunterIDLE_DragonAura) && TryCastSpell(HunterIDLE_DragonAura, me) == SpellCastResult::SPELL_CAST_OK)
	//		return false;
	//}
	//else
	//{
	//	if (!me->HasAura(HunterIDLE_EagleAura) && TryCastSpell(HunterIDLE_EagleAura, me) == SpellCastResult::SPELL_CAST_OK)
	//		return false;
	//}

	return TryUpMount();
}

void FieldHunterAI::ProcessMeleeSpell(Unit* pTarget)
{
    if (IsMeleeBotAI())
        ProcessRangeSpell(pTarget);
}

void FieldHunterAI::ProcessRangeSpell(Unit* pTarget)
{
    if (!pTarget || !pTarget->isAlive() || !me->IsValidAttackTarget(pTarget) ||
        me->HasUnitState(UNIT_STATE_CASTING) || BotUtility::IsCombatControl(pTarget))
        return;

    float const focus = me->GetPowerPct(POWER_FOCUS);
    bool const audit = sConfigMgr->GetIntDefault("PlayerBot.CombatSpellAudit", 0) != 0;
    auto cast = [&](uint32 spellId, Unit* target)
    {
        if (!me->HasSpell(spellId) || TryCastSpell(spellId, target) != SPELL_CAST_OK)
            return false;
        if (audit)
            TC_LOG_INFO(LOG_FILTER_PLAYER, "HUNTER_ROTATION_CAST account=%u spec=%u mode=world spell=%u focus=%.1f target=%s",
                me->GetSession()->GetAccountId(), me->GetSpecializationId(), spellId, double(focus), target->GetName());
        return true;
    };

    Pet* pet = me->GetPet();
    if (!pet && cast(HunterIDLE_SummonPet, me))
        return;
    bool const activePet = pet && pet->isAlive() && pet->IsInWorld() && pet->GetMap() == me->GetMap() && me->InSamePhase(pet);
    if (activePet)
    {
        PetAction(pet, pTarget);
        if (pet->GetHealthPct() < 65.0f && !pet->HasAura(136) && !pet->HasAura(HunterAssist_HealPet) &&
            (cast(136, pet) || cast(HunterAssist_HealPet, pet))) // Mend Pet
            return;
    }
    if (BotUtility::TryCombatInterrupt(me, pTarget, m_Movement))
        return;

    Creature const* creature = pTarget->ToCreature();
    bool const boss = creature && (creature->IsDungeonBoss() || creature->isWorldBoss());
    unsigned const engaged = pTarget->GetCharmerOrOwnerPlayerOrPlayerItself() ? 0u :
        HunterRotation::EngagedPveTargets(me, pTarget);
    switch (me->GetSpecializationId())
    {
    case HunterRotation::BeastMastery:
        if (activePet)
        {
            if (boss && cast(193530, me)) return; // Aspect of the Wild
            if (cast(19574, me)) return; // Bestial Wrath
            if (HunterRotation::NeedsBeastCleave(me, pTarget, engaged) && cast(2643, pTarget)) return;
            if (cast(34026, pTarget)) return; // Kill Command
            if (cast(217200, pTarget) || cast(120679, pTarget)) return; // Dire Frenzy / Dire Beast
        }
        if ((!activePet || !me->HasSpell(34026) || focus >= 70.0f) && cast(193455, pTarget)) return; // Cobra Shot
        break;
    case HunterRotation::Marksmanship:
    {
        auto mark = pTarget->GetAura(185365, me->GetGUID());
        auto vulnerable = pTarget->GetAura(187131, me->GetGUID());
        auto aimedShot = sSpellMgr->GetSpellInfo(19434);
        if (boss && cast(193526, me)) return; // Trueshot
        if (mark && engaged && cast(185901, pTarget)) return; // Marked Shot
        if (vulnerable && aimedShot && vulnerable->GetDuration() > int32(aimedShot->CalcCastTime(me)) &&
            cast(19434, pTarget)) return;
        if (cast(204147, pTarget)) return; // Windburst
        if (engaged >= 3 && (me->HasAura(223138) || me->HasAura(193526)) && cast(2643, pTarget)) return;
        if (focus >= 85.0f && cast(19434, pTarget)) return;
        if (engaged >= 3 && cast(2643, pTarget)) return;
        if (engaged && cast(214579, pTarget)) return; // Sidewinders
        break;
    }
    case HunterRotation::Survival:
    {
        if (!me->IsWithinMeleeRange(pTarget))
            return;
        auto lacerate = pTarget->GetAura(185855, me->GetGUID());
        auto fury = me->GetAura(HunterRotation::MongooseFury);
        if (boss && cast(186289, me)) return; // Aspect of the Eagle
        if (fury && fury->GetStackAmount() >= 5 && engaged && cast(203415, pTarget)) return; // Fury of the Eagle
        if ((!lacerate || (lacerate->GetDuration() >= 0 && lacerate->GetDuration() <= 3000)) &&
            cast(185855, pTarget)) return;
        if (HunterRotation::ShouldSpendMongooseBite(me) && cast(HunterRotation::MongooseBite, pTarget)) return;
        if (activePet && cast(202800, pTarget)) return; // Flanking Strike
        if (engaged >= 3 && (cast(212436, pTarget) || cast(187708, pTarget))) return; // Butchery / Carve
        cast(186270, pTarget); // Raptor Strike
        return;
    }
    default:
        break;
    }
    // Hunters who have not yet trained the spec's filler still use their learned shot.
    if (!cast(185358, pTarget)) // Arcane Shot
        cast(3044, pTarget);
}

void FieldHunterAI::PetAction(Pet* pPet, Unit* pTarget)
{
	if (!pPet)
		return;
	if (pPet->GetVictim() == pTarget)
		return;
	WorldSession* pSession = me->GetSession();
	if (pTarget)
		pSession->HandlePetActionHelper(pPet, pPet->GetGUID(), 2, 7, pTarget->GetGUID());
	else
		pSession->HandlePetActionHelper(pPet, pPet->GetGUID(), 1, 7, ObjectGuid::Empty);
}

bool FieldHunterAI::HasRootMechanic()
{
	if (HasAuraMechanic(me, Mechanics::MECHANIC_CHARM) ||
		HasAuraMechanic(me, Mechanics::MECHANIC_FEAR) ||
		HasAuraMechanic(me, Mechanics::MECHANIC_ROOT) ||
		HasAuraMechanic(me, Mechanics::MECHANIC_SLEEP) ||
		HasAuraMechanic(me, Mechanics::MECHANIC_POLYMORPH) ||
		HasAuraMechanic(me, Mechanics::MECHANIC_HORROR) ||
		HasAuraMechanic(me, Mechanics::MECHANIC_STUN))
		return true;
	return false;
}

bool FieldHunterAI::TargetIsSuppress(Unit* pTarget)
{
	if (HasAuraMechanic(pTarget, Mechanics::MECHANIC_CHARM) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_FEAR) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_ROOT) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_SLEEP) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_POLYMORPH) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_HORROR) ||
		HasAuraMechanic(pTarget, Mechanics::MECHANIC_STUN))
		return true;
	return false;
}
