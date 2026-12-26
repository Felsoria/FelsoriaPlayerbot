-- Bind instance state for Classic Dungeon Finder runs with no existing map script.
UPDATE `instance_template`
SET `script` = CASE `map`
    WHEN 34 THEN 'instance_stormwind_stockade'
    WHEN 389 THEN 'instance_ragefire_chasm'
    WHEN 429 THEN 'instance_dire_maul'
END
WHERE `map` IN (34, 389, 429) AND `script` = '';

-- Rollback for rows that had an empty script before this migration:
-- UPDATE `instance_template` SET `script` = '' WHERE (`map`, `script`) IN
-- ((34, 'instance_stormwind_stockade'), (389, 'instance_ragefire_chasm'), (429, 'instance_dire_maul'));
