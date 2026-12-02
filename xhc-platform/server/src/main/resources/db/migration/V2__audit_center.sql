ALTER TABLE audit_event
 ADD COLUMN category varchar(32) NOT NULL DEFAULT 'legacy',
 ADD COLUMN module varchar(64) NOT NULL DEFAULT '旧版记录',
 ADD COLUMN summary varchar(160) NOT NULL DEFAULT '旧版操作记录',
 ADD COLUMN object_type varchar(40) NOT NULL DEFAULT 'legacy',
 ADD COLUMN object_name varchar(160),
 ADD COLUMN stage varchar(24) NOT NULL DEFAULT 'LEGACY',
 ADD COLUMN outcome varchar(24) NOT NULL DEFAULT 'UNKNOWN',
 ADD COLUMN trust varchar(32) NOT NULL DEFAULT 'legacy_partial',
 ADD COLUMN actor_type varchar(24) NOT NULL DEFAULT 'UNKNOWN',
 ADD COLUMN actor_name varchar(100),
 ADD COLUMN org_id varchar(64),
 ADD COLUMN org_name varchar(100),
 ADD COLUMN roles jsonb NOT NULL DEFAULT '[]',
 ADD COLUMN source varchar(24) NOT NULL DEFAULT 'unknown',
 ADD COLUMN ip varchar(64),
 ADD COLUMN device varchar(80),
 ADD COLUMN request_id uuid,
 ADD COLUMN parent_id bigint,
 ADD COLUMN reason_code varchar(64),
 ADD COLUMN http_status integer,
 ADD COLUMN duration_ms bigint,
 ADD COLUMN details jsonb NOT NULL DEFAULT '{}',
 ADD COLUMN changes jsonb NOT NULL DEFAULT '[]';

UPDATE audit_event SET
 category=CASE WHEN action LIKE 'workflow:%' THEN 'business' ELSE 'config' END,
 module=CASE WHEN action LIKE 'workflow:%' THEN '流程中心' WHEN action='form:save' THEN '表单设计' WHEN action='org:create' THEN '组织人员' ELSE '旧版记录' END,
 object_type=CASE WHEN action LIKE 'workflow:%' THEN 'request' WHEN action='form:save' THEN 'form' WHEN action='org:create' THEN 'org' ELSE 'legacy' END,
 summary=CASE action WHEN 'workflow:start' THEN '提交业务申请' WHEN 'workflow:approved' THEN '通过申请审批' WHEN 'workflow:rejected' THEN '拒绝申请审批' WHEN 'form:save' THEN '保存表单草稿' WHEN 'org:create' THEN '新增组织部门' ELSE '旧版操作记录' END;

CREATE INDEX audit_event_time_idx ON audit_event(created_at DESC,id DESC);
CREATE INDEX audit_event_actor_time_idx ON audit_event(actor,created_at DESC,id DESC);
CREATE INDEX audit_event_object_idx ON audit_event(object_type,resource_id,id);
CREATE INDEX audit_event_request_idx ON audit_event(request_id,id);
CREATE INDEX audit_event_outcome_idx ON audit_event(outcome,created_at DESC,id DESC);

INSERT INTO role_permission(role_code,permission)
 SELECT code,p FROM app_role CROSS JOIN (VALUES ('audit:read'),('audit:detail')) permissions(p)
 WHERE code='ADMIN' ON CONFLICT DO NOTHING;
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source,details)
 VALUES ('system:migration','audit:initialize','ADMIN','config','审计中心','初始化管理员审计查询与详情权限','role','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system','{"permissions":["audit:read","audit:detail"],"migration":"V2"}');

-- Defence against accidental modification, not a guarantee against the database owner.
CREATE FUNCTION audit_reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Audit events are append-only' USING ERRCODE='42501'; END $$;
CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_event
 FOR EACH STATEMENT EXECUTE FUNCTION audit_reject_mutation();
