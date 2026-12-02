-- Submission signatures are business evidence, not approval decisions.
ALTER TABLE workflow_decision DROP CONSTRAINT workflow_decision_decision_check;
ALTER TABLE workflow_decision ADD CONSTRAINT workflow_decision_decision_check
 CHECK(decision IN ('SUBMIT','APPROVE','RETURN','RESUBMIT','REJECT'));
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','flow:opinion-upgrade','flows-v21','config','流程引擎','增加申请签字意见记录类型，保留已有审批历史','workflow-design','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
