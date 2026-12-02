ALTER TABLE workflow_decision ADD COLUMN engine_task_id varchar(64);
CREATE INDEX workflow_decision_engine_task_idx ON workflow_decision(engine_task_id);
COMMENT ON COLUMN workflow_decision.engine_task_id IS 'Actual Flowable task for per-rule submissions; task_id remains the immutable unique submission key';
