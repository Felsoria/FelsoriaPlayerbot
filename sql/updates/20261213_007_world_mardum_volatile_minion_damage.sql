-- Mardum's Volatile Minion uses the same trivial classification as Lesser Minion.
UPDATE `creature_template` AS minion
JOIN `creature_template_wdb` AS wdb ON wdb.`Entry` = minion.`entry` AND wdb.`Classification` = 6
SET minion.`dmg_multiplier` = 1.1
WHERE minion.`entry` = 96280 AND wdb.`Name1` = 'Volatile Minion'
  AND minion.`dmg_multiplier` IN (1.0, 7.0);
