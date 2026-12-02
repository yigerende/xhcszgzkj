-- Monitoring is an explicit per-workflow grant, independent from applicant/approver access.
INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES
 ('flows:monitor','流程监控 · 查看','FUNCTION',NULL,'查看获授权流程的运行元数据，不自动授予业务表单或审批意见权限'),
 ('flows:intervene','流程监控 · 干预','FUNCTION','flows:monitor','催办、调整办理人、暂停恢复、退回、终止；还需每流程干预授权');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES
 ('flows:monitor','ROLE','ADMIN'),('flows:intervene','ROLE','ADMIN');
INSERT INTO access_resource(id,name,kind,parent_id,description)
 SELECT 'flow:'||id||':monitor',left(name,70)||' · 监控','FUNCTION','flows:monitor','监控本流程所有实例的运行信息；表单仍按当前台账和字段权限' FROM workflow_design;
INSERT INTO access_resource(id,name,kind,parent_id,description)
 SELECT 'flow:'||id||':intervene',left(name,70)||' · 干预','FUNCTION','flow:'||id||':monitor','管理本流程实例；还需流程监控全局干预功能权限' FROM workflow_design;
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id LIKE 'flow:%:monitor' OR id LIKE 'flow:%:intervene';
ALTER TABLE workflow_run ADD COLUMN paused_at timestamptz;
ALTER TABLE workflow_run ADD CONSTRAINT workflow_pause_state CHECK(paused_at IS NULL OR status='PENDING');
ALTER TABLE workflow_run DROP CONSTRAINT workflow_run_status_check;
ALTER TABLE workflow_run ADD CONSTRAINT workflow_run_status_check CHECK(status IN ('PENDING','RETURNED','APPROVED','REJECTED','WITHDRAWN','TERMINATED'));
ALTER TABLE model_record DROP CONSTRAINT model_record_approval_status_check;
ALTER TABLE model_record ADD CONSTRAINT model_record_approval_status_check CHECK(approval_status IN ('DRAFT','PENDING','RETURNED','APPROVED','REJECTED','WITHDRAWN','TERMINATED'));
CREATE TABLE workflow_intervention (
 id uuid PRIMARY KEY, run_id uuid NOT NULL REFERENCES workflow_run(id), actor varchar(64) NOT NULL REFERENCES app_user(username),
 request_id uuid NOT NULL, fingerprint varchar(64) NOT NULL, action varchar(20) NOT NULL,
 task_id varchar(64), reason varchar(300) NOT NULL,
 before_state jsonb NOT NULL, after_state jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(actor,request_id), CHECK(action IN ('URGE','REASSIGN','PAUSE','RESUME','RETURN','TERMINATE','JUMP'))
);
CREATE INDEX workflow_intervention_run_idx ON workflow_intervention(run_id,created_at DESC,id);
CREATE INDEX workflow_run_monitor_idx ON workflow_run(workflow_id,created_at DESC,id);
CREATE INDEX workflow_run_active_monitor_idx ON workflow_run(status,created_at DESC) WHERE status IN ('PENDING','RETURNED');
INSERT INTO notification_rule(event,name) VALUES ('FLOW_INTERVENTION','流程监控处理通知');

CREATE FUNCTION protect_workflow_intervention() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Workflow intervention records are append-only'; END $$;
CREATE TRIGGER workflow_intervention_immutable BEFORE UPDATE OR DELETE ON workflow_intervention FOR EACH ROW EXECUTE FUNCTION protect_workflow_intervention();
CREATE TRIGGER workflow_intervention_no_truncate BEFORE TRUNCATE ON workflow_intervention FOR EACH STATEMENT EXECUTE FUNCTION protect_workflow_intervention();
