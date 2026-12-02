ALTER TABLE access_resource ADD COLUMN page_key varchar(32);
ALTER TABLE access_resource ADD COLUMN description varchar(300) NOT NULL DEFAULT '';
ALTER TABLE access_resource ADD COLUMN deleted_at timestamptz;
UPDATE access_resource SET page_key=CASE path
  WHEN '/' THEN 'home' WHEN '/requests' THEN 'requests' WHEN '/requests/tasks' THEN 'tasks'
  WHEN '/requests/new' THEN 'start' WHEN '/applications' THEN 'applications'
  WHEN '/knowledge' THEN 'knowledge' WHEN '/assistant' THEN 'assistant' END WHERE kind='SIDE_MENU';
-- Functional checks follow the current menu bound to a page, including after moving/recreating a menu.
UPDATE access_resource SET page_key=CASE id
  WHEN 'workflow:read' THEN 'requests' WHEN 'workflow:tasks' THEN 'tasks' WHEN 'workflow:approve' THEN 'tasks'
  WHEN 'workflow:start' THEN 'start' WHEN 'agent:read' THEN 'assistant' END, parent_id=NULL
  WHERE kind='FUNCTION' AND parent_id IS NOT NULL;
ALTER TABLE access_resource ADD CONSTRAINT access_menu_shape CHECK (
  (kind='TOP_MENU' AND parent_id IS NULL AND page_key IS NULL AND path IS NULL) OR
  (kind='SIDE_MENU' AND parent_id IS NOT NULL AND page_key IS NOT NULL AND path IS NOT NULL) OR
  kind='FUNCTION'
);
CREATE UNIQUE INDEX access_live_page_idx ON access_resource(page_key)
  WHERE kind='SIDE_MENU' AND deleted_at IS NULL AND page_key<>'workspace';
CREATE UNIQUE INDEX access_live_path_idx ON access_resource(path)
  WHERE kind='SIDE_MENU' AND deleted_at IS NULL;
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','menu:initialize','menu-management-v5','config','菜单管理','启用菜单维护及业务页面绑定','menu','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
