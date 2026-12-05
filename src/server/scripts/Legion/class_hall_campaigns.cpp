#include "ClassHallArtifactChoice.h"
#include "Player.h"
#include "GameObject.h"
#include "ObjectAccessor.h"
#include "Scenario.h"
#include "ScenarioMgr.h"
#include "SpellMgr.h"
#include "ScriptMgr.h"
#include "TemporarySummon.h"
#include "WorldSession.h"

namespace
{
    struct ArtifactPickup
    {
        uint32 Chest;
        uint32 Item;
        uint8 ClassId;
        uint32 MapId;
        uint32 ScenarioId;
        uint32 Step;
        uint32 QuestId;
        uint32 AlternateQuest;
    };

    // Native acquisition objects and final scenario stages from DemonCore.
    ArtifactPickup constexpr Pickups[] =
    {
        {247566, 128402, CLASS_DEATH_KNIGHT, 1489, 940, 9, 40740, 0},
        {247386, 128292, CLASS_DEATH_KNIGHT, 1480, 901, 6, 38990, 0},
        {246699, 128403, CLASS_DEATH_KNIGHT, 1533, 0, 0, 40934, 40986},
        {246437, 128858, CLASS_DRUID, 1533, 0, 0, 40838, 0},
        {248853, 128821, CLASS_DRUID, 1536, 990, 7, 40647, 0},
        {250386, 128860, CLASS_DRUID, 1612, 1108, 6, 42430, 0},
        {248499, 128306, CLASS_DRUID, 1599, 1061, 5, 41689, 0}
    };

    bool HasActiveQuest(Player const& player, uint32 quest)
    {
        if (!quest || player.IsQuestRewarded(quest))
            return false;
        QuestStatus status = player.GetQuestStatus(quest);
        return status == QUEST_STATUS_INCOMPLETE || status == QUEST_STATUS_COMPLETE;
    }

    bool IsAtPickup(Player const& player, ArtifactPickup const& pickup, bool allowNextStep)
    {
        if (!player.IsAlive() || player.IsBeingTeleported() || player.getClass() != pickup.ClassId ||
            player.GetMapId() != pickup.MapId ||
            (!HasActiveQuest(player, pickup.QuestId) && !HasActiveQuest(player, pickup.AlternateQuest)))
            return false;
        if (!pickup.ScenarioId)
            return true;
        Scenario* scenario = sScenarioMgr->GetScenario(player.GetInstanceId());
        return scenario && scenario->GetScenarioId() == pickup.ScenarioId &&
            (scenario->GetCurrentStep() == pickup.Step ||
             (allowNextStep && scenario->GetCurrentStep() == pickup.Step + 1));
    }

    class go_class_hall_artifact_pickup : public GameObjectScript
    {
    public:
        go_class_hall_artifact_pickup() : GameObjectScript("go_class_hall_artifact_pickup") { }

        bool OnGossipHello(Player* player, GameObject* chest) override
        {
            for (ArtifactPickup const& pickup : Pickups)
            {
                if (pickup.Chest != chest->GetEntry())
                    continue;

                bool ownsArtifact = player->HasItemCount(pickup.Item, 1, false);
                if (!IsAtPickup(*player, pickup, ownsArtifact) || !chest->isSpawned() ||
                    chest->HasFlag(GAMEOBJECT_FIELD_FLAGS, GO_FLAG_IN_USE | GO_FLAG_NOT_SELECTABLE) ||
                    player->GetMap() != chest->GetMap() || !player->InSamePhase(chest) ||
                    !player->canSeeOrDetect(chest) || !player->IsWithinLOSInMap(chest) ||
                    player->GetExactDist(chest) > 5.0f || chest->getLootState() == GO_JUST_DEACTIVATED)
                    return true;

                if (!ownsArtifact)
                    return false;

                // Present an actor-owned copy through the native completed-loot event.
                chest->SetLootState(GO_JUST_DEACTIVATED, player);
                player->UpdateAchievementCriteria(CRITERIA_TYPE_OWN_ITEM, pickup.Item, 1);
                return true;
            }
            return false;
        }
    };

    class scene_class_hall_artifact_equipment : public SceneTriggerScript
    {
    public:
        scene_class_hall_artifact_equipment() : SceneTriggerScript("scene_class_hall_artifact_equipment") { }

        bool OnTrigger(Player* player, SpellScene const* scene, std::string trigger) override
        {
            // Gate the existing-item equip spells on completion of their own scene.
            uint32 chest = 0;
            switch (scene->MiscValue)
            {
                case 1168: chest = 247566; break;
                case 1071: chest = 247386; break;
                case 1282: chest = 250386; break;
                default: return false;
            }

            for (ArtifactPickup const& pickup : Pickups)
                if (pickup.Chest == chest)
                    return trigger != "complete" || !player->HasSceneStatus(scene->MiscValue, SCENE_COMPLETE) ||
                        !IsAtPickup(*player, pickup, true) || !player->HasItemCount(pickup.Item, 1, false);
            return true;
        }
    };

    constexpr uint32 DreadscarRift = 1107;
    constexpr uint32 PathOfTheDreadscar = 40824;
    constexpr uint32 RitssynEntry = 101921;
    constexpr char DreadscarGuideState[] = "ClassHall.DreadscarGuide";
    Position const Plans = {3038.36f, 887.68f, 247.333f, 0.55016f};
    Position const RitssynPosition = {3043.24f, 890.639f, 247.241f, 3.69f};

    struct GuideState
    {
        uint32 Poll = 0;
        ObjectGuid Guide;
    };

    bool IsHuman(Player* player)
    {
        return player->GetSession() && !player->GetSession()->IsBotSession();
    }

    void ClearGuide(Player* player, GuideState& state)
    {
        if (Creature* guide = ObjectAccessor::GetCreature(*player, state.Guide))
            if (TempSummon* summon = guide->ToTempSummon())
                if (summon->GetSummonerGUID() == player->GetGUID())
                    summon->DespawnOrUnsummon();
        state.Guide.Clear();
    }

    void RecoverRitssyn(Player* player, GuideState& state)
    {
        std::list<Creature*> actors;
        player->GetCreatureListWithEntryInGrid(actors, RitssynEntry, 45.0f);
        for (Creature* actor : actors)
        {
            if (!actor->IsAlive() || !actor->InSamePhase(player) ||
                !actor->HasFlag(UNIT_FIELD_NPC_FLAGS, UNIT_NPC_FLAG_QUESTGIVER))
                continue;

            TempSummon* summon = actor->ToTempSummon();
            if (!summon || summon->GetSummonerGUID() == player->GetGUID())
                return;
        }

        // DemonCore restores a personal copy near the scouting board if the
        // original questgiver summoned by the quest is missing.
        if (TempSummon* guide = player->SummonCreature(RitssynEntry, RitssynPosition, TEMPSUMMON_TIMED_DESPAWN,
            60000, 0, player->GetGUID()))
        {
            guide->AddPlayerInPersonnalVisibilityList(player->GetGUID());
            guide->SetPhaseId(player->GetPhases(), true);
            guide->SetFlag(UNIT_FIELD_NPC_FLAGS, UNIT_NPC_FLAG_QUESTGIVER);
            state.Guide = guide->GetGUID();
        }
    }

    class player_class_hall_campaigns : public PlayerScript
    {
    public:
        player_class_hall_campaigns() : PlayerScript("player_class_hall_campaigns") { }

        void OnLogin(Player* player) override
        {
            if (IsHuman(player))
                ClassHallArtifactChoice::Recover(*player);
        }

        void OnMapChanged(Player* player) override
        {
            player->ClearOpenClassHallChoice();
        }

        void OnLogout(Player* player) override
        {
            if (player->getClass() == CLASS_WARLOCK && player->GetMapId() == DreadscarRift)
            {
                GuideState state = player->GetAnyDataContainer().GetValue<GuideState>(DreadscarGuideState, GuideState());
                ClearGuide(player, state);
            }
        }

        void OnUpdate(Player* player, uint32 diff) override
        {
            if (player->getClass() != CLASS_WARLOCK || player->GetMapId() != DreadscarRift || !IsHuman(player))
                return;

            GuideState state = player->GetAnyDataContainer().GetValue<GuideState>(DreadscarGuideState, GuideState());
            QuestStatus status = player->GetQuestStatus(PathOfTheDreadscar);
            if (status != QUEST_STATUS_INCOMPLETE && status != QUEST_STATUS_COMPLETE)
            {
                if (!state.Guide.IsEmpty())
                {
                    ClearGuide(player, state);
                    player->GetAnyDataContainer().Set<GuideState>(DreadscarGuideState, state);
                }
                return;
            }

            if (state.Poll > diff)
                state.Poll -= diff;
            else
            {
                state.Poll = 2000;
                if (player->IsAlive() && !player->IsBeingTeleported() && player->GetExactDist(&Plans) <= 35.0f)
                    RecoverRitssyn(player, state);
            }
            player->GetAnyDataContainer().Set<GuideState>(DreadscarGuideState, state);
        }
    };
}

void AddSC_class_hall_campaigns()
{
    new player_class_hall_campaigns();
    new go_class_hall_artifact_pickup();
    new scene_class_hall_artifact_equipment();
}
