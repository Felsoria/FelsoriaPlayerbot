-- Ported from Brytenwally/LegionCore-7.3.5 sql/updates/world/2026_10_13_00_dreadscar_claim.sql (2026-11-09).
-- The return to Dreadscar follows the introduction and one artifact branch.
UPDATE quest_template_addon SET PrevQuestID=40729 WHERE ID=40731 AND PrevQuestID=0;
-- These three return-to-Calydus alternatives were attached to Dark Whispers
-- itself, making the first Demonology artifact require an existing artifact.
DELETE FROM conditions WHERE SourceTypeOrReferenceId=19 AND SourceGroup=0
 AND SourceEntry=42125 AND SourceId=0 AND ConditionTypeOrReference=8
 AND ConditionTarget=0 AND NegativeCondition=0 AND ConditionValue2=0 AND ConditionValue3=0
 AND ((ElseGroup=0 AND ConditionValue1=42125) OR (ElseGroup=1 AND ConditionValue1=40712)
 OR (ElseGroup=2 AND ConditionValue1=43254));
INSERT IGNORE INTO conditions
 (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
VALUES
 (19,0,40731,0,0,8,0,40712,0,0,0,'Dreadscar - Affliction artifact returned'),
 (19,0,40731,0,1,8,0,41156,0,0,0,'Dreadscar - alternate Affliction return'),
 (19,0,40731,0,2,8,0,42125,0,0,0,'Dreadscar - Demonology artifact returned'),
 (19,0,40731,0,3,8,0,43254,0,0,0,'Dreadscar - Destruction artifact returned');
