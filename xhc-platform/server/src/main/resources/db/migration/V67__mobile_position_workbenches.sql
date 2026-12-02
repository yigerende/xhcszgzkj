ALTER TABLE mobile_application ADD COLUMN desk jsonb NOT NULL DEFAULT '{}';
ALTER TABLE user_position ADD COLUMN is_primary boolean NOT NULL DEFAULT false;
UPDATE user_position u SET is_primary=true
FROM (SELECT DISTINCT ON (username) username,position_id FROM user_position ORDER BY username,position_id) first_position
WHERE u.username=first_position.username AND u.position_id=first_position.position_id;
CREATE UNIQUE INDEX user_position_primary ON user_position(username) WHERE is_primary;
DROP INDEX mobile_application_menu;
CREATE INDEX mobile_application_menu ON mobile_application(menu_id) WHERE deleted_at IS NULL;
CREATE INDEX mobile_application_portal ON mobile_application(portal_id) WHERE mode='WORKBENCH';
INSERT INTO mobile_application(id,name,icon,menu_id,portal_id,mode,sort_order)
SELECT x.id,x.name,base.icon,base.menu_id,p.id,'WORKBENCH',base.sort_order+1
FROM (VALUES ('marketing','营销业务工作台','crm'),('performance','绩效管理工作台','hr')) AS x(id,name,parent)
JOIN mobile_application base ON base.id=x.parent
JOIN portal_template p ON p.name=x.name AND p.deleted_at IS NULL AND p.enabled
ON CONFLICT(id) DO NOTHING;
INSERT INTO mobile_application(id,name,icon,menu_id,portal_id,mode,sort_order)
SELECT 'warehouse','仓库管理',icon,menu_id,portal_id,mode,sort_order+1 FROM mobile_application WHERE id='supply'
ON CONFLICT(id) DO NOTHING;
INSERT INTO mobile_application(id,name,icon,menu_id,mode,sort_order,desk)
SELECT 'self-service',m.name,m.icon,m.id,'WORKBENCH',990,'{"employee":true,"todoLabel":"我的待办"}'
FROM access_resource m WHERE m.name='员工自助' AND m.kind='TOP_MENU' AND m.deleted_at IS NULL ORDER BY m.sort_order LIMIT 1
ON CONFLICT(id) DO NOTHING;
WITH defaults(id,label,category,widgets) AS (VALUES
 ('crm','待跟进','客户管理','["my_followups","overdue_customers"]'),
 ('research','我的任务','研发管理','["my_tasks","my_changes","overdue_tasks"]'),
 ('supply','待采购','采购库存管理','["my_delivery","overdue_delivery","my_shortage"]'),
 ('warehouse','待收发','采购库存管理','["my_receipts","my_issues"]'),
 ('finance','待核对','财务管理','["desk_receivables","desk_payables","payment"]'),
 ('hr','待办理','人事管理','["desk_onboard","desk_probation","hr_services"]'),
 ('marketing','待转单','营销协同','["crm_quotes","crm_activities"]'),
 ('performance','待评价','绩效管理','["reviews","calibrations","ack"]'))
UPDATE mobile_application a SET desk=jsonb_build_object('todoLabel',d.label,'widgets',d.widgets::jsonb,
 'categoryId',(SELECT id FROM engine_category WHERE kind='flows' AND name=d.category ORDER BY id LIMIT 1),
 'positions',coalesce((SELECT jsonb_agg(p.id ORDER BY p.id) FROM app_position p JOIN org_unit o ON o.id=p.org_id
 WHERE p.enabled AND p.deleted_at IS NULL AND o.enabled AND o.deleted_at IS NULL AND CASE d.id
 WHEN 'crm' THEN p.name LIKE '销售%' AND p.name<>'销售助理'
 WHEN 'marketing' THEN p.name='销售助理'
 WHEN 'research' THEN o.name='科研中心'
 WHEN 'supply' THEN p.name='采购工程师'
 WHEN 'warehouse' THEN p.name='仓库管理员'
 WHEN 'finance' THEN o.name='财务部'
 WHEN 'hr' THEN p.name IN ('行政文员','HR-Agent 专员')
 WHEN 'performance' THEN p.name LIKE '%绩效%' END),'[]'::jsonb))
FROM defaults d WHERE a.id=d.id;
UPDATE mobile_application SET desk=desk||jsonb_build_object('portalAliases',(SELECT coalesce(jsonb_agg(p.id),'[]'::jsonb) FROM portal_template p JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version WHERE r.configuration->>'entryMenuId'='menu:crm:overview' AND p.deleted_at IS NULL)) WHERE id='crm';
CREATE INDEX audit_personal_desk_history ON audit_event(actor,object_type,resource_id,created_at DESC) WHERE stage='BUSINESS' AND outcome='SUCCESS' AND object_type IN ('model-record','crm-record');
CREATE VIEW mobile_desk_entry AS
 SELECT a.id,m.path FROM mobile_application a JOIN access_resource m ON m.id=a.menu_id WHERE a.mode='WORKBENCH' AND m.path LIKE '/workspace/%'
 UNION SELECT a.id,'/portals/'||p.id::text FROM mobile_application a JOIN portal_template p ON p.id=a.portal_id OR jsonb_exists(a.desk->'portalAliases',p.id::text) WHERE a.mode='WORKBENCH'
 UNION SELECT a.id,m.path FROM mobile_application a JOIN portal_template p ON p.id=a.portal_id OR jsonb_exists(a.desk->'portalAliases',p.id::text) JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version JOIN access_resource m ON m.id=r.configuration->>'entryMenuId' WHERE a.mode='WORKBENCH' AND m.path IS NOT NULL;
