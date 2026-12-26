-- Ragefire Chasm: keep the Raise Lava aura on a stationary, passive NPC.
UPDATE `creature_template` AS t
JOIN `creature` AS c ON c.`id` = t.`entry` AND c.`guid` = 188975 AND c.`map` = 389
JOIN `creature_template_addon` AS a ON a.`entry` = t.`entry` AND a.`auras` = '119436'
SET t.`AIName` = 'NullCreatureAI'
WHERE t.`entry` = 61560 AND t.`faction` = 16 AND t.`AIName` = '' AND t.`ScriptName` = '';

SELECT ROW_COUNT() AS `changed_rows`;
SELECT t.`entry`, t.`AIName`, a.`auras`
FROM `creature_template` AS t
LEFT JOIN `creature_template_addon` AS a ON a.`entry` = t.`entry`
WHERE t.`entry` = 61560;

-- Roll back if this migration set AIName on the verified row.
-- UPDATE `creature_template` AS t
-- JOIN `creature` AS c ON c.`id` = t.`entry` AND c.`guid` = 188975 AND c.`map` = 389
-- JOIN `creature_template_addon` AS a ON a.`entry` = t.`entry` AND a.`auras` = '119436'
-- SET t.`AIName` = ''
-- WHERE t.`entry` = 61560 AND t.`faction` = 16 AND t.`AIName` = 'NullCreatureAI' AND t.`ScriptName` = '';
