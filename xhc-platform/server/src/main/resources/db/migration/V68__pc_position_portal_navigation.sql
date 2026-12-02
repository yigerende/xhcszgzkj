-- Keep portal menu IDs, links and their existing access rules. A position portal
-- still requires its published audience and widget-level data permissions.
INSERT INTO access_resource(id,name,kind,icon,sort_order,enabled,min_level)
SELECT 'menu:position-portals','岗位门户','TOP_MENU','monitor',sort_order+1,enabled,min_level
FROM access_resource WHERE id='menu:home';

INSERT INTO access_rule(resource_id,subject_type,subject_id,include_descendants,min_level,max_level)
SELECT 'menu:position-portals',subject_type,subject_id,include_descendants,min_level,max_level
FROM access_rule WHERE resource_id='menu:home';

UPDATE access_resource SET name='首页',version=version+1 WHERE id='menu:home' AND name='工作门户';
UPDATE access_resource m SET parent_id='menu:position-portals',version=m.version+1
FROM portal_template p JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version
WHERE m.parent_id='menu:home' AND m.page_key='portal:'||p.id::text AND NOT p.is_default
  AND m.display_area='NAVIGATION' AND m.deleted_at IS NULL
  AND coalesce((r.configuration#>>'{navigation,standalone}')::boolean,true);

-- Initialize the desktop assignment from the installed desks. Procurement and
-- warehouse already have distinct position grants despite sharing a mobile desk.
WITH bindings(portal_name,app_id) AS (VALUES
 ('CEO驾驶舱','ceo'),('研发门户','research'),('营销门户','crm'),('财务门户','finance'),('人事门户','hr')
)
INSERT INTO access_rule(resource_id,subject_type,subject_id)
SELECT DISTINCT m.id,'POSITION',pos.id
FROM bindings b JOIN mobile_application a ON a.id=b.app_id AND a.enabled AND a.deleted_at IS NULL
JOIN access_resource m ON m.parent_id='menu:position-portals' AND m.name=b.portal_name
CROSS JOIN LATERAL jsonb_array_elements_text(a.desk->'positions') assignment(id)
JOIN app_position pos ON pos.id=assignment.id AND pos.enabled AND pos.deleted_at IS NULL
WHERE NOT EXISTS(SELECT 1 FROM access_rule g WHERE g.resource_id=m.id AND g.subject_type='POSITION' AND g.subject_id=pos.id);
