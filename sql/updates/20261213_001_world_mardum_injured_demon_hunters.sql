-- The injured Demon Hunters all use spell-click channel 192262.
UPDATE `creature_template`
SET `ScriptName` = 'npc_mardum_injured_demon_hunter'
WHERE `entry` IN (100543, 100545, 100548, 100549)
  AND `AIName` = '' AND `ScriptName` = '';

INSERT IGNORE INTO `spell_script_names` (`spell_id`, `ScriptName`)
VALUES (192262, 'spell_mardum_rescue_demon_hunter');
