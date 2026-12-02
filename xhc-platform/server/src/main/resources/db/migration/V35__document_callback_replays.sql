ALTER TABLE business_file ADD COLUMN origin varchar(12) NOT NULL DEFAULT 'UPLOAD' CHECK(origin IN ('UPLOAD','EDITOR'));
UPDATE business_file SET origin='EDITOR' WHERE media_type='native';
CREATE TABLE document_office_callback (
 session_id uuid NOT NULL REFERENCES document_office_session(id),fingerprint varchar(64) NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(session_id,fingerprint)
);
CREATE TRIGGER document_office_callback_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON document_office_callback FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','documents:callback-replays','documents-v35','config','文档中心','区分编辑快照与主动上传配额，登记 Office 回调幂等确认','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
