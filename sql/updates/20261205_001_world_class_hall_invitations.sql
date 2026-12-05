-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_23_03_dalaran_class_invitations.sql (2026-11-09).
-- Fix legacy Dalaran introduction and campaign invitations with an allowed
-- quest-status mask. Legacy74 offers the invitation only after starting it;
-- NONE1 admits the fresh/abandoned quest instead. Preserve prerequisites,
-- class/race/gender filters, custom masks and the already repaired rows.
UPDATE `spell_area` a
JOIN (
 SELECT 216443 AS spell,7502 AS area,0 AS prerequisite,41052 AS quest,1 AS classMask UNION ALL
 SELECT 190886,7502,0,38710,2 UNION ALL
 SELECT 196908,7502,0,40384,4 UNION ALL
 SELECT 201208,7502,0,40832,8 UNION ALL
 SELECT 226409,7502,0,40705,16 UNION ALL
 SELECT 200023,7502,0,40714,32 UNION ALL
 SELECT 195356,7502,0,41035,128 UNION ALL
 SELECT 204860,7502,0,40716,256 UNION ALL
 SELECT 193978,7502,0,12103,512 UNION ALL
 SELECT 199277,7502,0,40643,1024 UNION ALL
 SELECT 224250,7581,40585,42597,1 UNION ALL
 SELECT 224350,7581,39756,42844,2 UNION ALL
 SELECT 224263,7581,40959,44090,4 UNION ALL
 SELECT 224286,7581,40997,43007,8 UNION ALL
 SELECT 224339,7581,41019,44100,16 UNION ALL
 SELECT 227342,7581,39799,44550,32 UNION ALL
 SELECT 227324,7581,41510,44544,64 UNION ALL
 SELECT 224338,7581,40824,44099,256 UNION ALL
 SELECT 224344,7581,40795,42186,512 UNION ALL
 SELECT 224335,7581,40653,42516,1024 UNION ALL
 SELECT 224244,7581,41069,42666,2048
) known ON a.`spell`=known.spell AND a.`area`=known.area
 AND a.`quest_start`=known.prerequisite AND a.`quest_end`=known.quest
 AND a.`classmask`=known.classMask
SET a.`quest_end_status`=1
WHERE a.`quest_end_status`=74 AND a.`autocast`=1
 AND ((known.prerequisite=0 AND a.`quest_start_status`=0)
   OR (known.prerequisite<>0 AND a.`quest_start_status`=64));

-- Native initial offer spells200023/195356 belong exclusively to DK/Mage.
-- Their templates lacked that class gate, creating foreign-class map offers.
UPDATE `quest_template_addon` SET `AllowableClasses`=32
WHERE `ID`=40714 AND `AllowableClasses`=0;
UPDATE `quest_template_addon` SET `AllowableClasses`=128
WHERE `ID`=41035 AND `AllowableClasses`=0;

-- Warrior invitation Eitrigg copied the Warlock acceptance quest ID.
UPDATE `smart_scripts` SET `event_param1`=41052
WHERE `entryorguid`=93775 AND `source_type`=0 AND `id`=2
 AND `event_type`=19 AND `event_param1`=40716 AND `action_type`=1 AND `link`=3;

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_23_06_priest_dalaran_messenger.sql (2026-11-09).
-- Hooded Priestess's native acceptance TALK points to missing LINK1.
-- Restore the same acceptance cleanup used by the other class messengers.
SET @priest_messenger = EXISTS (SELECT 1 FROM creature_template WHERE entry=101344 AND AIName='SmartAI' AND ScriptName='')
AND EXISTS (SELECT 1 FROM smart_scripts WHERE entryorguid=101344 AND source_type=0 AND id=0
 AND event_type=19 AND event_param1=40705 AND action_type=1 AND link=1);
INSERT INTO smart_scripts
 (entryorguid,source_type,id,link,event_type,event_chance,event_param1,action_type,action_param1,target_type,comment)
SELECT 101344,0,1,0,61,100,0,41,5000,1,'Priestly Matters - acceptance LINK - despawn after dialogue'
WHERE @priest_messenger AND NOT EXISTS (SELECT 1 FROM smart_scripts WHERE entryorguid=101344 AND source_type=0 AND id=1);

-- Native3850 summons the questgiver beside its player. Keep it available while
-- the player walks, personally visible, with the existing messenger timeout.
-- Do not graft a partial chain onto custom event slots or an existing bootstrap.
SET @priest_follow = @priest_messenger
AND NOT EXISTS (SELECT 1 FROM smart_scripts WHERE entryorguid=101344 AND source_type=0 AND (event_type=54 OR id IN (2,3,4)));
INSERT INTO smart_scripts
 (entryorguid,source_type,id,link,event_type,event_chance,action_type,action_param1,target_type,comment)
SELECT 101344,0,n.id,n.link,n.event_type,100,n.action_type,n.delay,n.target_type,n.comment
FROM (
 SELECT 2 AS id,3 AS link,54 AS event_type,29 AS action_type,0 AS delay,7 AS target_type,'Priestly Matters - summoned - follow player' AS comment UNION ALL
 SELECT 3,4,61,207,0,7,'Priestly Matters - LINK - personal visibility' UNION ALL
 SELECT 4,0,61,41,30000,1,'Priestly Matters - LINK - messenger timeout'
) n WHERE @priest_follow;
