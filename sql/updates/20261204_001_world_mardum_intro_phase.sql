-- Cast the arrival scene only before both the tracking quest and The Invasion Begins.
-- Status mask 1 matches QUEST_STATUS_NONE.
UPDATE `spell_area`
SET `quest_start` = 40077, `quest_start_status` = 1,
    `quest_end` = 40076, `quest_end_status` = 1
WHERE `spell` = 193525 AND `area` = 7705
  AND `quest_start` IN (0, 40077) AND `quest_end` IN (40076, 40077);

UPDATE `quest_template_addon`
SET `PrevQuestID` = 40076
WHERE `ID` = 40077 AND `PrevQuestID` = 0;

-- The permanent copies stand in formation until the player accepts the quest.
UPDATE `creature`
SET `MovementType` = 0
WHERE `map` = 1481 AND `MovementType` = 2
  AND ((`guid` = 367297 AND `id` = 98227) OR (`guid` = 367298 AND `id` = 99918));

-- Add the tracking quest to the same phase condition group that checks Q40077.
REPLACE INTO `conditions`
    (`SourceTypeOrReferenceId`, `SourceGroup`, `SourceEntry`, `SourceId`, `ElseGroup`,
     `ConditionTypeOrReference`, `ConditionTarget`, `ConditionValue1`, `ConditionValue2`,
     `ConditionValue3`, `NegativeCondition`, `ErrorTextId`, `ScriptName`, `Comment`)
VALUES
    (23, 7705, 3, 0, 1, 8, 0, 40076, 0, 0, 0, 0, '', 'Mardum: show phase 7000 after the arrival scene');
