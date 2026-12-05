#ifndef CLASS_HALL_ARTIFACT_CHOICE_H
#define CLASS_HALL_ARTIFACT_CHOICE_H

#include "Define.h"

class Player;

namespace ClassHallArtifactChoice
{
    bool IsManaged(uint32 choiceId, uint32 responseId);
    bool IsAvailable(Player const& player, uint32 choiceId, uint32 responseId);
    void Apply(Player& player, uint32 choiceId, uint32 responseId, uint32 spellId);
    void Recover(Player& player);
}

#endif
