-- The Doom Fortress copy of Battlelord Gaardoun uses his existing spellclick.
-- Effect 1 of 191481 uses TARGET_UNIT_NEARBY_ENTRY. Restrict its search to the captive.
INSERT INTO `conditions`
    (`SourceTypeOrReferenceId`, `SourceGroup`, `SourceEntry`, `ConditionTypeOrReference`,
     `ConditionTarget`, `ConditionValue1`, `ConditionValue2`, `Comment`)
SELECT 13, 2, 191481, 31, 0, 3, 97459, 'Freeing Battlelord Gaardoun: target the captive'
FROM DUAL
WHERE EXISTS (SELECT 1 FROM `creature` WHERE `guid` = 368265 AND `id` = 97459 AND `map` = 1481)
  AND NOT EXISTS (SELECT 1 FROM `conditions` WHERE `SourceTypeOrReferenceId` = 13
                  AND `SourceEntry` = 191481 AND (`SourceGroup` & 2) = 2);

UPDATE `creature_template`
SET `ScriptName` = 'npc_mardum_captive_gaardoun'
WHERE `entry` = 97459 AND `AIName` = '' AND `ScriptName` = ''
  AND EXISTS (SELECT 1 FROM `creature` WHERE `guid` = 368265 AND `id` = 97459 AND `map` = 1481)
  AND EXISTS (SELECT 1 FROM `npc_spellclick_spells`
              WHERE `npc_entry` = 97459 AND `spell_id` = 191481 AND `cast_flags` = 1)
  AND EXISTS (SELECT 1 FROM `conditions` WHERE `SourceTypeOrReferenceId` = 13 AND `SourceGroup` = 2
              AND `SourceEntry` = 191481 AND `ConditionTypeOrReference` = 31 AND `ConditionTarget` = 0
              AND `ConditionValue1` = 3 AND `ConditionValue2` = 97459 AND `NegativeCondition` = 0);

-- Give the post-fight line its own group so it cannot pick the captive greeting.
UPDATE `creature_text`
SET `GroupID` = 4, `MinTimer` = 0, `MaxTimer` = 0
WHERE `Entry` = 97459 AND `GroupID` = 3 AND `BroadcastTextID` = 99260
  AND EXISTS (SELECT 1 FROM `creature_template`
              WHERE `entry` = 97459 AND `ScriptName` = 'npc_mardum_captive_gaardoun');
