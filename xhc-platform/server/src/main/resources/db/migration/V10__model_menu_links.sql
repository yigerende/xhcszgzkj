ALTER TABLE access_resource ALTER COLUMN page_key TYPE varchar(100);
ALTER TABLE access_resource ADD COLUMN link_url varchar(2000);
DROP INDEX access_live_page_idx;
CREATE UNIQUE INDEX access_live_page_idx ON access_resource(page_key)
 WHERE kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL AND page_key NOT IN ('workspace','link');
-- Shared record capabilities retain their explicit grants. Each model's read
-- capability is now bound to its own menu, or the original catalogue initially.
UPDATE access_resource SET page_key='records',version=version+1
 WHERE kind='FUNCTION' AND id LIKE 'model:%:read';
UPDATE access_resource SET page_key=NULL,version=version+1 WHERE id IN ('records:read','records:write');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','menu:model-links','menus-v10','config','菜单管理','启用已发布模型台账与网页链接入口；保留显式授权与数据归属','menu','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
