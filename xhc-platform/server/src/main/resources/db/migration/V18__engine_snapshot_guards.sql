CREATE TRIGGER form_view_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON form_view_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TRIGGER form_extension_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON form_extension_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TRIGGER business_action_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON business_action_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TRIGGER integration_connector_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON integration_connector_release FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TRIGGER integration_job_resolution_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON integration_job_resolution FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TRIGGER workflow_participant_resolution_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_participant_resolution FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE INDEX integration_job_record_actor_idx ON integration_job(record_id,actor,created_at DESC);
CREATE INDEX form_extension_execution_actor_time_idx ON form_extension_execution(actor,created_at DESC);
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','engine:snapshot-guards','engine-v18','config','流程建模引擎','增加发布快照保护及执行查询索引','engine','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
