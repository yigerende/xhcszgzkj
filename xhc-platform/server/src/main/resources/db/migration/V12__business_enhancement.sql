CREATE TABLE model_scope_rule (
 resource_id varchar(100) PRIMARY KEY REFERENCES access_resource(id), model_id varchar(40) NOT NULL REFERENCES business_model(id),
 operation varchar(10) NOT NULL CHECK(operation IN ('read','edit')), scope varchar(20) NOT NULL CHECK(scope IN ('DEPARTMENT','SUBTREE','SPECIFIED','ALL')),
 department_id varchar(64) REFERENCES org_unit(id), UNIQUE(model_id,operation,scope,department_id)
);
CREATE TABLE model_field_policy (
 model_id varchar(40) REFERENCES business_model(id), field_key varchar(40) NOT NULL,
 read_resource varchar(100) NOT NULL REFERENCES access_resource(id), write_resource varchar(100) NOT NULL REFERENCES access_resource(id),
 PRIMARY KEY(model_id,field_key)
);
ALTER TABLE model_record ADD COLUMN owner_org varchar(64) REFERENCES org_unit(id);
UPDATE model_record r SET owner_org=u.org_id FROM app_user u WHERE r.owner=u.username;
CREATE INDEX model_record_scope_idx ON model_record(model_id,owner_org,archived,number DESC);
CREATE TABLE model_browser (
 id varchar(40) PRIMARY KEY,name varchar(100) NOT NULL,version integer NOT NULL,enabled boolean NOT NULL DEFAULT true,
 updated_by varchar(64) REFERENCES app_user(username),updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE model_browser_release (
 browser_id varchar(40) REFERENCES model_browser(id),version integer NOT NULL,definition jsonb NOT NULL,
 created_by varchar(64) REFERENCES app_user(username),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(browser_id,version)
);
CREATE TRIGGER model_browser_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON model_browser_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE business_file (
 id uuid PRIMARY KEY,owner varchar(64) NOT NULL REFERENCES app_user(username),name varchar(180) NOT NULL,media_type varchar(100) NOT NULL,
 size integer NOT NULL CHECK(size BETWEEN 1 AND 10485760),content bytea NOT NULL,sha256 varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX business_file_owner_idx ON business_file(owner,created_at DESC);
CREATE TABLE record_file (
 record_id uuid REFERENCES model_record(id),file_id uuid REFERENCES business_file(id),field_key varchar(40) NOT NULL,
 PRIMARY KEY(record_id,file_id,field_key)
);
ALTER TABLE workflow_run DROP CONSTRAINT workflow_run_status_check;
ALTER TABLE workflow_run ADD CONSTRAINT workflow_run_status_check CHECK(status IN ('PENDING','RETURNED','APPROVED','REJECTED','WITHDRAWN'));
ALTER TABLE model_record DROP CONSTRAINT model_record_approval_status_check;
ALTER TABLE model_record ADD CONSTRAINT model_record_approval_status_check CHECK(approval_status IN ('DRAFT','PENDING','RETURNED','APPROVED','REJECTED','WITHDRAWN'));
CREATE TABLE workflow_transfer (
 id bigserial PRIMARY KEY,run_id uuid REFERENCES workflow_run(id),task_id varchar(64) NOT NULL,
 from_user varchar(64) REFERENCES app_user(username),to_user varchar(64) REFERENCES app_user(username),reason varchar(300) NOT NULL,created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX workflow_transfer_task_idx ON workflow_transfer(task_id,id DESC);
CREATE TABLE workflow_copy (
 run_id uuid REFERENCES workflow_run(id),username varchar(64) REFERENCES app_user(username),created_by varchar(64) REFERENCES app_user(username),
 snapshot jsonb NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(run_id,username)
);
CREATE TABLE notification_rule (
 event varchar(30) PRIMARY KEY,name varchar(100) NOT NULL,enabled boolean NOT NULL DEFAULT true,version integer NOT NULL DEFAULT 1
);
INSERT INTO notification_rule(event,name) VALUES ('TASK','待办通知'),('RETURNED','退回修改通知'),('APPROVED','审批通过通知'),('REJECTED','审批拒绝通知'),('WITHDRAWN','撤回通知'),('TRANSFER','转办通知'),('COPY','抄送通知');
CREATE TABLE notification_job (
 id uuid PRIMARY KEY,event varchar(30) NOT NULL,recipient varchar(64) REFERENCES app_user(username),title varchar(150) NOT NULL,body varchar(2000) NOT NULL,
 target_id uuid, target_type varchar(20) NOT NULL DEFAULT 'FLOW',dedup_key varchar(200) NOT NULL UNIQUE,
 status varchar(20) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','SENT','FAILED','SUPPRESSED')),
 attempts integer NOT NULL DEFAULT 0,error_code varchar(100),created_at timestamptz NOT NULL DEFAULT now(),sent_at timestamptz
);
CREATE INDEX notification_job_pending_idx ON notification_job(status,created_at);
CREATE TABLE inbox_message (
 id uuid PRIMARY KEY REFERENCES notification_job(id),recipient varchar(64) NOT NULL REFERENCES app_user(username),read_at timestamptz
);
CREATE INDEX inbox_recipient_idx ON inbox_message(recipient,read_at,id);
INSERT INTO access_resource(id,name,kind,sort_order) VALUES
 ('browsers:read','查看自定义浏览框配置','FUNCTION',160),('browsers:write','维护自定义浏览框','FUNCTION',161),
 ('messages:manage','管理通知规则与发送记录','FUNCTION',162),('records:export','导出已授权台账数据','FUNCTION',163),
 ('files:upload','上传业务附件','FUNCTION',164),('directory:select','选择人员与部门','FUNCTION',165),
 ('workflow:transfer','转办本人待办','FUNCTION',166),('workflow:copy','抄送本人审批可见内容','FUNCTION',167),('workflow:withdraw','撤回本人未办审批','FUNCTION',168);
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('browsers:read','browsers:write','messages:manage','records:export','files:upload','directory:select','workflow:transfer','workflow:copy','workflow:withdraw');
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','EMPLOYEE' FROM access_resource WHERE id IN ('files:upload','directory:select','workflow:withdraw');
INSERT INTO access_resource(id,name,kind,parent_id,path,icon,sort_order,page_key) VALUES ('menu:home:messages','消息中心','SIDE_MENU','menu:home','/messages','bell',20,'messages');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('menu:home:messages','ALL','*');
INSERT INTO access_resource(id,name,kind,sort_order,page_key) VALUES ('messages:read','查看本人消息','FUNCTION',169,'messages');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('messages:read','ALL','*');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','business:initialize','business-v12','config','业务平台','初始化浏览框、业务数据范围、附件、审批操作及站内通知基础','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');

ALTER TABLE workflow_decision DROP CONSTRAINT IF EXISTS workflow_decision_decision_check;
ALTER TABLE workflow_decision ADD CONSTRAINT workflow_decision_decision_check CHECK(decision IN ('APPROVE','RETURN','RESUBMIT','REJECT'));
CREATE TABLE workflow_operation (
 id bigserial PRIMARY KEY,run_id uuid NOT NULL REFERENCES workflow_run(id),actor varchar(64) NOT NULL REFERENCES app_user(username),
 action varchar(20) NOT NULL,reason varchar(300) NOT NULL DEFAULT '',created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX workflow_operation_run_idx ON workflow_operation(run_id,id);
CREATE TRIGGER workflow_operation_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_operation FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TRIGGER workflow_copy_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_copy FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
