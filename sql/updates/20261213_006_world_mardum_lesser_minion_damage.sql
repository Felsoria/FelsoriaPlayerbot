-- Prolifica's Lesser Minion (100286) is classified as trivial. The open-world
-- combat code treats that classification as elite when the multiplier is 1.0.
UPDATE `creature_template` AS minion
JOIN `creature_template_wdb` AS wdb ON wdb.`Entry` = minion.`entry` AND wdb.`Classification` = 6
SET minion.`dmg_multiplier` = 1.1
WHERE minion.`entry` = 100286 AND wdb.`Name1` = 'Lesser Minion'
  AND minion.`dmg_multiplier` IN (1.0, 7.0);
