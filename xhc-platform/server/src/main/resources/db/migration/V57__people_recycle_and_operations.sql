ALTER TABLE app_user ADD COLUMN deleted_at timestamptz;
ALTER TABLE app_user ADD CONSTRAINT deleted_user_disabled CHECK(deleted_at IS NULL OR NOT enabled);
CREATE INDEX app_user_directory_current ON app_user(org_id,display_name,username) WHERE deleted_at IS NULL;
INSERT INTO access_resource(id,name,kind,sort_order) VALUES
 ('users:delete','移入与恢复员工账号回收站','FUNCTION',22),
 ('users:password-reset','人事重置普通员工密码','FUNCTION',23),
 ('directory:manage','维护员工公开工作资料','FUNCTION',24);
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('users:delete','users:password-reset','directory:manage');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','directory:upgrade','directory-v57','config','组织人员','增加可恢复账号清理与独立人员操作权限','directory','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
