ALTER TABLE org_unit ADD COLUMN kind varchar(20) NOT NULL DEFAULT 'DEPARTMENT'
  CHECK (kind IN ('COMPANY','BRANCH','DEPARTMENT'));
UPDATE org_unit SET kind='COMPANY' WHERE parent_id IS NULL;
ALTER TABLE app_user ADD COLUMN security_level integer NOT NULL DEFAULT 10 CHECK (security_level BETWEEN 0 AND 100);
ALTER TABLE app_user ADD COLUMN access_version integer NOT NULL DEFAULT 1;
UPDATE app_user SET security_level=100 WHERE username IN (SELECT username FROM user_role WHERE role_code='ADMIN');
CREATE TABLE app_position (
  id varchar(64) PRIMARY KEY, name varchar(100) NOT NULL, org_id varchar(64) NOT NULL REFERENCES org_unit(id),
  UNIQUE(org_id,name)
);
CREATE TABLE user_position (
  username varchar(64) REFERENCES app_user(username), position_id varchar(64) REFERENCES app_position(id),
  PRIMARY KEY(username,position_id)
);
CREATE TABLE access_resource (
  id varchar(100) PRIMARY KEY, name varchar(100) NOT NULL,
  kind varchar(20) NOT NULL CHECK(kind IN ('TOP_MENU','SIDE_MENU','FUNCTION')),
  parent_id varchar(100) REFERENCES access_resource(id), path varchar(100), icon varchar(30),
  sort_order integer NOT NULL DEFAULT 0, enabled boolean NOT NULL DEFAULT true,
  min_level integer NOT NULL DEFAULT 0 CHECK(min_level BETWEEN 0 AND 100), version integer NOT NULL DEFAULT 1
);
CREATE TABLE access_rule (
  id bigserial PRIMARY KEY, resource_id varchar(100) NOT NULL REFERENCES access_resource(id),
  subject_type varchar(20) NOT NULL CHECK(subject_type IN ('DEPARTMENT','BRANCH','ALL','USER','ROLE','POSITION')),
  subject_id varchar(64) NOT NULL,
  include_descendants boolean NOT NULL DEFAULT false,
  min_level integer NOT NULL DEFAULT 0, max_level integer NOT NULL DEFAULT 100,
  CHECK(min_level BETWEEN 0 AND 100 AND max_level BETWEEN min_level AND 100),
  CHECK(subject_type IN ('DEPARTMENT','BRANCH') OR NOT include_descendants),
  CHECK(subject_type<>'ALL' OR subject_id='*')
);
CREATE INDEX access_rule_resource_idx ON access_rule(resource_id);
CREATE INDEX access_rule_subject_idx ON access_rule(subject_type,subject_id);
INSERT INTO access_resource(id,name,kind,path,icon,sort_order) VALUES
 ('menu:home','工作门户','TOP_MENU',NULL,'monitor',10),
 ('menu:workflow','流程中心','TOP_MENU',NULL,'flow',20),
 ('menu:applications','应用中心','TOP_MENU',NULL,'grid',30),
 ('menu:knowledge','知识中心','TOP_MENU',NULL,'file',40),
 ('menu:assistant','业务助手','TOP_MENU',NULL,'sparkles',50);
INSERT INTO access_resource(id,name,kind,parent_id,path,icon,sort_order) VALUES
 ('menu:home:overview','我的工作台','SIDE_MENU','menu:home','/','monitor',10),
 ('menu:workflow:mine','我发起的','SIDE_MENU','menu:workflow','/requests','file',10),
 ('menu:workflow:tasks','我的待办','SIDE_MENU','menu:workflow','/requests/tasks','flow',20),
 ('menu:workflow:start','发起申请','SIDE_MENU','menu:workflow','/requests/new','plus',30),
 ('menu:applications:catalog','应用目录','SIDE_MENU','menu:applications','/applications','grid',10),
 ('menu:knowledge:library','企业知识','SIDE_MENU','menu:knowledge','/knowledge','file',10),
 ('menu:assistant:chat','业务会话','SIDE_MENU','menu:assistant','/assistant','sparkles',10);
INSERT INTO access_resource(id,name,kind,parent_id,sort_order) VALUES
 ('org:read','查看组织','FUNCTION',NULL,10),('org:write','维护组织与岗位','FUNCTION',NULL,20),
 ('permissions:read','查看授权配置与人员等级','FUNCTION',NULL,30),('permissions:write','维护授权与人员访问属性','FUNCTION',NULL,40),
 ('forms:write','设计与保存表单草稿','FUNCTION',NULL,50),('platform:read','查看管理概览与流程定义','FUNCTION',NULL,60),
 ('audit:read','查询审计记录','FUNCTION',NULL,70),('audit:detail','查看审计详情','FUNCTION',NULL,80),
 ('workflow:read','查看本人申请','FUNCTION','menu:workflow:mine',90),
 ('workflow:tasks','查看本人待办','FUNCTION','menu:workflow:tasks',100),
 ('workflow:start','提交基础申请','FUNCTION','menu:workflow:start',110),
 ('workflow:approve','办理本人审批任务','FUNCTION','menu:workflow:tasks',120),
 ('agent:read','查看业务助手状态','FUNCTION','menu:assistant:chat',130);
-- Preserve the previously accessible portal. Each resource can now be restricted independently.
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT id,'ALL','*' FROM access_resource WHERE kind<>'FUNCTION' OR id IN ('workflow:read','workflow:tasks','agent:read');
-- Existing functional grants migrate once. The old table is retained as historical migration input only.
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT p.permission,'ROLE',p.role_code FROM role_permission p JOIN access_resource r ON r.id=p.permission;
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT p,'ROLE','ADMIN' FROM unnest(ARRAY['permissions:read','permissions:write']) p
 WHERE EXISTS(SELECT 1 FROM app_role WHERE code='ADMIN');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','permissions:initialize','scoped-access-v4','config','角色权限','迁移既有角色授权并初始化分层菜单与人员安全等级','permission','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
