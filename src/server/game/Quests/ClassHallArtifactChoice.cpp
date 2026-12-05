/*
 * Legion 7.3.5 artifact response mappings from LegionCore-7.3.5, as ported
 * by DemonCore in class_hall_artifact_onboarding.cpp.
 */

#include "ClassHallArtifactChoice.h"
#include "Player.h"
#include "QuestData.h"

#include <algorithm>
#include <array>

namespace
{
    struct ArtifactRoute
    {
        uint32 ChoiceId;
        uint32 ResponseId;
        uint8 ClassId;
        uint32 ChosenQuestId;
        uint32 QuestId;
    };

    // IDs are the 7.3.5 PlayerChoice rows in the world database.  Several
    // public Legion forks use older response IDs, which do not match this DB.
    std::array<ArtifactRoute, 35> constexpr ArtifactRoutes =
    {{
        // Warrior: Strom'kar, Scale of the Earth-Warder, Warswords
        { 236, 491, CLASS_WARRIOR,      40582, 41105 },
        { 236, 492, CLASS_WARRIOR,      40580, 39191 },
        { 236, 493, CLASS_WARRIOR,      40581, 40043 },

        // Paladin: The Silver Hand, Truthguard, Ashbringer
        { 235, 488, CLASS_PALADIN,      40410, 42231 },
        { 235, 489, CLASS_PALADIN,      40411, 42000 },
        { 235, 490, CLASS_PALADIN,      40409, 42770 },

        // Hunter: Titanstrike, Talonclaw, Thas'dorah
        { 240, 504, CLASS_HUNTER,       40621, 41541 },
        { 240, 505, CLASS_HUNTER,       40619, 41542 },
        { 240, 506, CLASS_HUNTER,       40620, 41540 },

        // Rogue: The Kingslayers, The Dreadblades, Fangs of the Devourer
        { 262, 568, CLASS_ROGUE,        40842, 42501 },
        { 262, 569, CLASS_ROGUE,        40843, 40847 },
        { 262, 570, CLASS_ROGUE,        40844, 41919 },

        // Priest: T'uure, Xal'atath, Light's Wrath
        { 248, 532, CLASS_PRIEST,       40708, 41957 },
        { 248, 533, CLASS_PRIEST,       40707, 40710 },
        { 248, 534, CLASS_PRIEST,       40709, 41625 },

        // Death knight: Maw of the Damned, Blades of the Fallen Prince, Apocalypse
        { 253, 541, CLASS_DEATH_KNIGHT, 40722, 40740 },
        { 253, 542, CLASS_DEATH_KNIGHT, 40723, 38990 },
        { 253, 543, CLASS_DEATH_KNIGHT, 40724, 40930 },

        // Shaman: Doomhammer, Fist of Ra-den, Sharas'dal
        { 266, 587, CLASS_SHAMAN,       41328, 40224 },
        { 266, 588, CLASS_SHAMAN,       41329, 39771 },
        { 266, 589, CLASS_SHAMAN,       41330, 40341 },

        // Mage: Aluneth, Felo'melorn, Ebonchill
        { 265, 584, CLASS_MAGE,         41079, 42001 },
        { 265, 585, CLASS_MAGE,         41080, 40267 },
        { 265, 586, CLASS_MAGE,         41081, 42452 },

        // Warlock: Ulthalesh, Skull of the Man'ari, Scepter of Sargeras
        { 245, 523, CLASS_WARLOCK,      40686, 40495 },
        { 245, 524, CLASS_WARLOCK,      40688, 42128 },
        { 245, 525, CLASS_WARLOCK,      40687, 43100 },

        // Monk: Fu Zan, Sheilun, Fists of the Heavens
        { 242, 511, CLASS_MONK,         40640, 42762 },
        { 242, 512, CLASS_MONK,         40639, 41003 },
        { 242, 513, CLASS_MONK,         40638, 40569 },

        // Druid: Scythe of Elune, Fangs of Ashamane, Claws of Ursoc, G'Hanir
        { 247, 529, CLASS_DRUID,        40781, 40783 },
        { 247, 530, CLASS_DRUID,        40701, 42428 },
        { 247, 531, CLASS_DRUID,        40702, 41468 },
        { 247, 545, CLASS_DRUID,        40703, 40649 },

        // Vengeance uses this port. Keep the existing Havoc response on its original path.
        { 255, 547, CLASS_DEMON_HUNTER, 40818, 41803 }
    }};

    ArtifactRoute const* FindRoute(uint32 choiceId, uint32 responseId)
    {
        auto route = std::find_if(ArtifactRoutes.begin(), ArtifactRoutes.end(),
            [=](ArtifactRoute const& entry)
            {
                return entry.ChoiceId == choiceId && entry.ResponseId == responseId;
            });
        return route != ArtifactRoutes.end() ? &*route : nullptr;
    }

    struct SelectionObjective
    {
        uint8 ClassId;
        uint32 QuestId;
        uint32 Credit;
    };

    SelectionObjective constexpr SelectionObjectives[] =
    {
        { CLASS_WARRIOR,      40579, 100583 },
        { CLASS_WARRIOR,      40590, 100583 },
        { CLASS_PALADIN,      40408, 90369 },
        { CLASS_HUNTER,       40618, 104634 },
        { CLASS_ROGUE,        40840, 105953 },
        { CLASS_PRIEST,       40706, 100583 },
        { CLASS_DEATH_KNIGHT, 40715, 101441 },
        { CLASS_SHAMAN,       41335, 96527 },
        { CLASS_MAGE,         41085, 103037 },
        { CLASS_WARLOCK,      40684, 101095 },
        { CLASS_MONK,         40636, 100438 },
        { CLASS_DRUID,        40646, 101296 },
        { CLASS_DEMON_HUNTER, 40814, 105177 },
        { CLASS_DEMON_HUNTER, 40816, 105177 }
    };

    bool HasMarker(Player const& player, ArtifactRoute const& route)
    {
        return player.IsQuestRewarded(route.ChosenQuestId) ||
            player.GetQuestStatus(route.ChosenQuestId) == QUEST_STATUS_COMPLETE;
    }

    bool IsAvailable(Player const& player, ArtifactRoute const& route)
    {
        return player.getClass() == route.ClassId && player.getLevel() >= 98 &&
            !player.IsQuestRewarded(route.QuestId) &&
            player.GetQuestStatus(route.QuestId) != QUEST_STATUS_COMPLETE;
    }

    bool NeedsSelectionCredit(Player const& player)
    {
        return std::any_of(std::begin(SelectionObjectives), std::end(SelectionObjectives),
            [&](SelectionObjective const& objective)
            {
                return player.getClass() == objective.ClassId &&
                    player.GetQuestStatus(objective.QuestId) == QUEST_STATUS_INCOMPLETE &&
                    !player.GetQuestObjectiveData(objective.QuestId, objective.Credit);
            });
    }

    void Advance(Player& player, ArtifactRoute const& route)
    {
        if (!HasMarker(player, route))
            return;

        Quest const* nextQuest = nullptr;
        if (!player.IsQuestRewarded(route.QuestId) && player.GetQuestStatus(route.QuestId) == QUEST_STATUS_NONE)
        {
            nextQuest = sQuestDataStore->GetQuestTemplate(route.QuestId);
            if (!nextQuest || !player.CanAddQuest(nextQuest, true))
                return;
        }

        for (SelectionObjective const& objective : SelectionObjectives)
            if (player.getClass() == objective.ClassId &&
                player.GetQuestStatus(objective.QuestId) == QUEST_STATUS_INCOMPLETE &&
                !player.GetQuestObjectiveData(objective.QuestId, objective.Credit))
                player.KilledMonsterCredit(objective.Credit);

        if (nextQuest && player.CanTakeQuest(nextQuest, false))
            player.AddQuest(nextQuest, nullptr);
    }
}

bool ClassHallArtifactChoice::IsManaged(uint32 choiceId, uint32 responseId)
{
    return FindRoute(choiceId, responseId) != nullptr;
}

bool ClassHallArtifactChoice::IsAvailable(Player const& player, uint32 choiceId, uint32 responseId)
{
    ArtifactRoute const* route = FindRoute(choiceId, responseId);
    return route && ::IsAvailable(player, *route);
}

void ClassHallArtifactChoice::Apply(Player& player, uint32 choiceId, uint32 responseId, uint32 spellId)
{
    ArtifactRoute const* route = FindRoute(choiceId, responseId);
    if (!route || !::IsAvailable(player, *route) || !spellId)
        return;

    if (!HasMarker(player, *route))
        player.CastSpell(&player, spellId, true);

    Advance(player, *route);
}

void ClassHallArtifactChoice::Recover(Player& player)
{
    if (player.getLevel() < 98 || !NeedsSelectionCredit(player))
        return;

    for (ArtifactRoute const& route : ArtifactRoutes)
        if (player.getClass() == route.ClassId && HasMarker(player, route))
        {
            Advance(player, route);
            return;
        }
}
