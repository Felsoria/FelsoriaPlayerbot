-- Warlock introduction and Scepter scenario progression from DemonCore.

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_12_16_new_blood_ritual_handoff.sql (2026-11-09).
-- Jagganoth is summoned both by the Dalaran ritual and later by Calydus.
-- His opening knockback/dialogue was gated only by nearby Calydus (99178),
-- who is absent from the Dalaran ritual. Preserve that branch and allow the
-- ritual's Ritssyn (101456), as the existing continuation already requires.
INSERT IGNORE INTO `conditions`
(`SourceTypeOrReferenceId`,`SourceGroup`,`SourceEntry`,`SourceId`,`ElseGroup`,
 `ConditionTypeOrReference`,`ConditionTarget`,`ConditionValue1`,`ConditionValue2`,
 `ConditionValue3`,`NegativeCondition`,`ErrorTextId`,`ScriptName`,`Comment`)
SELECT 22,1,98831,0,1,29,0,101456,100,0,0,0,'','Jagganoth opening - Dalaran ritual near Ritssyn'
WHERE EXISTS (SELECT 1 FROM `conditions` WHERE `SourceTypeOrReferenceId`=22
 AND `SourceGroup`=1 AND `SourceEntry`=98831 AND `SourceId`=0
 AND `ConditionTypeOrReference`=29 AND `ConditionValue1`=99178 AND `NegativeCondition`=0)
AND NOT EXISTS (SELECT 1 FROM `conditions` WHERE `SourceTypeOrReferenceId`=22
 AND `SourceGroup`=1 AND `SourceEntry`=98831 AND `SourceId`=0 AND `ElseGroup`=1);

-- Normally Zelifrax's arrival at point 2 signals Jagganoth. If pathing never
-- delivers MovementInform, do not strand the ritual after "You will serve me".
-- Jagganoth's existing DATA_SET(1,1) event is non-repeatable: the timer cannot
-- restart an already-running capture. It grants no quest credit itself.
INSERT INTO `smart_scripts`
(`entryorguid`,`source_type`,`id`,`event_type`,`event_chance`,`event_flags`,
 `event_param1`,`event_param2`,`action_type`,`action_param1`,`action_param2`,
 `target_type`,`target_param1`,`target_param2`,`comment`)
SELECT 9879701,9,13,0,100,1,8000,8000,45,1,1,19,98831,30,
 'Ritual - fallback capture handoff after Zelifrax approach'
WHERE NOT EXISTS (SELECT 1 FROM `smart_scripts` WHERE `entryorguid`=9879701 AND `source_type`=9 AND `id`=13)
AND EXISTS (SELECT 1 FROM `smart_scripts` WHERE `entryorguid`=9879701 AND `source_type`=9 AND `id`=12
 AND `action_type`=69 AND `action_param1`=2)
AND EXISTS (SELECT 1 FROM `smart_scripts` WHERE `entryorguid`=98831 AND `source_type`=0 AND `id`=2
 AND `event_type`=38 AND `event_param1`=1 AND `event_param2`=1 AND (`event_flags` & 1)=1
 AND `action_type`=80 AND `action_param1`=9883100);

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_01_new_blood_capture_owner.sql (2026-11-09).
-- The previous fallback lived on Zelifrax: his MovementInform schedules his
-- despawn after 6 seconds, before the 8-second fallback can run. Jagganoth
-- remains for 300 seconds and must own the fallback instead.
DELETE FROM smart_scripts WHERE entryorguid=9879701 AND source_type=9 AND id=13
 AND action_type=45 AND action_param1=1 AND action_param2=1
 AND target_type=19 AND target_param1=98831 AND event_param1=8000;

-- DATA_SET has no invoker. Its condition is evaluated on Jagganoth, not the
-- personal actor that sent the signal. Do not require a surviving, same-phase
-- Ritssyn to find the capture recipient; distinguish the Dalaran ritual from
-- the later Calydus scene by map. Preserve all other conditions.
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=3
 AND SourceEntry=98831 AND SourceId=0 AND ElseGroup=0
 AND ConditionTypeOrReference=29 AND ConditionTarget=0
 AND ConditionValue1=101456 AND ConditionValue2=100 AND NegativeCondition=0;
INSERT IGNORE INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
VALUES
 (22,3,98831,0,0,22,1,1502,0,0,0,'New Blood capture - Underbelly ritual'),
 (22,3,98831,0,1,22,1,1220,0,0,0,'New Blood capture - Dalaran ritual'),
 (22,5,98831,0,0,22,1,1502,0,0,0,'New Blood fallback - Underbelly only'),
 (22,5,98831,0,1,22,1,1220,0,0,0,'New Blood fallback - Dalaran only');

-- UPDATE (60), not an action inside a timed action list: SetData will start
-- Jagganoth's capture list, and SetScript9 forbids replacing a list while it
-- is being iterated. Both the normal callback and this timer use the SAME
-- non-repeatable DATA_SET event, so they cannot start the capture twice.
INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_chance,event_flags,event_param1,event_param2,
  action_type,action_param1,action_param2,target_type,comment)
VALUES (98831,0,4,60,100,1,18000,18000,45,1,1,1,
 'New Blood - Jagganoth owns capture fallback after Zelifrax challenge');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_02_new_blood_knockback_reset.sql (2026-11-09).
-- Jagganoth's arrival (200011 effect 0) uses an AREA_ENTRY target, without
-- implicit target conditions in the original data. This also knocks away
-- the Summoning Portal NPC and Zelifrax, who must remain free to challenge him.
-- Limit the Dalaran ritual to its four council members and participating
-- players. Preserve the existing targeting in the later map-1522 escape.
-- Condition target 0 = candidate, target 1 = caster. ElseGroup 0 is the
-- non-Dalaran branch; its two negative map conditions are ANDed.
INSERT IGNORE INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
VALUES
 (13,1,200011,0,0,22,1,1220,0,0,1,'New Blood knockback - preserve non-Dalaran scenes'),
 (13,1,200011,0,0,22,1,1502,0,0,1,'New Blood knockback - preserve non-Underbelly scenes'),
 (13,1,200011,0,1,31,0,4,0,0,0,'New Blood knockback - player'),
 (13,1,200011,0,1,9,0,40729,0,0,0,'New Blood knockback - active ritual participant'),
 (13,1,200011,0,2,31,0,3,101456,0,0,'New Blood knockback - Ritssyn'),
 (13,1,200011,0,3,31,0,3,101454,0,0,'New Blood knockback - Zinnin'),
 (13,1,200011,0,4,31,0,3,101455,0,0,'New Blood knockback - Shinfel'),
 (13,1,200011,0,5,31,0,3,101457,0,0,'New Blood knockback - Jubeka');

-- SetScript9 forbids replacing a timed list from inside that same list.
-- Inline the existing 10145601 recovery tail instead of calling it on self.
-- Preserve its 120s + 1s delay, evade/home action, 5s pause and restored flags.
-- Keep 10145601 itself intact. Match only the known broken call site.
UPDATE smart_scripts SET event_param1=121000,event_param2=121000,
 action_type=47,action_param1=0,action_param2=0,
 comment='New Blood - inline recovery - hide Ritssyn'
WHERE entryorguid=10145600 AND source_type=9 AND id=3 AND link=0
 AND event_param1=120000 AND event_param2=120000
 AND action_type=80 AND action_param1=10145601 AND action_param2=2 AND target_type=1;

INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_chance,event_param1,event_param2,
  action_type,action_param1,target_type,comment)
SELECT 10145600,9,tail.id+3,0,100,tail.event_param1,tail.event_param2,
 tail.action_type,tail.action_param1,1,'New Blood - inline Ritssyn recovery tail'
FROM smart_scripts tail
WHERE tail.entryorguid=10145601 AND tail.source_type=9 AND tail.id BETWEEN 1 AND 3 AND tail.link=0
 AND EXISTS (SELECT 1 FROM smart_scripts head WHERE head.entryorguid=10145600
  AND head.source_type=9 AND head.id=3 AND head.link=0 AND head.action_type=47
  AND head.action_param1=0 AND head.event_param1=121000
  AND head.comment='New Blood - inline recovery - hide Ritssyn');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_03_new_blood_personal_stage.sql (2026-11-09).
-- Requires the quest-owned summon cleanup introduced with c8c00961.
-- The ritual already summons its own council and portal. The unphased DB
-- copies stay visible after accepting 40729 and can receive the click instead
-- of the personal portal. Keep the waiting council in the existing pre-quest
-- phase (8392/200), which is removed on accept and restored on abandon.
UPDATE creature SET PhaseId='5436'
WHERE (map=1220 AND guid IN (146813192,146813194,146813198,146813200)
 OR map=1502 AND guid IN (146890500,146890497,146890506,146890507,146890499))
 AND id IN (98797,101454,101455,101456,101457) AND PhaseId='';

-- Map 1220 already has the correctly phased original questgiver, guid 365955.
DELETE FROM creature WHERE guid=146813196 AND id=101456 AND map=1220 AND PhaseId='';
DELETE FROM creature WHERE id=101433 AND
 ((guid=146813190 AND map=1220) OR (guid=146890511 AND map=1502));

-- A personal attempt must wait for the player. Previously the clickable
-- creature and visual disappeared after 140 seconds, and Ritssyn's timer
-- reset independently of the portal click. Abandon/reward/logout now owns
-- cleanup, so neither a late click nor a slow ritual needs that watchdog.
UPDATE smart_scripts SET action_param2=8,action_param3=0,
 comment='New Blood - summon quest-owned portal until attempt ends'
WHERE entryorguid=98797 AND source_type=0 AND id=2 AND action_type=12
 AND action_param1=101433 AND action_param2=1 AND action_param3=140000;
UPDATE smart_scripts SET action_param2=0,
 comment='New Blood - portal visual follows quest attempt'
WHERE entryorguid=98797 AND source_type=0 AND id=3 AND action_type=50
 AND action_param1=245958 AND action_param2=140;
DELETE FROM smart_scripts WHERE entryorguid=10145600 AND source_type=9 AND
 ((id=3 AND action_type=47 AND action_param1=0 AND event_param1=121000
   AND comment='New Blood - inline recovery - hide Ritssyn')
 OR (id BETWEEN 4 AND 6 AND comment='New Blood - inline Ritssyn recovery tail'));

-- A stale client click must not start the ritual without its active quest.
INSERT IGNORE INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,
  ConditionTypeOrReference,ConditionTarget,ConditionValue1,Comment)
VALUES
 (18,101433,199966,0,0,9,0,40729,'New Blood portal - active quest'),
 (22,1,101433,0,0,9,0,40729,'New Blood portal event - active quest');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_05_new_blood_capture_and_portal.sql (2026-11-09).
-- SetData has no unit invoker. SmartAI's first condition check supplies
-- (nullptr, baseObject), unlike its later ProcessEvent fallback. Check the
-- base object's map, otherwise both the movement and timer signals are lost.
DELETE FROM conditions
WHERE SourceTypeOrReferenceId=22 AND SourceEntry=98831 AND SourceId=0
 AND ConditionTypeOrReference=22 AND ConditionTarget=0
 AND ConditionValue2=0 AND ConditionValue3=0 AND NegativeCondition=0
 AND SourceGroup IN (3,5)
 AND ((ElseGroup=0 AND ConditionValue1=1502) OR (ElseGroup=1 AND ConditionValue1=1220));

-- The participant is now actually stunned: the jailer's blackout must be
-- triggered, then release the intro-only stun for the prison scenario.
UPDATE smart_scripts SET action_param2=2,link=4
WHERE entryorguid=101460 AND source_type=9 AND id=0 AND action_type=85
 AND action_param1=199362 AND link=0;
DELETE FROM smart_scripts
WHERE entryorguid=101460 AND source_type=0 AND id=4 AND link=0
  AND action_type=28 AND action_param1=204833 AND comment='New Blood - clear intro stun after jailer blackout';
INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,link,event_type,event_chance,event_flags,action_type,action_param1,target_type,comment)
VALUES (101460,0,4,9,61,100,1,28,204833,7,'New Blood - clear intro stun after jailer blackout');

-- Model 607277 (display 68219) has a 13000ms ANIM_BIRTH. The core initializes
-- that animation before visibility; stop it and permit interaction at its end.
-- Ground height is the previous static map-1502 portal's 696.66, not 708.5.
UPDATE smart_scripts SET target_z=696.66
WHERE entryorguid=98797 AND source_type=0 AND id=2 AND action_type=12
 AND action_param1=101433 AND target_z=708.5;

-- The glowing interior is shown while channeling, not while building the frame.
INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,link,event_type,event_chance,event_flags,
 action_type,action_param1,action_param2,target_type,target_x,target_y,target_z,target_o,comment)
SELECT 101433,0,6,0,61,100,1,50,245958,0,8,target_x,target_y,target_z,target_o,
 'New Blood - open portal interior on ritual click'
FROM smart_scripts WHERE entryorguid=98797 AND source_type=0 AND id=3
 AND action_type=50 AND action_param1=245958;
UPDATE smart_scripts SET link=4 WHERE entryorguid=98797 AND source_type=0
 AND id=2 AND action_type=12 AND action_param1=101433 AND link=3;
DELETE FROM smart_scripts WHERE entryorguid=98797 AND source_type=0 AND id=3
 AND action_type=50 AND action_param1=245958;
UPDATE smart_scripts SET link=6 WHERE entryorguid=101433 AND source_type=0 AND id=5 AND action_type=81 AND action_param1=0;
INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,link,event_type,event_chance,event_flags,event_param1,event_param2,
 action_type,action_param1,action_param2,target_type,comment)
VALUES
 (101433,0,7,8,60,100,1,13000,13000,128,0,1,1,'New Blood - finish native portal Birth animation'),
 (101433,0,8,0,61,100,1,0,0,81,16777216,0,1,'New Blood - portal ready after assembly');
UPDATE smart_scripts SET event_param1=8000,event_param2=8000
WHERE entryorguid=9879700 AND source_type=9 AND id=1 AND action_type=11
 AND action_param1=199930 AND event_param1=5000 AND event_param2=5000;

-- Reignite the completed frame at the warning before Jagganoth arrives.
-- Aura 199994 is the native Portal Malfunction visual (SpellVisual 51954).
UPDATE smart_scripts SET link=13 WHERE entryorguid=9879701 AND source_type=9
 AND id=9 AND action_type=11 AND action_param1=199941 AND link=0;
-- Links resolve against the actor's ordinary event list, not the timed list.
INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_chance,event_flags,action_type,action_param1,
 target_type,target_param1,target_param2,comment)
VALUES (98797,0,13,61,100,1,75,199994,19,101433,40,'New Blood - reignite personal portal before Jagganoth');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_06_new_blood_full_sequence.sql (2026-11-09).
-- The New Blood (40729), native 7.3.5 scenario 962. Keep save slots intact.
-- Ritual credit is native 199359/101420; 101150 belongs exclusively to the exit.
DELETE FROM smart_scripts WHERE entryorguid=101460 AND source_type=9 AND id=8;
-- Opening a chest is not looting its quest item.
UPDATE gameobject_template SET Data1=245924 WHERE entry=245924 AND type=3;
DELETE FROM smart_scripts WHERE entryorguid=245924 AND source_type=1 AND id=0;
-- Wait for the native item criterion to advance to the final stage.
UPDATE smart_scripts SET event_type=60,event_phase_mask=1,event_param1=1000,event_param2=1000,event_param3=1000,event_param4=1000 WHERE entryorguid=99178 AND source_type=0 AND id=5;
-- Nelach must dismiss the player-owned followers, not cast cleanup on his corpse.
UPDATE smart_scripts SET action_type=11,action_param2=18,target_type=18,target_param1=80 WHERE entryorguid=99516 AND source_type=0 AND id=4;
-- Each of the two crystals contributes once; a single click must not open the barrier.
UPDATE smart_scripts SET event_flags=1 WHERE entryorguid=245234 AND source_type=1 AND id=0;
UPDATE smart_scripts SET action_type=23,action_param1=1,link=1,event_flags=0 WHERE entryorguid=245233 AND source_type=1 AND id=0;
-- Death dialogue must work when the player's pet deals the killing blow.
UPDATE smart_scripts SET action_type=11,action_param2=2,target_type=18,target_param1=100 WHERE entryorguid=98834 AND source_type=0 AND id=2;
-- Enslavement opens the player's cage as well as Ritssyn's cage.
UPDATE smart_scripts SET link=16 WHERE entryorguid=98836 AND source_type=0 AND id=3;
-- The exit starts locked; Xel'toth's death unlocks it.
UPDATE smart_scripts SET event_phase_mask=1,action_type=205,action_param1=92,action_param2=47404,action_param3=1,target_type=7,target_param1=0,link=4 WHERE entryorguid=99627 AND source_type=0 AND id=0;
UPDATE smart_scripts SET action_type=85,action_param1=196340,action_param2=2,target_type=7,target_param1=0 WHERE entryorguid=99627 AND source_type=0 AND id=1;
-- Native exit spell supplies the quest credit; use the existing working Underbelly landing.
UPDATE spell_target_position SET target_map=1502,target_position_x=-857.845,target_position_y=4452.54,target_position_z=695.968,target_orientation=0.88 WHERE id=196340;
-- Do not use the Dalaran knockback/dialogue on the later archive summon.
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=98831 AND SourceGroup=1;
UPDATE smart_scripts SET action_type=28,action_param1=33356,action_param2=0,link=26 WHERE entryorguid=99178 AND source_type=0 AND id=6;
UPDATE smart_scripts SET link=27 WHERE entryorguid=99178 AND source_type=0 AND id=9;
UPDATE smart_scripts SET action_type=11,action_param1=199175,action_param2=2,target_type=8,target_param1=0,target_param2=0,target_x=3107.69,target_y=972.866,target_z=257.77 WHERE entryorguid=98783 AND source_type=0 AND id=7;
UPDATE smart_scripts SET action_type=11,action_param1=199079,action_param2=2,link=0 WHERE entryorguid=99178 AND source_type=0 AND id=18;
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=19;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=3;
DELETE FROM smart_scripts WHERE entryorguid=245233 AND source_type=1 AND id=1;
DELETE FROM smart_scripts WHERE entryorguid=98836 AND source_type=0 AND id=16;
DELETE FROM smart_scripts WHERE entryorguid=9917801 AND source_type=9 AND id=4;
DELETE FROM smart_scripts WHERE entryorguid=98831 AND source_type=0 AND id=5;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=0;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=1;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=2;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=3;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=4;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=5;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=6;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9 AND id=7;
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=26;
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=27;
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=28;
DELETE FROM smart_scripts WHERE entryorguid=98775 AND source_type=0 AND id=7;
DELETE FROM smart_scripts WHERE entryorguid=98793 AND source_type=0 AND id=6;
DELETE FROM smart_scripts WHERE entryorguid=98783 AND source_type=0 AND id=9;
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=24;
DELETE FROM smart_scripts WHERE entryorguid=98834 AND source_type=0 AND id=3;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=2;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=4;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=5;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=6;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=7;
DELETE FROM smart_scripts WHERE entryorguid=99627 AND source_type=0 AND id=8;
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=25;
DELETE FROM smart_scripts WHERE entryorguid=98771 AND source_type=0 AND id=5;
DELETE FROM smart_scripts WHERE entryorguid=98771 AND source_type=0 AND id=6;
DELETE FROM smart_scripts WHERE entryorguid=98771 AND source_type=0 AND id=7;
INSERT INTO smart_scripts (entryorguid,source_type,id,link,event_type,event_phase_mask,event_chance,event_flags,event_param1,event_param2,event_param3,event_param4,action_type,action_param1,action_param2,action_param3,action_param4,action_param5,action_param6,target_type,target_param1,target_param2,target_param3,target_x,target_y,target_z,target_o,comment) VALUES
(245233,1,1,0,61,2,100,1,0,0,0,0,9,0,0,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - barrier opens after both crystals'),
(98836,0,16,0,61,0,100,1,0,0,0,0,9,0,0,0,0,0,0,15,245100,40,0,0,0,0,0,'New Blood - open player cage'),
(9917801,9,4,0,0,0,100,1,5000,5000,0,0,22,1,0,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - archive dialogue finished; permit book confrontation'),
(98831,0,5,0,54,0,100,1,0,0,0,0,80,9883101,2,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - archive confrontation'),
(9883101,9,0,0,0,0,100,1,1000,1000,0,0,11,199070,2,0,0,0,0,18,80,0,0,0,0,0,0,'New Blood - native archive dialogue'),
(9883101,9,1,0,0,0,100,1,2500,2500,0,0,11,199071,2,0,0,0,0,18,80,0,0,0,0,0,0,'New Blood - native archive dialogue'),
(9883101,9,2,0,0,0,100,1,6000,6000,0,0,11,199072,2,0,0,0,0,18,80,0,0,0,0,0,0,'New Blood - native archive dialogue'),
(9883101,9,3,0,0,0,100,1,9000,9000,0,0,11,199073,2,0,0,0,0,18,80,0,0,0,0,0,0,'New Blood - native archive dialogue'),
(9883101,9,4,0,0,0,100,1,1000,1000,0,0,45,2,2,0,0,0,0,19,98783,40,0,0,0,0,0,'New Blood - Shinfel struck down'),
(9883101,9,5,0,0,0,100,1,1000,1000,0,0,11,199150,2,0,0,0,0,8,0,0,0,3095.98,963.538,257.38,0,'New Blood - native Jagganoth smash into archive centre'),
(9883101,9,6,0,0,0,100,1,3000,3000,0,0,11,199074,2,0,0,0,0,18,80,0,0,0,0,0,0,'New Blood - burn in fel fire'),
(9883101,9,7,0,0,0,100,1,1000,1000,0,0,45,3,3,0,0,0,0,19,99178,100,0,0,0,0,0,'New Blood - start Calydus escape path'),
(99178,0,26,8,61,0,100,1,0,0,0,0,53,1,9917801,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - begin escape after clearing native landing root'),
(99178,0,27,28,61,0,100,1,0,0,0,0,45,3,3,0,0,0,0,19,98775,80,0,0,0,0,0,'New Blood - retire archive Jubeka after escape followers spawn'),
(99178,0,28,0,61,0,100,1,0,0,0,0,45,3,3,0,0,0,0,19,98793,80,0,0,0,0,0,'New Blood - retire archive Zinnin after escape followers spawn'),
(98775,0,7,0,38,0,100,1,3,3,0,0,41,0,0,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - archive stand-in despawn'),
(98793,0,6,0,38,0,100,1,3,3,0,0,41,0,0,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - archive stand-in despawn'),
(98783,0,9,0,8,0,100,1,199048,0,0,0,37,0,0,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - Shinfel defeated on native throw landing ping'),
(99178,0,24,0,40,0,100,1,18,9917801,0,0,11,199215,2,0,0,0,0,8,0,0,0,3088.45,834.382,243.846,0,'New Blood - Xelthoth emerges ahead at gateway'),
(98834,0,3,0,6,0,100,1,0,0,0,0,45,1,1,0,0,0,0,19,99627,100,0,0,0,0,0,'New Blood - Xelthoth death unlocks exit, including pet kills'),
(99627,0,2,0,38,0,100,1,1,1,0,0,22,1,0,0,0,0,0,1,0,0,0,0,0,0,0,'New Blood - exit unlocked'),
(99627,0,4,5,61,0,100,1,0,0,0,0,28,195045,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - clear scenario-only follower/extra-action auras before return'),
(99627,0,5,6,61,0,100,1,0,0,0,0,28,195066,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - clear scenario-only follower/extra-action auras before return'),
(99627,0,6,7,61,0,100,1,0,0,0,0,28,195068,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - clear scenario-only follower/extra-action auras before return'),
(99627,0,7,8,61,0,100,1,0,0,0,0,28,199195,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - clear scenario-only follower/extra-action auras before return'),
(99627,0,8,1,61,0,100,1,0,0,0,0,28,199338,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - clear scenario-only follower/extra-action auras before return'),
(99178,0,25,0,10,0,100,1,1,50,1000,1000,205,36,132512,1,0,0,0,7,0,0,0,0,0,0,0,'New Blood - recover existing tome only after defeating Nelach'),
(98771,0,5,6,10,0,100,1,1,15,1000,1000,28,199362,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - remove capture blackout on arrival'),
(98771,0,6,7,61,0,100,1,0,0,0,0,28,196229,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - remove capture chains on arrival'),
(98771,0,7,0,61,0,100,1,0,0,0,0,28,204833,0,0,0,0,0,7,0,0,0,0,0,0,0,'New Blood - remove intro stun on arrival');
DELETE FROM conditions WHERE SourceTypeOrReferenceId=4 AND SourceGroup=245924 AND SourceEntry=132512 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=13 AND SourceGroup=1 AND SourceEntry=199156 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=13 AND SourceGroup=1 AND SourceEntry=199170 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=13 AND SourceGroup=1 AND SourceEntry=199190 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=13 AND SourceGroup=1 AND SourceEntry=199192 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=17 AND SourceGroup=0 AND SourceEntry=199336 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=18 AND SourceGroup=98775 AND SourceEntry=195039 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=18 AND SourceGroup=98783 AND SourceEntry=195039 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=18 AND SourceGroup=98793 AND SourceEntry=195039 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=1 AND SourceEntry=98831 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=1 AND SourceEntry=99627 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=1 AND SourceEntry=245234 AND SourceId=1;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=3 AND SourceEntry=99627 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=6 AND SourceEntry=98831 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=6 AND SourceEntry=99178 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceGroup=26 AND SourceEntry=99178 AND SourceId=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=23 AND SourceGroup=8392 AND SourceEntry=200 AND SourceId=0 AND ConditionTypeOrReference IN(8,28) AND ConditionValue1=40729;
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment) VALUES
(22,1,98831,0,0,22,1,1220,0,0,0,'New Blood stage gate'),
(22,1,98831,0,1,22,1,1502,0,0,0,'New Blood stage gate'),
(22,6,98831,0,0,44,1,962,5,0,0,'New Blood stage gate'),
(22,6,99178,0,0,44,1,962,5,0,0,'New Blood stage gate'),
(22,6,99178,0,0,30,1,245924,60,0,0,'New Blood stage gate'),
(22,26,99178,0,0,44,1,962,4,0,0,'New Blood stage gate'),
(22,26,99178,0,0,30,1,245924,60,0,0,'New Blood stage gate'),
(22,26,99178,0,0,2,0,132512,1,0,0,'New Blood stage gate'),
(22,26,99178,0,0,29,1,99516,80,0,1,'New Blood stage gate'),
(4,245924,132512,0,0,44,0,962,4,0,0,'New Blood stage gate'),
(4,245924,132512,0,0,29,0,99516,80,0,1,'New Blood stage gate'),
(22,1,99627,0,0,44,1,962,5,0,0,'New Blood stage gate'),
(22,1,99627,0,0,9,0,40729,0,0,0,'New Blood stage gate'),
(22,3,99627,0,0,44,1,962,5,0,0,'New Blood stage gate'),
(17,0,199336,0,0,44,0,962,1,0,0,'New Blood stage gate'),
(17,0,199336,0,0,9,0,40729,0,0,0,'New Blood stage gate'),
(18,98775,195039,0,0,44,0,962,2,0,0,'New Blood stage gate'),
(18,98775,195039,0,0,29,0,98878,12,0,1,'New Blood stage gate'),
(18,98775,195039,0,0,29,0,98876,12,0,1,'New Blood stage gate'),
(18,98783,195039,0,0,44,0,962,2,0,0,'New Blood stage gate'),
(18,98783,195039,0,0,29,0,98878,12,0,1,'New Blood stage gate'),
(18,98793,195039,0,0,44,0,962,2,0,0,'New Blood stage gate'),
(18,98793,195039,0,0,29,0,98878,12,0,1,'New Blood stage gate'),
(22,1,245234,1,0,44,1,962,3,0,0,'New Blood stage gate'),
(13,1,199156,0,0,31,0,4,0,0,0,'New Blood stage gate'),
(13,1,199170,0,0,31,0,3,99178,0,0,'New Blood stage gate'),
(13,1,199190,0,0,31,0,3,98775,0,0,'New Blood stage gate'),
(13,1,199192,0,0,31,0,3,98793,0,0,'New Blood stage gate'),
(23,8392,200,0,0,8,0,40729,0,0,1,'New Blood stage gate'),
(23,8392,200,0,0,28,0,40729,0,0,1,'New Blood stage gate'),
(23,8392,200,0,1,8,0,40729,0,0,1,'New Blood stage gate'),
(23,8392,200,0,1,28,0,40729,0,0,1,'New Blood stage gate'),
(23,8392,200,0,2,8,0,40729,0,0,1,'New Blood stage gate'),
(23,8392,200,0,2,28,0,40729,0,0,1,'New Blood stage gate');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_07_new_blood_enslave_button.sql (2026-11-09).
-- Native 7.3.5: 199338 -> OverrideSpellData 643 -> Enslave Beshtal 199336.
-- This is a self-target aura. INVOKER_CAST can use a stale/non-player invoker
-- after Ritssyn's dialogue; force each selected player to cast on themselves.
UPDATE smart_scripts SET action_type=11,action_param2=18,comment='New Blood - grant native Enslave Beshtal button to players' WHERE entryorguid=98771 AND source_type=9 AND id=7 AND action_param1=199338;

-- Recover a missing button (including reconnects) only before Beshtal is enslaved.
-- Source 22 group is event id + 1; target 0 is the player seen by Ritssyn.
DELETE FROM smart_scripts WHERE entryorguid=98771 AND source_type=0 AND id=8;
INSERT INTO smart_scripts (entryorguid,source_type,id,event_type,event_chance,event_flags,event_param1,event_param2,event_param3,event_param4,action_type,action_param1,action_param2,target_type,comment) VALUES
(98771,0,8,10,100,0,1,30,1000,1000,11,199338,18,7,'New Blood - restore missing Enslave Beshtal button in cage');
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=98771 AND SourceGroup=9 AND SourceId=0;
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment) VALUES
(22,9,98771,0,0,9,0,40729,0,0,0,'New Blood - active quest'),
(22,9,98771,0,0,44,0,962,1,0,0,'New Blood - Dread Warden stage'),
(22,9,98771,0,0,52,0,46006,0,0,1,'New Blood - Beshtal not yet enslaved'),
(22,9,98771,0,0,1,0,199338,0,0,1,'New Blood - button missing');

-- Do not permit replaying the enslavement after the cage has been opened.
DELETE FROM conditions WHERE SourceTypeOrReferenceId=17 AND SourceEntry=199336 AND SourceGroup=0 AND SourceId=0 AND ConditionTypeOrReference=52;
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,NegativeCondition,Comment) VALUES
(17,0,199336,0,0,52,0,46006,1,'New Blood - enslave Beshtal only once');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_08_new_blood_five_jailers.sql (2026-11-09).
-- Native 200038 forcecasts 200032 on the five surviving warlocks. A quest-only
-- caster condition blocked the four NPCs. Keep pets, Zelifrax and bystanders out;
-- the core's quest-scope target filter also isolates simultaneous players.
DELETE FROM conditions WHERE (SourceTypeOrReferenceId=13 AND SourceEntry=200038 AND SourceGroup=1) OR (SourceTypeOrReferenceId=17 AND SourceEntry=200032 AND SourceGroup=0);
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,Comment) VALUES
(13,1,200038,0,31,0,4,0,'New Blood - participating player'),
(13,1,200038,0,9,0,40729,0,'New Blood - active quest'),
(13,1,200038,1,31,0,3,101456,'New Blood - Ritssyn'),
(13,1,200038,2,31,0,3,101454,'New Blood - council'),
(13,1,200038,3,31,0,3,101455,'New Blood - council'),
(13,1,200038,4,31,0,3,101457,'New Blood - council'),
(17,0,200032,0,9,0,40729,0,'New Blood - player summons captor'),
(17,0,200032,1,31,0,3,101456,'New Blood - Ritssyn summons captor'),
(17,0,200032,2,31,0,3,101454,'New Blood - council summons captor'),
(17,0,200032,3,31,0,3,101455,'New Blood - council summons captor'),
(17,0,200032,4,31,0,3,101457,'New Blood - council summons captor');

-- Face the individual summoner, then channel native Imprisoned (visual 51979).
-- 196229 remains the arrival effect; it is not the sustained capture channel.
UPDATE smart_scripts SET action_type=66,action_param1=0,action_param2=0,target_type=23,link=5,comment='New Blood - jailer faces own captive' WHERE entryorguid=101460 AND source_type=0 AND id=1;
DELETE FROM smart_scripts WHERE entryorguid=101460 AND source_type=0 AND id=5;
INSERT INTO smart_scripts (entryorguid,source_type,id,link,event_type,event_chance,event_flags,action_type,action_param1,action_param2,target_type,comment) VALUES
(101460,0,5,0,61,100,1,11,200033,0,23,'New Blood - channel native imprisonment on own captive');
-- Only the player's captor may advance/teleport the player. NPC captors channel
-- until the same attempt's existing cleanup removes all five.
-- Use an independent event: linked actions bypass source-22 conditions.
UPDATE smart_scripts SET event_type=54,link=0 WHERE entryorguid=101460 AND source_type=0 AND id=2;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=101460 AND SourceGroup=3;
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,Comment) VALUES
(22,3,101460,31,0,4,0,'New Blood - only player captor runs transfer'),
(22,3,101460,9,0,40729,0,'New Blood - active capture');

-- Preserve the existing 12-second capture interval, then allow the native
-- one-second blackout to play before teleporting. The former linked cast
-- teleported immediately when the blackout began.
DELETE FROM spell_linked_spell WHERE spell_trigger=199362 AND spell_effect=199359;
DELETE FROM smart_scripts WHERE entryorguid=101460 AND source_type=9;
INSERT INTO smart_scripts (entryorguid,source_type,id,link,event_type,event_chance,event_flags,event_param1,event_param2,action_type,action_param1,action_param2,target_type,target_param1,target_param2,comment) VALUES
(101460,9,0,4,0,100,1,12000,12000,85,199362,2,7,0,0,'New Blood - blackout after twelve seconds of imprisonment'),
(101460,9,1,0,0,100,1,1000,1000,85,199359,2,7,0,0,'New Blood - native prison transfer after blackout'),
(101460,9,2,0,0,100,1,0,0,45,2,2,19,101456,50,'New Blood - remove Ritssyn'),
(101460,9,3,0,0,100,1,0,0,45,3,3,19,101457,50,'New Blood - remove council'),
(101460,9,4,0,0,100,1,0,0,45,3,3,19,101455,50,'New Blood - remove council'),
(101460,9,5,0,0,100,1,0,0,45,3,3,19,101454,50,'New Blood - remove council'),
(101460,9,6,0,0,100,1,0,0,45,2,2,11,35845,50,'New Blood - remove ritual helpers'),
(101460,9,7,0,0,100,1,0,0,45,2,2,19,98831,50,'New Blood - remove Jagganoth'),
(101460,9,9,0,0,100,1,0,0,45,1,1,11,101460,50,'New Blood - remove this attempt captors');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_09_new_blood_captors_and_allies.sql (2026-11-09).
-- Keep native imprisonment visual 51979: caster kit 4911 (hand attachments
-- 21/22) and captive kit 62464. Do not apply the captive aura to the jailer.
DELETE FROM spell_script_names WHERE spell_id=200033 AND ScriptName='spell_gen_new_blood_imprisoned';
INSERT INTO spell_script_names (spell_id,ScriptName) VALUES (200033,'spell_gen_new_blood_imprisoned');
UPDATE creature_template SET unit_flags=unit_flags & ~262144 WHERE entry=101460;

-- Clear the channel aura on prison arrival as well as on quest abandonment.
DELETE FROM smart_scripts WHERE entryorguid=101460 AND source_type=0 AND id=9;
INSERT INTO smart_scripts (entryorguid,source_type,id,event_type,event_chance,action_type,action_param1,target_type,comment) VALUES
(101460,0,9,61,100,28,200033,7,'New Blood - release captive imprisonment before transfer');

-- Native faction template 2501 is identical to 2757 except FriendGroup=1:
-- friendly to both player factions, still enemy of faction 960 (the demons).
UPDATE creature_template SET faction=2501 WHERE entry IN(98771,98775,98783,98793);

-- Enslave Beshtal (199336) is a scripted dummy spell, not generic charm.
-- Make him friendly during the cage-opening walk, then restore his original
-- faction before his escape warning and attack. Do not grant a permanent pet.
UPDATE smart_scripts SET link=17 WHERE entryorguid=98836 AND source_type=0 AND id=0;
UPDATE smart_scripts SET link=18 WHERE entryorguid=98836 AND source_type=0 AND id=7;
UPDATE smart_scripts SET link=19 WHERE entryorguid=98836 AND source_type=0 AND id=12;
DELETE FROM smart_scripts WHERE entryorguid=98836 AND source_type=0 AND id IN(17,18,19);
INSERT INTO smart_scripts (entryorguid,source_type,id,link,event_type,event_chance,action_type,action_param1,action_param2,target_type,target_param1,target_param2,comment) VALUES
(98836,0,17,1,61,100,2,35,0,1,0,0,'New Blood - enslaved Beshtal is temporarily friendly'),
(98836,0,18,8,61,100,2,0,0,1,0,0,'New Blood - restore Beshtal faction when control breaks'),
(98836,0,19,0,61,100,45,2,1,19,98771,50,'New Blood - freed Ritssyn helps fight Beshtal');
DELETE FROM smart_scripts WHERE entryorguid=98771 AND source_type=0 AND id=9;
INSERT INTO smart_scripts (entryorguid,source_type,id,event_type,event_chance,event_param1,event_param2,action_type,target_type,target_param1,target_param2,comment) VALUES
(98771,0,9,38,100,2,1,49,19,98836,50,'New Blood - help player against the jailer after cages open');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_10_new_blood_prisoner_lifecycle.sql (2026-11-09).
-- Preserve SmartAI's later archive scenes; the C++ extension only owns the
-- persistent prisoners of scenario 962, and resumes their list after landing.
UPDATE creature_template SET ScriptName='npc_new_blood_prisoner'
WHERE entry IN (98775,98783,98793);

-- Alive guards must be measured from the prisoner, not the approaching player.
UPDATE conditions SET ConditionTarget=1
WHERE SourceTypeOrReferenceId=18 AND SourceGroup IN (98775,98783,98793)
AND SourceEntry=195039 AND ConditionTypeOrReference=29;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=18
AND SourceGroup IN (98775,98783,98793) AND SourceEntry=195039 AND ConditionTypeOrReference=9;
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,ConditionTypeOrReference,ConditionTarget,ConditionValue1,Comment) VALUES
(18,98775,195039,9,0,40729,'New Blood - active rescue quest'),
(18,98783,195039,9,0,40729,'New Blood - active rescue quest'),
(18,98793,195039,9,0,40729,'New Blood - active rescue quest');

-- npc_new_blood_prisoner controls gravity only on the persistent prisoners.
-- The same creature templates are also used by the walking archive summons.

-- 199994 is Lightning_Fel_Cast_Hand, not the portal's green fire.
-- The portal model 607277 has its own particle-bearing CustomSpell02 loop.
-- Native AnimKit 1244 plays that loop, on this portal only, at the warning.
UPDATE smart_scripts SET action_type=128,action_param1=1244,action_param2=1,
comment='New Blood - native portal fire loop before Jagganoth'
WHERE entryorguid=98797 AND source_type=0 AND id=13 AND event_type=61;

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_11_new_blood_archive_handoff.sql (2026-11-09).
-- The archive summon is owned by Calydus. Its scenario-local AI waits for the
-- final step and runs the confrontation once, retaining that exact guide GUID.
UPDATE creature_template SET ScriptName='npc_new_blood_jagganoth' WHERE entry=98831;
DELETE FROM smart_scripts WHERE entryorguid=98831 AND source_type=0 AND id=5;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=98831 AND SourceGroup=6 AND SourceId=0;
DELETE FROM smart_scripts WHERE entryorguid=9883101 AND source_type=9;

-- Restart Birth explicitly after the create packet, then allow all 13 seconds
-- before enabling spellclick. Keep the pre-create Birth state in Map.cpp.
DELETE FROM smart_scripts WHERE entryorguid=101433 AND source_type=0 AND id=9;
INSERT INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_chance,event_flags,event_param1,event_param2,action_type,action_param1,action_param2,target_type,comment) VALUES
 (101433,0,9,60,100,1,200,200,128,1254,0,1,'New Blood - explicit full Birth playback after portal creation');
UPDATE smart_scripts SET event_param1=13200,event_param2=13200
 WHERE entryorguid=101433 AND source_type=0 AND id=7;

-- A failed conversation cast returns before its LINK action. Schedule flames
-- as their own timed action; never make them depend on a successful dialogue.
UPDATE smart_scripts SET link=0 WHERE entryorguid=9879701 AND source_type=9 AND id=9;
-- Reserve id 10 without moving rows again when the migration is replayed.
UPDATE smart_scripts SET id=13 WHERE entryorguid=9879701 AND source_type=9 AND id=12 AND action_type=69;
UPDATE smart_scripts SET id=12 WHERE entryorguid=9879701 AND source_type=9 AND id=11 AND action_type=11 AND action_param1=199945;
UPDATE smart_scripts SET id=11 WHERE entryorguid=9879701 AND source_type=9 AND id=10 AND action_type=12 AND action_param1=98831;
DELETE FROM smart_scripts WHERE entryorguid=9879701 AND source_type=9 AND id=10;
INSERT INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_chance,event_flags,action_type,action_param1,action_param2,target_type,target_param1,target_param2,comment) VALUES
 (9879701,9,10,0,100,1,128,1244,0,19,101433,40,'New Blood - independent native portal flame animation');

-- SpellVisual 51979's cast kit 4911 carries the native hand attachments.
-- Keep it on each jailer for the capture interval, independent of a failed
-- captive-target cast or its caster-side aura filter.
DELETE FROM smart_scripts WHERE entryorguid=101460 AND source_type=0 AND id=10;
INSERT INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_chance,event_flags,event_param1,event_param2,action_type,action_param1,action_param2,action_param3,target_type,comment) VALUES
 (101460,0,10,60,100,1,250,250,27,4911,0,12000,1,'New Blood - native jailer hand visual on the jailer only');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_14_02_new_blood_tome_transition.sql (2026-11-09).
-- Actual scenario tome credit owns the archive confrontation. A transient
-- SmartAI phase from Nelach's linked death/dialogue list is not durable progress.
UPDATE creature_template SET ScriptName='npc_new_blood_archive_guide' WHERE entry=99178 AND AIName='SmartAI';
DELETE FROM smart_scripts WHERE entryorguid=99178 AND source_type=0 AND id=5;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=99178 AND SourceGroup=6 AND SourceId=0;
DELETE FROM smart_scripts WHERE entryorguid=9917802 AND source_type=9;

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_14_03_new_blood_escape_hazards.sql (2026-11-09).
-- Infernal Summon has native implicit target 46 (nearby entry destination).
-- Without this record its target search can fail despite explicit SAI coords.
INSERT INTO spell_target_position (id,target_map,target_position_x,target_position_y,target_position_z,target_orientation)
VALUES (199215,1522,3088.45,834.382,243.846,0)
ON DUPLICATE KEY UPDATE target_map=VALUES(target_map),target_position_x=VALUES(target_position_x),target_position_y=VALUES(target_position_y),target_position_z=VALUES(target_position_z),target_orientation=VALUES(target_orientation);
DELETE FROM spell_script_names WHERE spell_id=199031 AND ScriptName='spell_new_blood_escape_meteor';
INSERT INTO spell_script_names (spell_id,ScriptName) VALUES (199031,'spell_new_blood_escape_meteor');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_14_10_scepter_scenario_sequence.sql (2026-11-09).
-- An Eye for a Scepter (43153), native scenario 1155 / map 1630.
-- SetData and timed text callbacks have no Unit invoker. Scenario conditions
-- must inspect target 1 (the base actor), not the absent target 0.
UPDATE conditions SET ConditionTarget=1
WHERE SourceTypeOrReferenceId=22 AND SourceId=0 AND SourceEntry IN (109955,109956,110021)
  AND ConditionTypeOrReference=44 AND ConditionValue1=1155;

-- These event objects have only event 0; their link=1 never existed.
UPDATE smart_scripts SET link=0, event_flags=0
WHERE source_type=10 AND entryorguid IN (601,602) AND id=0;

-- Credit arrival independently of optional conversation 2897 (spell 218995).
UPDATE smart_scripts SET action_type=205,action_param1=92,action_param2=52741,
 comment='Scepter - D-Block arrival credit before optional conversation'
WHERE source_type=0 AND entryorguid=109956 AND id=0;
UPDATE smart_scripts SET action_type=11,action_param1=218995,action_param2=2,
 comment='Scepter - arrival conversation (independent of credit)'
WHERE source_type=0 AND entryorguid=109956 AND id=1;
UPDATE smart_scripts SET event_flags=1 WHERE source_type=0 AND entryorguid=109956 AND id IN (2,9,18);
-- Allaris receives SetData without a player invoker. Text callbacks likewise
-- select the nearby player explicitly rather than inheriting stale invokers.
UPDATE smart_scripts SET target_type=21,target_param1=60,target_param2=0
WHERE source_type=0 AND entryorguid=109956 AND id IN (2,10);
UPDATE smart_scripts SET event_flags=1 WHERE source_type=0 AND entryorguid=109955 AND id=5;
UPDATE smart_scripts SET id=18 WHERE source_type=0 AND entryorguid=109955 AND id=6 AND event_param1=3;
UPDATE smart_scripts SET target_type=21,target_param1=60,target_param2=0
WHERE source_type=0 AND entryorguid=109955 AND id=12;

-- Armond's death permits reading the manifest; it does not read it for us.
-- Move to the table first. The actual click starts the reading dialogue.
UPDATE smart_scripts SET link=0,action_type=53,action_param1=1,action_param2=10995601,
 target_type=1,target_param1=0,target_param2=0,
 comment='Scepter - Armond defeated - approach the manifest'
WHERE source_type=0 AND entryorguid=109956 AND id=14;
UPDATE smart_scripts SET event_type=38,event_flags=1,event_param1=7,event_param2=7,
 action_type=1,action_param1=5,action_param2=10000,link=0,
 comment='Scepter - manifest clicked - read then leave for Baradin Hold'
WHERE source_type=0 AND entryorguid=109956 AND id=15;
UPDATE smart_scripts SET link=2,target_param2=60 WHERE source_type=0 AND entryorguid=110323 AND id=1;
UPDATE gameobject_template SET AIName='SmartGameObjectAI',flags=flags|16 WHERE entry=251879;
UPDATE gameobject_template SET AIName='SmartGameObjectAI' WHERE entry=251699;

-- Keep the final enemy alive until Allaris has actually reached the room.
-- The activation is at path point 20, within 40 yards of the boss, rather than
-- point 19 (over 66 yards away, outside the old death callback search).
UPDATE creature_template SET unit_flags=unit_flags|770 WHERE entry IN (109981,110323);
UPDATE smart_scripts SET link=31 WHERE source_type=0 AND entryorguid=109956 AND id=13;
-- Portal creation must not depend on the optional conversation's cast result.
UPDATE smart_scripts SET link=27 WHERE source_type=0 AND entryorguid=109956 AND id=26;
UPDATE smart_scripts SET target_param1=100 WHERE source_type=0 AND entryorguid=109956 AND id IN (25,26);
UPDATE smart_scripts SET action_type=12,action_param1=110800,action_param2=8,
 target_type=8,target_param1=0,target_param2=0,target_x=-129.828,target_y=-4529.59,target_z=170.275,target_o=1.59769,
 comment='Scepter - create return portal before optional conversation'
WHERE source_type=0 AND entryorguid=109956 AND id=27;
UPDATE smart_scripts SET action_type=85,action_param1=219706,action_param2=2,
 target_type=21,target_param1=60,target_param2=0,target_x=0,target_y=0,target_z=0,target_o=0,
 comment='Scepter - optional Eye retrieval conversation'
WHERE source_type=0 AND entryorguid=109956 AND id=28;
UPDATE smart_scripts SET link=0,target_param2=100 WHERE source_type=0 AND entryorguid=109981 AND id=2;
UPDATE smart_scripts SET event_type=38,event_param1=1,event_param2=1,target_type=21,target_param1=60 WHERE source_type=0 AND entryorguid=109964 AND id=2;
UPDATE smart_scripts SET target_type=21,target_param1=60 WHERE source_type=0 AND entryorguid=109964 AND id=4;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=601 AND SourceId=10 AND SourceGroup=1;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=602 AND SourceId=10 AND SourceGroup=1;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=60 AND SourceId=10 AND SourceGroup=1;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109956 AND SourceId=0 AND SourceGroup=30;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109956 AND SourceId=0 AND SourceGroup=31;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109956 AND SourceId=0 AND SourceGroup=16;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109956 AND SourceId=0 AND SourceGroup=15;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109956 AND SourceId=0 AND SourceGroup=33;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109981 AND SourceId=0 AND SourceGroup=4;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109981 AND SourceId=0 AND SourceGroup=3;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=251879 AND SourceId=1 AND SourceGroup=1;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=251879 AND SourceId=1 AND SourceGroup=3;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=110030 AND SourceId=0 AND SourceGroup=2;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109964 AND SourceId=0 AND SourceGroup=3;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=109964 AND SourceId=0 AND SourceGroup=10;
-- The entry is shared by the vortex and many unrelated-map effects bunnies.
-- Only this DB spawn is the Baradin Hold entrance.
DELETE FROM smart_scripts WHERE entryorguid=110021 AND source_type=0 AND id IN (1,2,3);
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=110021 AND SourceId=0 AND SourceGroup IN (2,4);
DELETE FROM smart_scripts WHERE entryorguid=-370846 AND source_type=0;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=-370846 AND SourceId=0;
DELETE FROM smart_scripts WHERE entryorguid=109956 AND source_type=0 AND id IN (29,30,31,32);
DELETE FROM smart_scripts WHERE entryorguid=109964 AND source_type=0 AND id IN (9);
DELETE FROM smart_scripts WHERE entryorguid=109981 AND source_type=0 AND id IN (3,5);
DELETE FROM smart_scripts WHERE entryorguid=110021 AND source_type=0 AND id IN (3);
DELETE FROM smart_scripts WHERE entryorguid=110030 AND source_type=0 AND id IN (1);
DELETE FROM smart_scripts WHERE entryorguid=110323 AND source_type=0 AND id IN (2);
DELETE FROM smart_scripts WHERE entryorguid=251699 AND source_type=1 AND id IN (0);
DELETE FROM smart_scripts WHERE entryorguid=251879 AND source_type=1 AND id IN (0,1,2);
DELETE FROM smart_scripts WHERE entryorguid=60 AND source_type=10 AND id=2;
DELETE FROM conditions WHERE SourceTypeOrReferenceId=22 AND SourceEntry=60 AND SourceId=10 AND SourceGroup=3;
INSERT INTO smart_scripts (entryorguid,source_type,id,link,event_type,event_phase_mask,event_chance,event_flags,event_param1,event_param2,event_param3,event_param4,action_type,action_param1,action_param2,action_param3,action_param4,action_param5,action_param6,target_type,target_param1,target_param2,target_param3,comment) VALUES
(60,10,2,0,77,0,100,0,0,0,0,0,45,1,1,0,0,0,0,19,109964,40,0,'Scepter - leave Tyranis to his fate when exiting his room'),
(251699,1,0,0,64,0,100,0,0,0,0,0,204,1155,0,0,0,0,0,7,0,0,0,'Scepter - select correct scenario before native portal teleport'),
(109956,0,29,0,10,0,100,0,1,15,1000,1000,45,1,1,0,0,0,0,1,0,0,0,'Scepter - D-Block arrival recovery near entrance guide'),
(109956,0,30,0,10,0,100,0,1,10,1000,1000,45,3,3,0,0,0,0,1,0,0,0,'Scepter - start entrance dialogue after arrival'),
(109956,0,31,0,61,0,100,0,0,0,0,0,19,770,0,0,0,0,0,19,110323,60,0,'Scepter - allow combat with Armond after guide reaches him'),
(109956,0,32,0,40,0,100,0,20,10995603,0,0,45,1,1,0,0,0,0,19,109981,60,0,'Scepter - guide in final room - activate Occultharon'),
(109981,0,3,5,38,0,100,0,1,1,0,0,19,770,0,0,0,0,0,1,0,0,0,'Scepter - remove encounter protection'),
(109981,0,5,0,61,0,100,0,0,0,0,0,49,0,0,0,0,0,0,21,60,0,0,'Scepter - begin final fight with nearby player'),
(110323,0,2,0,61,0,100,0,0,0,0,0,45,1,1,0,0,0,0,20,251879,30,0,'Scepter - unlock manifest only after Armond dies'),
(251879,1,0,1,38,0,100,0,1,1,0,0,22,1,0,0,0,0,0,1,0,0,0,'Scepter - manifest unlocked'),
(251879,1,1,0,61,0,100,0,0,0,0,0,106,16,0,0,0,0,0,1,0,0,0,'Scepter - make manifest selectable'),
(251879,1,2,0,64,1,100,0,0,0,0,0,45,7,7,0,0,0,0,19,109956,40,0,'Scepter - manifest click tells present guide to read'),
(110030,0,1,0,8,0,100,0,219203,0,0,0,45,1,1,0,0,0,0,19,109964,40,0,'Scepter - chain hook clicked - release Tyranis'),
(109964,0,9,0,8,0,100,0,219203,0,0,0,45,1,1,0,0,0,0,1,0,0,0,'Scepter - prisoner clicked - release Tyranis'),
(-370846,0,1,2,10,0,100,0,1,3,1000,1000,205,92,52900,0,0,0,0,7,0,0,0,'Scepter - enter Baradin Hold'),
(-370846,0,2,0,61,0,100,0,0,0,0,0,85,219338,2,0,0,0,0,7,0,0,0,'Scepter - native Hold interior teleport'),
(-370846,0,3,0,10,0,100,0,1,3,1000,1000,85,219338,2,0,0,0,0,7,0,0,0,'Scepter - retry Hold entrance teleport after failed first cast');
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,Comment) VALUES
(22,1,601,10,0,44,1,1155,0,'Scepter - base object scenario step 0'),
(22,1,602,10,0,44,1,1155,1,'Scepter - base object scenario step 1'),
(22,1,60,10,0,44,1,1155,2,'Scepter - base object scenario step 2'),
(22,30,109956,0,0,44,1,1155,0,'Scepter - base object scenario step 0'),
(22,31,109956,0,0,44,1,1155,1,'Scepter - base object scenario step 1'),
(22,16,109956,0,0,44,1,1155,7,'Scepter - base object scenario step 7'),
(22,15,109956,0,0,44,1,1155,7,'Scepter - base object scenario step 7'),
(22,33,109956,0,0,44,1,1155,9,'Scepter - base object scenario step 9'),
(22,4,109981,0,0,44,1,1155,9,'Scepter - base object scenario step 9'),
(22,3,109981,0,0,44,1,1155,9,'Scepter - base object scenario step 9'),
(22,1,251879,1,0,44,1,1155,7,'Scepter - base object scenario step 7'),
(22,3,251879,1,0,44,1,1155,7,'Scepter - base object scenario step 7'),
(22,2,110030,0,0,44,1,1155,3,'Scepter - base object scenario step 3'),
(22,3,109964,0,0,44,1,1155,3,'Scepter - base object scenario step 3'),
(22,10,109964,0,0,44,1,1155,3,'Scepter - base object scenario step 3'),
(22,2,-370846,0,0,44,1,1155,8,'Scepter - Hold entrance only at step 8'),
(22,4,-370846,0,0,44,1,1155,9,'Scepter - Hold entrance teleport recovery');
-- The 5-yard trigger is outside Tyranis's alcove. Leaving its north side
-- increases distance to Tyranis beyond 25 yards; walking further into the room
-- does not. Do not resolve the choice simply on the first trigger exit.
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,NegativeCondition,Comment) VALUES
(22,3,60,10,0,44,1,1155,3,0,'Scepter - undecided Tyranis stage'),
(22,3,60,10,0,29,0,109964,25,1,'Scepter - player leaving the room, not walking towards Tyranis');
-- The second static Allaris is already in the final room. Arrival recovery
-- belongs to the D-Block pair, never that distant actor.
INSERT INTO conditions (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,Comment) VALUES
(22,30,109956,0,0,29,1,109955,20,'Scepter - entrance guide near Nagaz'),
(22,31,109956,0,0,29,1,109955,20,'Scepter - entrance guide near Nagaz');
