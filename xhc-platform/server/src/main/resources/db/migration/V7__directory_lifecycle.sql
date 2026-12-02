ALTER TABLE org_unit ADD COLUMN enabled boolean NOT NULL DEFAULT true;
ALTER TABLE org_unit ADD COLUMN version integer NOT NULL DEFAULT 1;
ALTER TABLE app_position ADD COLUMN enabled boolean NOT NULL DEFAULT true;
ALTER TABLE app_position ADD COLUMN version integer NOT NULL DEFAULT 1;
ALTER TABLE app_role ADD COLUMN enabled boolean NOT NULL DEFAULT true;
ALTER TABLE app_role ADD COLUMN version integer NOT NULL DEFAULT 1;
ALTER TABLE app_role ADD COLUMN description varchar(300) NOT NULL DEFAULT '';
INSERT INTO access_resource(id,name,kind,sort_order) VALUES
 ('users:write','维护员工账号与登录凭据','FUNCTION',21),
 ('roles:write','维护角色目录与状态','FUNCTION',41);
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('users:write','roles:write')
 AND EXISTS(SELECT 1 FROM app_role WHERE code='ADMIN');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','directory:initialize','directory-v7','config','组织人员','增加组织岗位角色状态及员工维护权限','directory','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
