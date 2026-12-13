-- Doom Fortress, Mardum (1481/7821): keep the documented original GUIDs.
-- The other records have the same placement and overlapping phase lists.
DELETE duplicate
FROM `creature` AS duplicate
JOIN (
    SELECT 368349 AS duplicate_guid, 368300 AS original_guid, 99759 AS entry
    UNION ALL SELECT 368354, 368300, 99759
    UNION ALL SELECT 368364, 368300, 99759
    UNION ALL SELECT 368355, 368327, 99759
    UNION ALL SELECT 368363, 368353, 99759
    UNION ALL SELECT 368347, 368304, 99759
    UNION ALL SELECT 368356, 368302, 97706
    UNION ALL SELECT 368366, 368302, 97706
) AS pair ON duplicate.`guid` = pair.duplicate_guid AND duplicate.`id` = pair.entry
JOIN `creature` AS original ON original.`guid` = pair.original_guid AND original.`id` = pair.entry
WHERE duplicate.`map` = 1481
  AND duplicate.`zoneId` = 7705
  AND duplicate.`areaId` = 7821
  AND duplicate.`MovementType` = 0
  AND duplicate.`spawndist` = 0
  AND duplicate.`PhaseId` = '5837 5324 5203 5117 5116 5114 5113 5056'
  AND original.`PhaseId` IN (
      '5837 5324 5203 5117 5116 5114 5113 5056',
      '5837 5324 5203 5120 5117 5116 5115 5114 5113 5056'
  )
  AND (duplicate.`map`, duplicate.`zoneId`, duplicate.`areaId`, duplicate.`spawnMask`,
       duplicate.`phaseMask`, duplicate.`modelid`, duplicate.`equipment_id`,
       duplicate.`position_x`, duplicate.`position_y`, duplicate.`position_z`,
       duplicate.`orientation`, duplicate.`spawntimesecs`, duplicate.`spawndist`,
       duplicate.`currentwaypoint`, duplicate.`curhealth`, duplicate.`curmana`,
       duplicate.`MovementType`, duplicate.`npcflag`, duplicate.`npcflag2`,
       duplicate.`unit_flags`, duplicate.`unit_flags3`, duplicate.`dynamicflags`,
       duplicate.`AiID`, duplicate.`MovementID`, duplicate.`MeleeID`,
       duplicate.`isActive`, duplicate.`skipClone`, duplicate.`personal_size`,
       duplicate.`isTeemingSpawn`) =
      (original.`map`, original.`zoneId`, original.`areaId`, original.`spawnMask`,
       original.`phaseMask`, original.`modelid`, original.`equipment_id`,
       original.`position_x`, original.`position_y`, original.`position_z`,
       original.`orientation`, original.`spawntimesecs`, original.`spawndist`,
       original.`currentwaypoint`, original.`curhealth`, original.`curmana`,
       original.`MovementType`, original.`npcflag`, original.`npcflag2`,
       original.`unit_flags`, original.`unit_flags3`, original.`dynamicflags`,
       original.`AiID`, original.`MovementID`, original.`MeleeID`,
       original.`isActive`, original.`skipClone`, original.`personal_size`,
       original.`isTeemingSpawn`)
  AND NOT EXISTS (SELECT 1 FROM `creature_addon` WHERE `guid` = duplicate.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `creature_formations` WHERE duplicate.`guid` IN (`leaderGUID`, `memberGUID`))
  AND NOT EXISTS (SELECT 1 FROM `pool_creature` WHERE `guid` = duplicate.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `game_event_creature` WHERE `guid` = duplicate.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `game_event_model_equip` WHERE `guid` = duplicate.`guid`)
  AND NOT EXISTS (SELECT 1 FROM `linked_respawn` WHERE duplicate.`guid` IN (`guid`, `linkedGuid`))
  AND NOT EXISTS (
      SELECT 1 FROM `smart_scripts`
      WHERE `source_type` = 0 AND `entryorguid` = -CAST(duplicate.`guid` AS SIGNED)
  );
