-- Leech (198207) searches for a nearby creature to heal. Select King Voras.
INSERT INTO `conditions`
    (`SourceTypeOrReferenceId`, `SourceGroup`, `SourceEntry`, `ConditionTypeOrReference`,
     `ConditionTarget`, `ConditionValue1`, `ConditionValue2`, `Comment`)
SELECT 13, 1, 198207, 31, 0, 3, 97059, 'Leech: heal King Voras'
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `conditions` WHERE `SourceTypeOrReferenceId` = 13
                  AND `SourceEntry` = 198207 AND (`SourceGroup` & 1) = 1);

UPDATE `creature_template`
SET `ScriptName` = 'npc_mardum_voras_eggs'
WHERE `entry` = 100719 AND `AIName` = '' AND `ScriptName` = '';

SET @FelsoriaVorasReady =
    EXISTS (SELECT 1 FROM `creature` WHERE `guid` = 368978 AND `id` = 97059 AND `map` = 1481)
    AND EXISTS (SELECT 1 FROM `creature_template` WHERE `entry` = 97059 AND `AIName` = 'SmartAI'
                AND `ScriptName` IN ('', 'npc_mardum_king_voras'))
    AND EXISTS (SELECT 1 FROM `creature_template` WHERE `entry` = 100719 AND `ScriptName` = 'npc_mardum_voras_eggs')
    AND EXISTS (SELECT 1 FROM `creature_template` WHERE `entry` = 100703)
    AND EXISTS (SELECT 1 FROM `creature_template` WHERE `entry` = 100723)
    AND EXISTS (SELECT 1 FROM `creature_template_wdb` WHERE `Entry` = 100719 AND `Displayid1` = 67776)
    AND EXISTS (SELECT 1 FROM `conditions` WHERE `SourceTypeOrReferenceId` = 13 AND `SourceGroup` = 1
                AND `SourceEntry` = 198207 AND `ConditionTypeOrReference` = 31 AND `ConditionTarget` = 0
                AND `ConditionValue1` = 3 AND `ConditionValue2` = 97059 AND `NegativeCondition` = 0);

-- Remove only the four misplaced combat-capable placeholders in the Doom Fortress.
DELETE egg FROM `creature` AS egg
WHERE egg.`guid` IN (368273, 368277, 368284, 368285)
  AND egg.`id` = 100717 AND egg.`map` = 1481 AND egg.`zoneId` = 7705 AND egg.`areaId` = 7821
  AND egg.`modelid` = 0 AND egg.`MovementType` = 0 AND egg.`spawndist` = 0
  AND @FelsoriaVorasReady = 1
  AND NOT EXISTS (SELECT 1 FROM `creature_addon` WHERE `guid` = egg.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `creature_formations` WHERE egg.`guid` IN (`leaderGUID`, `memberGUID`))
  AND NOT EXISTS (SELECT 1 FROM `pool_creature` WHERE `guid` = egg.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `game_event_creature` WHERE `guid` = egg.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `game_event_model_equip` WHERE `guid` = egg.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `linked_respawn` WHERE egg.`guid` IN (`guid`, `linkedGuid`))
  AND NOT EXISTS (SELECT 1 FROM `smart_scripts`
                  WHERE `source_type` = 0 AND `entryorguid` = -CAST(egg.`guid` AS SIGNED));

UPDATE `creature_template`
SET `ScriptName` = 'npc_mardum_king_voras'
WHERE `entry` = 97059 AND `AIName` = 'SmartAI' AND `ScriptName` = '' AND @FelsoriaVorasReady = 1
  AND NOT EXISTS (SELECT 1 FROM `creature` WHERE `guid` IN (368273, 368277, 368284, 368285)
                  AND `id` = 100717 AND `map` = 1481);

INSERT IGNORE INTO `spell_script_names` (`spell_id`, `ScriptName`)
SELECT 198163, 'spell_mardum_voras_acid_spit' FROM DUAL
WHERE EXISTS (SELECT 1 FROM `creature_template` WHERE `entry` = 97059 AND `ScriptName` = 'npc_mardum_king_voras');

SET @FelsoriaVorasReady = NULL;
