ALTER TABLE org_unit ADD COLUMN deleted_at timestamptz;
ALTER TABLE app_position ADD COLUMN deleted_at timestamptz;
ALTER TABLE org_unit ADD CONSTRAINT deleted_org_disabled CHECK(deleted_at IS NULL OR NOT enabled);
ALTER TABLE app_position ADD CONSTRAINT deleted_position_disabled CHECK(deleted_at IS NULL OR NOT enabled);
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','directory:upgrade','directory-v58','config','组织人员','增加组织与岗位回收站，保留历史关联','directory','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
