CREATE TABLE portal_template (
 id uuid PRIMARY KEY,name varchar(100) NOT NULL,draft jsonb NOT NULL,version int NOT NULL DEFAULT 1,
 published_version int,enabled boolean NOT NULL DEFAULT true,is_default boolean NOT NULL DEFAULT false,
 priority int NOT NULL DEFAULT 0,audience jsonb NOT NULL DEFAULT '[]',deleted_at timestamptz,
 updated_by varchar(64) REFERENCES app_user(username),updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE portal_release (
 template_id uuid NOT NULL REFERENCES portal_template(id),version int NOT NULL,configuration jsonb NOT NULL,
 actor varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(template_id,version)
);
CREATE TRIGGER portal_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON portal_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE UNIQUE INDEX portal_one_default ON portal_template(is_default) WHERE is_default AND enabled AND deleted_at IS NULL;
CREATE INDEX portal_match ON portal_template(priority DESC,id) WHERE enabled AND published_version IS NOT NULL AND deleted_at IS NULL;

CREATE TABLE notice_category(id uuid PRIMARY KEY,name varchar(80) NOT NULL,version int NOT NULL DEFAULT 1,deleted_at timestamptz);
CREATE UNIQUE INDEX notice_category_name ON notice_category(lower(name)) WHERE deleted_at IS NULL;
CREATE TABLE collaboration_notice (
 id uuid PRIMARY KEY,category_id uuid NOT NULL REFERENCES notice_category(id),title varchar(150) NOT NULL,
 content jsonb NOT NULL,attachments jsonb NOT NULL DEFAULT '[]',audience jsonb NOT NULL,
 status varchar(20) NOT NULL DEFAULT 'DRAFT' CHECK(status IN ('DRAFT','SCHEDULED','PUBLISHED','WITHDRAWN')),
 pinned boolean NOT NULL DEFAULT false,require_ack boolean NOT NULL DEFAULT false,
 publish_at timestamptz,expires_at timestamptz,published_at timestamptz,version int NOT NULL DEFAULT 1,release_version int,
 author varchar(64) NOT NULL REFERENCES app_user(username),updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(expires_at IS NULL OR publish_at IS NULL OR expires_at>publish_at)
);
CREATE TABLE notice_release (
 notice_id uuid NOT NULL REFERENCES collaboration_notice(id),version int NOT NULL,snapshot jsonb NOT NULL,
 actor varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(notice_id,version)
);
CREATE TRIGGER notice_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON notice_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE notice_receipt (
 notice_id uuid NOT NULL REFERENCES collaboration_notice(id),release_version int NOT NULL,username varchar(64) NOT NULL REFERENCES app_user(username),
 read_at timestamptz,ack_at timestamptz,PRIMARY KEY(notice_id,release_version,username)
);
CREATE INDEX notice_status_due ON collaboration_notice(status,publish_at,id);
CREATE INDEX notice_published_order ON collaboration_notice(pinned DESC,published_at DESC,id) WHERE status='PUBLISHED';
CREATE TABLE collaboration_fanout (
 id uuid PRIMARY KEY,kind varchar(20) NOT NULL,target_id uuid NOT NULL,revision int NOT NULL,
 actor varchar(64) NOT NULL,cursor_name varchar(64) NOT NULL DEFAULT '',done boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now(),UNIQUE(kind,target_id,revision)
);
CREATE INDEX collaboration_fanout_pending ON collaboration_fanout(created_at,id) WHERE NOT done;

CREATE TABLE calendar_event (
 id uuid PRIMARY KEY,owner varchar(64) NOT NULL REFERENCES app_user(username),title varchar(150) NOT NULL,description varchar(4000) NOT NULL DEFAULT '',
 starts_at timestamptz NOT NULL,ends_at timestamptz NOT NULL,all_day boolean NOT NULL DEFAULT false,location varchar(200) NOT NULL DEFAULT '',
 status varchar(20) NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','COMPLETED','CANCELLED')),
 remind_minutes int NOT NULL DEFAULT 15 CHECK(remind_minutes BETWEEN 0 AND 10080),
 target_type varchar(20),target_id uuid,target_kind varchar(40),version int NOT NULL DEFAULT 1,
 created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),CHECK(ends_at>starts_at)
);
CREATE TABLE calendar_participant (
 event_id uuid NOT NULL REFERENCES calendar_event(id),username varchar(64) NOT NULL REFERENCES app_user(username),
 completed_at timestamptz,reminded_version int NOT NULL DEFAULT 0,PRIMARY KEY(event_id,username)
);
CREATE INDEX calendar_user ON calendar_participant(username,event_id);
CREATE INDEX calendar_window ON calendar_event(starts_at,ends_at,id);
CREATE INDEX calendar_due ON calendar_event(starts_at,id) WHERE status='ACTIVE';

ALTER TABLE notification_rule ADD COLUMN title_template varchar(150) NOT NULL DEFAULT '';
ALTER TABLE notification_rule ADD COLUMN body_template varchar(2000) NOT NULL DEFAULT '';
ALTER TABLE notification_job ADD COLUMN source_hash varchar(64);
CREATE TABLE collaboration_command(actor varchar(64) NOT NULL REFERENCES app_user(username),request_id uuid NOT NULL,fingerprint varchar(64) NOT NULL,result_id uuid NOT NULL,PRIMARY KEY(actor,request_id));
CREATE TABLE notification_preference(username varchar(64) NOT NULL REFERENCES app_user(username),event varchar(30) NOT NULL REFERENCES notification_rule(event),enabled boolean NOT NULL DEFAULT true,version int NOT NULL DEFAULT 1,PRIMARY KEY(username,event));
INSERT INTO notification_rule(event,name) VALUES ('NOTICE','公告发布'),('CALENDAR','日程安排与提醒'),('FLOW_URGE','流程催办'),('FLOW_DUE','节点即将到期'),('FLOW_OVERDUE','流程超时督办'),('DELEGATION','审批委托');

CREATE TABLE workflow_delegation (
 id uuid PRIMARY KEY,principal varchar(64) NOT NULL REFERENCES app_user(username),delegate varchar(64) NOT NULL REFERENCES app_user(username),
 workflow_ids jsonb NOT NULL DEFAULT '[]',starts_at timestamptz NOT NULL,ends_at timestamptz NOT NULL,
 enabled boolean NOT NULL DEFAULT true,version int NOT NULL DEFAULT 1,reason varchar(300) NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),CHECK(principal<>delegate),CHECK(ends_at>starts_at)
);
CREATE INDEX delegation_active ON workflow_delegation(delegate,starts_at,ends_at) WHERE enabled;
ALTER TABLE workflow_decision ADD COLUMN delegated_by varchar(64) REFERENCES app_user(username);
ALTER TABLE workflow_decision ADD COLUMN delegation_id uuid REFERENCES workflow_delegation(id);
CREATE TABLE workflow_sla_rule (
 workflow_id varchar(40) NOT NULL REFERENCES workflow_design(id),node_id varchar(30) NOT NULL,
 due_minutes int NOT NULL CHECK(due_minutes BETWEEN 1 AND 525600),remind_minutes int NOT NULL CHECK(remind_minutes BETWEEN 0 AND 525600),
 supervisor varchar(64) REFERENCES app_user(username),enabled boolean NOT NULL DEFAULT true,version int NOT NULL DEFAULT 1,
 actor varchar(64) NOT NULL REFERENCES app_user(username),effective_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(workflow_id,node_id)
);
CREATE TABLE workflow_task_clock (
 task_id varchar(64) PRIMARY KEY,run_id uuid NOT NULL REFERENCES workflow_run(id),node_id varchar(30) NOT NULL,
 rule_version int NOT NULL,due_at timestamptz NOT NULL,remind_at timestamptz NOT NULL,supervisor varchar(64),
 actor varchar(64) NOT NULL,reminded boolean NOT NULL DEFAULT false,escalated boolean NOT NULL DEFAULT false
);
CREATE INDEX task_clock_due ON workflow_task_clock(due_at,task_id) WHERE NOT escalated;
CREATE TABLE workflow_urge (
 id uuid PRIMARY KEY,run_id uuid NOT NULL REFERENCES workflow_run(id),task_id varchar(64) NOT NULL,actor varchar(64) NOT NULL REFERENCES app_user(username),
 request_id uuid NOT NULL,reason varchar(300) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),UNIQUE(actor,request_id)
);
CREATE INDEX workflow_urge_throttle ON workflow_urge(run_id,task_id,actor,created_at DESC);

INSERT INTO access_resource(id,name,kind,parent_id,path,icon,sort_order,page_key) VALUES
 ('menu:home:notices','公告资讯','SIDE_MENU','menu:home','/notices','file',30,'notices'),
 ('menu:home:calendar','我的日程','SIDE_MENU','menu:home','/calendar','calendar',40,'calendar'),
 ('menu:workflow:delegations','审批委托','SIDE_MENU','menu:workflow','/delegations','users',70,'delegations');
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ALL','*' FROM access_resource WHERE id IN ('menu:home:notices','menu:home:calendar','menu:workflow:delegations');
INSERT INTO access_resource(id,name,kind,page_key) VALUES
 ('portals:manage','门户配置与发布','FUNCTION',NULL),('portals:read','读取分配的门户','FUNCTION','home'),
 ('notices:manage','公告分类与发布管理','FUNCTION',NULL),('notices:read','查看授权公告与确认阅读','FUNCTION','notices'),
 ('calendar:read','查看本人与参与日程','FUNCTION','calendar'),('calendar:write','维护本人日程与参与状态','FUNCTION','calendar'),
 ('workflow:urge','催办本人申请','FUNCTION','requests'),('workflow:delegate','设置本人审批委托','FUNCTION','delegations'),
 ('flows:operate','流程运行督办与时限设置','FUNCTION',NULL);
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('portals:manage','portals:read','notices:manage','notices:read','calendar:read','calendar:write','workflow:urge','workflow:delegate','flows:operate');
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','EMPLOYEE' FROM access_resource WHERE id IN ('portals:read','notices:read','calendar:read','calendar:write','workflow:urge','workflow:delegate');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','collaboration:initialize','collaboration-v28','config','协同工作空间','登记门户发布、公告日程、通知增强和流程运营基础；不创建虚构经营内容','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
