-- Doom Fortress: six additional stationary spawns overlap an existing spawn of the same creature.
-- The listed records are 0.22 to 1.07 yards apart in the same or a covered phase list.
DELETE duplicate
FROM `creature` AS duplicate
JOIN (
    SELECT 368301 AS duplicate_guid, 368327 AS original_guid, 99759 AS entry, 1 AS long_phase
    UNION ALL SELECT 368348, 368353, 99759, 0
    UNION ALL SELECT 368350, 368353, 99759, 0
    UNION ALL SELECT 368365, 368351, 99759, 0
    UNION ALL SELECT 368357, 368302, 97706, 0
    UNION ALL SELECT 368358, 368302, 97706, 0
) AS pair ON duplicate.`guid` = pair.duplicate_guid AND duplicate.`id` = pair.entry
JOIN `creature` AS original ON original.`guid` = pair.original_guid AND original.`id` = pair.entry
WHERE duplicate.`map` = 1481
  AND duplicate.`zoneId` = 7705
  AND duplicate.`areaId` = 7821
  AND duplicate.`MovementType` = 0
  AND duplicate.`spawndist` = 0
  AND duplicate.`PhaseId` = CASE pair.long_phase
      WHEN 1 THEN '5837 5324 5203 5120 5117 5116 5115 5114 5113 5056'
      ELSE '5837 5324 5203 5117 5116 5114 5113 5056'
  END
  AND (pair.long_phase = 0 OR duplicate.`PhaseId` = original.`PhaseId`)
  AND POW(duplicate.`position_x` - original.`position_x`, 2)
      + POW(duplicate.`position_y` - original.`position_y`, 2)
      + POW(duplicate.`position_z` - original.`position_z`, 2) <= 1.21
  AND original.`PhaseId` IN (
      '5837 5324 5203 5117 5116 5114 5113 5056',
      '5837 5324 5203 5120 5117 5116 5115 5114 5113 5056'
  )
  AND (duplicate.`map`, duplicate.`zoneId`, duplicate.`areaId`, duplicate.`spawnMask`,
       duplicate.`phaseMask`, duplicate.`modelid`, duplicate.`equipment_id`,
       duplicate.`spawntimesecs`, duplicate.`spawndist`,
       duplicate.`currentwaypoint`, duplicate.`curhealth`, duplicate.`curmana`,
       duplicate.`MovementType`, duplicate.`npcflag`, duplicate.`npcflag2`,
       duplicate.`unit_flags`, duplicate.`unit_flags3`, duplicate.`dynamicflags`,
       duplicate.`AiID`, duplicate.`MovementID`, duplicate.`MeleeID`,
       duplicate.`isActive`, duplicate.`skipClone`, duplicate.`personal_size`,
       duplicate.`isTeemingSpawn`) =
      (original.`map`, original.`zoneId`, original.`areaId`, original.`spawnMask`,
       original.`phaseMask`, original.`modelid`, original.`equipment_id`,
       original.`spawntimesecs`, original.`spawndist`,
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
