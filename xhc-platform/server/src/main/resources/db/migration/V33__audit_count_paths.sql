-- Narrow covering paths for exact, snapshot-bounded audit counts. No permission cache or sampling.
CREATE INDEX audit_event_visible_count_idx ON audit_event(created_at,id) INCLUDE(outcome)
 WHERE stage IN ('BUSINESS','RESULT','CLIENT','LEGACY','SYSTEM') OR (stage='RESPONSE' AND outcome<>'SUCCESS');
CREATE INDEX audit_event_attempt_count_idx ON audit_event(created_at,id) INCLUDE(request_id,outcome)
 WHERE stage='ATTEMPT';
CREATE INDEX audit_event_completion_boundary_idx ON audit_event(id) INCLUDE(request_id)
 WHERE stage<>'ATTEMPT';
-- Append-only ingestion still needs visibility-map maintenance for index-only reads.
ALTER TABLE audit_event SET (autovacuum_vacuum_insert_scale_factor=0.02,autovacuum_analyze_scale_factor=0.02);
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source,details,changes)
 VALUES('system:migration','audit:index-upgrade','V33','config','审计中心','增加精确审计计数索引','migration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system','{"sampling":false,"permissionCache":false}'::jsonb,'[]'::jsonb);
