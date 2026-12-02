ALTER TABLE document_office_session ADD COLUMN service_url varchar(300);
ALTER TABLE document_office_session ADD COLUMN service_secret_cipher text;
ALTER TABLE document_office_session ADD COLUMN checked_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE document_office_session ADD COLUMN disconnected_at timestamptz;
UPDATE document_office_session SET service_url=c.internal_url,service_secret_cipher=c.secret_cipher FROM document_office_config c WHERE c.id=1;
CREATE INDEX document_office_watch ON document_office_session(checked_at) WHERE disconnected_at IS NULL;
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','documents:session-revocation','documents-v36','config','文档中心','登记在线 Office 会话授权复查与服务端断开记录','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
