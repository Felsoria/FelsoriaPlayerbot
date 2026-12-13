-- Remove the Twinblades cinematic from Vengeance choice 479 (spell 194940).
DELETE FROM `spell_linked_spell`
WHERE `spell_trigger` = 194940 AND `spell_effect` = 189916 AND `type` = 0;
