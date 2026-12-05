-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_21_01_warlock_artifact_choice.sql (2026-11-09).
-- Calydus must stop offering completed acquisition routes. Hidden Chosen
-- quests deliberately do not gate this: abandoned routes must remain retryable.
-- Use final quest history, not item ownership (shop artifacts do not complete
-- their story). COMPLETE also covers a final quest awaiting Calydus turn-in.
DELETE FROM conditions
 WHERE Comment LIKE 'Warlock artifact choice - %'
 AND ((SourceTypeOrReferenceId=15 AND SourceGroup=19326 AND SourceEntry=0 AND SourceId=0)
   OR (SourceTypeOrReferenceId=32 AND SourceGroup=0 AND SourceEntry=245 AND SourceId=0)
   OR (SourceTypeOrReferenceId=33 AND SourceGroup=0 AND SourceEntry IN(523,524,525) AND SourceId=0));
DELETE FROM conditions
 WHERE SourceTypeOrReferenceId=15 AND SourceGroup=19326 AND SourceEntry=0
 AND SourceId=0 AND ElseGroup=0 AND ConditionTypeOrReference=8 AND ConditionTarget=0
 AND ConditionValue1=40684 AND ConditionValue2=0 AND ConditionValue3=0 AND NegativeCondition=0;
INSERT INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
VALUES
 (15,19326,0,0,0,8,0,40684,0,0,0,'Warlock artifact choice - Calydus introduction rewarded'),
 (32,0,245,0,0,15,0,256,0,0,0,'Warlock artifact choice - Warlock only'),
 (15,19326,0,0,0,8,0,40712,0,0,1,'Warlock artifact choice - route 523 not rewarded'),
 (32,0,245,0,0,8,0,40712,0,0,1,'Warlock artifact choice - route 523 not rewarded'),
 (33,0,523,0,0,8,0,40712,0,0,1,'Warlock artifact choice - route 523 not rewarded'),
 (15,19326,0,0,0,28,0,40712,0,0,1,'Warlock artifact choice - route 523 not awaiting turn-in'),
 (32,0,245,0,0,28,0,40712,0,0,1,'Warlock artifact choice - route 523 not awaiting turn-in'),
 (33,0,523,0,0,28,0,40712,0,0,1,'Warlock artifact choice - route 523 not awaiting turn-in'),
 (15,19326,0,0,0,8,0,41156,0,0,1,'Warlock artifact choice - route 523 not rewarded'),
 (32,0,245,0,0,8,0,41156,0,0,1,'Warlock artifact choice - route 523 not rewarded'),
 (33,0,523,0,0,8,0,41156,0,0,1,'Warlock artifact choice - route 523 not rewarded'),
 (15,19326,0,0,0,28,0,41156,0,0,1,'Warlock artifact choice - route 523 not awaiting turn-in'),
 (32,0,245,0,0,28,0,41156,0,0,1,'Warlock artifact choice - route 523 not awaiting turn-in'),
 (33,0,523,0,0,28,0,41156,0,0,1,'Warlock artifact choice - route 523 not awaiting turn-in'),
 (15,19326,0,0,1,8,0,40684,0,0,0,'Warlock artifact choice - Calydus introduction rewarded'),
 (32,0,245,0,1,15,0,256,0,0,0,'Warlock artifact choice - Warlock only'),
 (15,19326,0,0,1,8,0,42125,0,0,1,'Warlock artifact choice - route 524 not rewarded'),
 (32,0,245,0,1,8,0,42125,0,0,1,'Warlock artifact choice - route 524 not rewarded'),
 (33,0,524,0,0,8,0,42125,0,0,1,'Warlock artifact choice - route 524 not rewarded'),
 (15,19326,0,0,1,28,0,42125,0,0,1,'Warlock artifact choice - route 524 not awaiting turn-in'),
 (32,0,245,0,1,28,0,42125,0,0,1,'Warlock artifact choice - route 524 not awaiting turn-in'),
 (33,0,524,0,0,28,0,42125,0,0,1,'Warlock artifact choice - route 524 not awaiting turn-in'),
 (15,19326,0,0,2,8,0,40684,0,0,0,'Warlock artifact choice - Calydus introduction rewarded'),
 (32,0,245,0,2,15,0,256,0,0,0,'Warlock artifact choice - Warlock only'),
 (15,19326,0,0,2,8,0,43254,0,0,1,'Warlock artifact choice - route 525 not rewarded'),
 (32,0,245,0,2,8,0,43254,0,0,1,'Warlock artifact choice - route 525 not rewarded'),
 (33,0,525,0,0,8,0,43254,0,0,1,'Warlock artifact choice - route 525 not rewarded'),
 (15,19326,0,0,2,28,0,43254,0,0,1,'Warlock artifact choice - route 525 not awaiting turn-in'),
 (32,0,245,0,2,28,0,43254,0,0,1,'Warlock artifact choice - route 525 not awaiting turn-in'),
 (33,0,525,0,0,28,0,43254,0,0,1,'Warlock artifact choice - route 525 not awaiting turn-in');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_21_02_warlock_affliction_choice.sql (2026-11-09).
-- The artifact is already acquired when the Dark Riders acquisition quest
-- is complete/rewarded; a later return-to-Calydus quest need not be rewarded.
-- Both supported acquisition quests have Ariden/claim objectives 103473/100813.
-- Preserve the old return-quest checks and all other routes. No character
-- completion or ownership is granted/reset by this migration.
INSERT IGNORE INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
VALUES
 (15,19326,0,0,0,8,0,40623,0,0,1,'Warlock artifact choice - route 523 acquisition not rewarded'),
 (32,0,245,0,0,8,0,40623,0,0,1,'Warlock artifact choice - route 523 acquisition not rewarded'),
 (33,0,523,0,0,8,0,40623,0,0,1,'Warlock artifact choice - route 523 acquisition not rewarded'),
 (15,19326,0,0,0,28,0,40623,0,0,1,'Warlock artifact choice - route 523 acquisition not awaiting turn-in'),
 (32,0,245,0,0,28,0,40623,0,0,1,'Warlock artifact choice - route 523 acquisition not awaiting turn-in'),
 (33,0,523,0,0,28,0,40623,0,0,1,'Warlock artifact choice - route 523 acquisition not awaiting turn-in'),
 (15,19326,0,0,0,8,0,41155,0,0,1,'Warlock artifact choice - route 523 acquisition not rewarded'),
 (32,0,245,0,0,8,0,41155,0,0,1,'Warlock artifact choice - route 523 acquisition not rewarded'),
 (33,0,523,0,0,8,0,41155,0,0,1,'Warlock artifact choice - route 523 acquisition not rewarded'),
 (15,19326,0,0,0,28,0,41155,0,0,1,'Warlock artifact choice - route 523 acquisition not awaiting turn-in'),
 (32,0,245,0,0,28,0,41155,0,0,1,'Warlock artifact choice - route 523 acquisition not awaiting turn-in'),
 (33,0,523,0,0,28,0,41155,0,0,1,'Warlock artifact choice - route 523 acquisition not awaiting turn-in');

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_21_03_warlock_artifact_map.sql (2026-11-09).
-- The map obtains this breadcrumb from QuestLineXQuest, independently of
-- Calydus's gossip option. Use the same unfinished-route/class predicate as
-- choice 245. Source 19 is evaluated by CanTakeQuest in UpdateAvailableQuestLines.
DELETE FROM conditions
 WHERE SourceTypeOrReferenceId=19 AND SourceGroup=0 AND SourceEntry=44089
 AND SourceId=0 AND Comment LIKE 'Warlock artifact map - %';
INSERT INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
SELECT 19,0,44089,0,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,
 CONCAT('Warlock artifact map - ',SUBSTRING(Comment,LENGTH('Warlock artifact choice - ')+1))
 FROM conditions
 WHERE SourceTypeOrReferenceId=32 AND SourceGroup=0 AND SourceEntry=245
 AND SourceId=0 AND Comment LIKE 'Warlock artifact choice - %';

-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_21_05_warlock_arsenal_breadcrumb.sql (2026-11-09).
-- Native QuestLine 274 orders 40684 -> 43984 -> 44089. The final selection
-- had an ender but no starter, so gossip could bypass it while the map offered it.
INSERT IGNORE INTO creature_queststarter (id,quest) VALUES (101097,44089);
UPDATE quest_template_addon SET PrevQuestID=40684 WHERE ID=43984 AND PrevQuestID=0;
UPDATE quest_template_addon SET PrevQuestID=43984 WHERE ID=44089 AND PrevQuestID=0;

-- Also retire the second-weapon breadcrumb if all acquisition routes finished.
DELETE FROM conditions WHERE SourceTypeOrReferenceId=19 AND SourceGroup=0
 AND SourceEntry=43984 AND SourceId=0 AND Comment LIKE 'Warlock arsenal breadcrumb - %';
INSERT INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
SELECT 19,0,43984,0,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,
 CONCAT('Warlock arsenal breadcrumb - ',SUBSTRING(Comment,LENGTH('Warlock artifact choice - ')+1))
 FROM conditions WHERE SourceTypeOrReferenceId=32 AND SourceGroup=0 AND SourceEntry=245
 AND SourceId=0 AND Comment LIKE 'Warlock artifact choice - %';

-- Open the same native artifact choice as 40684, with the accepting Player
-- as caster and target. Do not grant or reward these quests for existing players.
DELETE FROM smart_scripts WHERE entryorguid=101097 AND source_type=0 AND id IN(30,31)
 AND comment LIKE 'Warlock arsenal breadcrumb - %';
INSERT IGNORE INTO smart_scripts
 (entryorguid,source_type,id,event_type,event_param1,action_type,action_param1,target_type,comment)
VALUES
 (101097,0,30,19,43984,85,199411,7,'Warlock arsenal breadcrumb - second artifact accept opens choice'),
 (101097,0,31,19,44089,85,199411,7,'Warlock arsenal breadcrumb - final artifact accept opens choice');
