CREATE TABLE workflow_design (
 id varchar(40) PRIMARY KEY, name varchar(100) NOT NULL, definition jsonb NOT NULL,
 version integer NOT NULL DEFAULT 1, published_version integer NOT NULL DEFAULT 0,
 updated_by varchar(64) NOT NULL REFERENCES app_user(username), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE workflow_release (
 workflow_id varchar(40) NOT NULL REFERENCES workflow_design(id), version integer NOT NULL,
 name varchar(100) NOT NULL, definition jsonb NOT NULL, process_definition_id varchar(100) NOT NULL UNIQUE,
 published_by varchar(64) NOT NULL REFERENCES app_user(username), published_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workflow_id,version)
);
CREATE TRIGGER workflow_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_release
 FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE workflow_run (
 id uuid PRIMARY KEY, workflow_id varchar(40) NOT NULL, workflow_version integer NOT NULL,
 record_id uuid NOT NULL UNIQUE REFERENCES model_record(id), applicant varchar(64) NOT NULL REFERENCES app_user(username),
 process_id varchar(64) UNIQUE, status varchar(20) NOT NULL CHECK(status IN ('PENDING','RETURNED','APPROVED')),
 version integer NOT NULL DEFAULT 1, request_key uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), completed_at timestamptz,
 FOREIGN KEY(workflow_id,workflow_version) REFERENCES workflow_release(workflow_id,version), UNIQUE(applicant,request_key)
);
CREATE TABLE workflow_decision (
 id bigserial PRIMARY KEY, run_id uuid NOT NULL REFERENCES workflow_run(id), task_id varchar(64) NOT NULL UNIQUE,
 node_id varchar(40) NOT NULL, node_name varchar(100) NOT NULL, actor varchar(64) NOT NULL REFERENCES app_user(username),
 decision varchar(20) NOT NULL, comment varchar(1000) NOT NULL DEFAULT '', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE workflow_action_execution (
 id bigserial PRIMARY KEY, run_id uuid NOT NULL REFERENCES workflow_run(id), node_id varchar(40) NOT NULL,
 action varchar(40) NOT NULL, phase varchar(20) NOT NULL, outcome varchar(20) NOT NULL DEFAULT 'SUCCESS', created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE model_record ADD COLUMN approval_status varchar(20) NOT NULL DEFAULT 'DRAFT'
 CHECK(approval_status IN ('DRAFT','PENDING','RETURNED','APPROVED'));
CREATE INDEX workflow_run_applicant_idx ON workflow_run(applicant,created_at DESC);
CREATE INDEX workflow_decision_run_idx ON workflow_decision(run_id,id);
INSERT INTO access_resource(id,name,kind,sort_order) VALUES
 ('flows:read','查看流程配置','FUNCTION',150),('flows:write','维护流程设计草稿','FUNCTION',151),('flows:publish','发布审批流程','FUNCTION',152);
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('flows:read','flows:write','flows:publish');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','flow:initialize','flows-v9','config','流程引擎','初始化可配置审批、版本及动作记录；新流程默认仅管理员可发起','workflow-design','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
