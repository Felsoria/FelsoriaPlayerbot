-- Death Knight and Druid native artifact chests, adapted from the DemonCore
-- 2026_11_09 artifact-acquisition migrations for the Felsoria world schema.

CREATE TEMPORARY TABLE class_hall_pickup (
    entry INT UNSIGNED PRIMARY KEY,
    item INT UNSIGNED NOT NULL,
    class_mask INT UNSIGNED NOT NULL,
    map_id INT UNSIGNED NOT NULL,
    scenario INT UNSIGNED NOT NULL,
    step INT UNSIGNED NOT NULL,
    quest INT UNSIGNED NOT NULL,
    alternate INT UNSIGNED NOT NULL
);

INSERT INTO class_hall_pickup VALUES
    (247566,128402,32,1489,940,9,40740,0),
    (247386,128292,32,1480,901,6,38990,0),
    (246699,128403,32,1533,0,0,40934,40986),
    (246437,128858,1024,1533,0,0,40838,0),
    (248853,128821,1024,1536,990,7,40647,0),
    (250386,128860,1024,1612,1108,6,42430,0),
    (248499,128306,1024,1599,1061,5,41689,0);

-- Apply only to the native chest and the expected item already present in its loot table.
DELETE pickup FROM class_hall_pickup pickup
LEFT JOIN gameobject_template object
    ON object.entry=pickup.entry AND object.type=3
   AND object.AIName='SmartGameObjectAI' AND object.ScriptName IN ('','go_class_hall_artifact_pickup')
   AND object.Data1 IN (0,pickup.entry)
LEFT JOIN gameobject_loot_template loot ON loot.entry=pickup.entry AND loot.item=pickup.item
WHERE object.entry IS NULL OR loot.entry IS NULL;

START TRANSACTION;

UPDATE gameobject_template object
JOIN class_hall_pickup pickup ON pickup.entry=object.entry
SET object.Data1=pickup.entry, object.ScriptName='go_class_hall_artifact_pickup';

DELETE c FROM conditions c
JOIN class_hall_pickup pickup ON pickup.entry=c.SourceGroup AND pickup.item=c.SourceEntry
WHERE c.SourceTypeOrReferenceId=4 AND c.SourceId=0 AND c.Comment='Class hall artifact pickup';

-- Loot requires a living player in the acquisition with no existing copy.
-- Existing native quest-state and scene actions are preserved.
INSERT IGNORE INTO conditions
    (SourceTypeOrReferenceId,SourceGroup,SourceEntry,SourceId,ElseGroup,ConditionTypeOrReference,
     ConditionTarget,ConditionValue1,ConditionValue2,ConditionValue3,NegativeCondition,Comment)
SELECT 4,p.entry,p.item,0,branch.grp,IF(rule.kind=0,branch.status,rule.kind),0,
       CASE rule.kind
         WHEN 2 THEN p.item WHEN 15 THEN p.class_mask WHEN 22 THEN p.map_id WHEN 44 THEN p.scenario
         WHEN 36 THEN 0 ELSE IF(branch.grp<2,p.quest,p.alternate) END,
       CASE rule.kind WHEN 2 THEN 1 WHEN 44 THEN p.step ELSE 0 END,
       IF(rule.kind=2,1,0),rule.inverted,'Class hall artifact pickup'
FROM class_hall_pickup p
CROSS JOIN (SELECT 0 grp,9 status UNION ALL SELECT 1,28 UNION ALL SELECT 2,9 UNION ALL SELECT 3,28) branch
CROSS JOIN (SELECT 2 kind,1 inverted UNION ALL SELECT 15,0 UNION ALL SELECT 22,0
            UNION ALL SELECT 44,0 UNION ALL SELECT 36,0 UNION ALL SELECT 0,0 UNION ALL SELECT 8,1) rule
WHERE (branch.grp<2 OR p.alternate<>0) AND (rule.kind<>44 OR p.scenario<>0);

-- Only completed loot may trigger the Scythe pickup scene.
DELETE s FROM smart_scripts s JOIN class_hall_pickup p ON p.entry=s.entryorguid
WHERE s.entryorguid=246437 AND s.source_type=1 AND s.id=1
  AND s.event_type=64 AND s.action_type=85 AND s.action_param1=205387;

COMMIT;
DROP TEMPORARY TABLE class_hall_pickup;

-- Fire the native existing-item equip at the end of these three scenes.
UPDATE spell_scene
SET ScriptName='scene_class_hall_artifact_equipment'
WHERE MiscValue IN (1071,1168,1282) AND COALESCE(ScriptName,'')='';

INSERT IGNORE INTO spell_scene_event (MiscValue,Event,trigerSpell,MonsterCredit,comment)
SELECT MiscValue,'complete',CASE MiscValue WHEN 1071 THEN 197092 WHEN 1168 THEN 200134 ELSE 214715 END,
       0,'Class hall artifact equipment on scene completion'
FROM spell_scene
WHERE MiscValue IN (1071,1168,1282) AND ScriptName='scene_class_hall_artifact_equipment';
