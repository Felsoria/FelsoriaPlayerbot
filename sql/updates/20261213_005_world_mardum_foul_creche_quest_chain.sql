-- Hidden No More opens all three Mardum branches in parallel.
-- The loader also derives a prerequisite from another row's NextQuestID.
-- Keep the three branches required at Fel Secrets through The Imp Mother's Tome.
UPDATE `quest_template_addon` AS creche
JOIN `quest_template_addon` AS bombardment ON bombardment.`ID` = 38727
JOIN `quest_template_addon` AS legion ON legion.`ID` = 38819
JOIN `quest_template_addon` AS tome ON tome.`ID` = 40222
JOIN `quest_template_addon` AS secrets ON secrets.`ID` = 40051
SET creche.`PrevQuestID` = 39495,
    bombardment.`NextQuestID` = 0,
    tome.`ExclusiveGroup` = -38727
WHERE creche.`ID` = 38725
  AND creche.`PrevQuestID` IN (38727, 39495)
  AND creche.`NextQuestID` = 40222
  AND bombardment.`PrevQuestID` = 39495
  AND bombardment.`NextQuestID` IN (38725, 0)
  AND bombardment.`ExclusiveGroup` = -38727
  AND legion.`PrevQuestID` = 39495
  AND legion.`ExclusiveGroup` = -38727
  AND tome.`PrevQuestID` = 38725
  AND tome.`NextQuestID` = 40051
  AND tome.`ExclusiveGroup` IN (0, -38727)
  AND secrets.`PrevQuestID` = 40222;
