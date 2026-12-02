CREATE TABLE system_address_settings (
 id boolean PRIMARY KEY DEFAULT true CHECK(id), version integer NOT NULL DEFAULT 1,
 api_url varchar(500) NOT NULL DEFAULT '', pc_url varchar(500) NOT NULL DEFAULT '', mobile_url varchar(500) NOT NULL DEFAULT '',
 admin_url varchar(500) NOT NULL DEFAULT '', agent_pc_url varchar(500) NOT NULL DEFAULT '', agent_mobile_url varchar(500) NOT NULL DEFAULT '',
 updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO system_address_settings(id) VALUES(true);
CREATE TABLE mobile_application (
 id varchar(64) PRIMARY KEY, name varchar(80) NOT NULL, description varchar(300) NOT NULL DEFAULT '', icon varchar(40) NOT NULL DEFAULT 'grid',
 menu_id varchar(100) NOT NULL REFERENCES access_resource(id), portal_id uuid REFERENCES portal_template(id),
 mode varchar(20) NOT NULL CHECK(mode IN ('WORKBENCH','DIRECT')), target_menu_id varchar(100) REFERENCES access_resource(id),
 enabled boolean NOT NULL DEFAULT true, sort_order integer NOT NULL DEFAULT 100, version integer NOT NULL DEFAULT 1,
 deleted_at timestamptz, updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(mode<>'DIRECT' OR target_menu_id IS NOT NULL)
);
CREATE UNIQUE INDEX mobile_application_menu ON mobile_application(menu_id) WHERE deleted_at IS NULL;
CREATE TABLE feishu_application (
 id uuid PRIMARY KEY, name varchar(80) NOT NULL, app_id varchar(100) NOT NULL DEFAULT '', secret_cipher text,
 tenant_key varchar(100) NOT NULL DEFAULT '', mobile_application_id varchar(64) REFERENCES mobile_application(id),
 description varchar(300) NOT NULL DEFAULT '', enabled boolean NOT NULL DEFAULT false, sso_enabled boolean NOT NULL DEFAULT false,
 version integer NOT NULL DEFAULT 1, deleted_at timestamptz, updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX feishu_application_client ON feishu_application(app_id) WHERE app_id<>'' AND deleted_at IS NULL;
CREATE TABLE feishu_settings (
 id boolean PRIMARY KEY DEFAULT true CHECK(id), version integer NOT NULL DEFAULT 1,
 directory_app_id uuid REFERENCES feishu_application(id), login_app_id uuid REFERENCES feishu_application(id),
 sync_enabled boolean NOT NULL DEFAULT false, login_enabled boolean NOT NULL DEFAULT false,
 updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO feishu_settings(id) VALUES(true);
CREATE TABLE feishu_identity_mapping (
 id uuid PRIMARY KEY, tenant_key varchar(100) NOT NULL, kind varchar(16) NOT NULL CHECK(kind IN ('DEPARTMENT','USER')),
 local_id varchar(64) NOT NULL, external_id varchar(100) NOT NULL, managed boolean NOT NULL DEFAULT false,
 create_remote boolean NOT NULL DEFAULT false, confirmed boolean NOT NULL DEFAULT false,
 version integer NOT NULL DEFAULT 1, enabled boolean NOT NULL DEFAULT true,
 last_synced_at timestamptz, last_hash varchar(64), last_error varchar(100), updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(tenant_key,kind,local_id), UNIQUE(tenant_key,kind,external_id)
);
CREATE TABLE feishu_sync_job (
 id uuid PRIMARY KEY, mapping_id uuid NOT NULL REFERENCES feishu_identity_mapping(id), app_id uuid NOT NULL REFERENCES feishu_application(id),
 status varchar(20) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','RUNNING','RETRY','SUCCESS','BLOCKED','UNKNOWN','CANCELLED')),
 attempts integer NOT NULL DEFAULT 0, next_attempt_at timestamptz NOT NULL DEFAULT now(), lease_until timestamptz,
 error_code varchar(100), source_hash varchar(64), created_by varchar(64), created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz
);
CREATE UNIQUE INDEX feishu_sync_pending ON feishu_sync_job(mapping_id) WHERE status IN ('PENDING','RUNNING','RETRY');
CREATE INDEX feishu_sync_ready ON feishu_sync_job(status,next_attempt_at);
CREATE TABLE feishu_message_rule (
 id uuid PRIMARY KEY, name varchar(80) NOT NULL, event varchar(30) NOT NULL REFERENCES notification_rule(event), app_id uuid NOT NULL REFERENCES feishu_application(id),
 enabled boolean NOT NULL DEFAULT false, version integer NOT NULL DEFAULT 1, deleted_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(event,app_id)
);
CREATE TABLE feishu_delivery (
 id uuid PRIMARY KEY, notification_id uuid NOT NULL REFERENCES notification_job(id), rule_id uuid NOT NULL REFERENCES feishu_message_rule(id),
 status varchar(20) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','RUNNING','RETRY','ACCEPTED','SKIPPED','FAILED','UNKNOWN')),
 attempts integer NOT NULL DEFAULT 0, next_attempt_at timestamptz NOT NULL DEFAULT now(), lease_until timestamptz,
 error_code varchar(100), remote_message_id varchar(100), created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
 UNIQUE(notification_id,rule_id)
);
CREATE INDEX feishu_delivery_ready ON feishu_delivery(status,next_attempt_at);
-- Outbound work is recorded in the same transaction as authoritative directory/inbox changes.
CREATE FUNCTION enqueue_feishu_directory() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE local_key text; object_kind text;
BEGIN
 IF TG_TABLE_NAME='org_unit' THEN local_key=NEW.id;object_kind='DEPARTMENT';
 ELSE local_key=NEW.username;object_kind='USER'; END IF;
 INSERT INTO feishu_sync_job(id,mapping_id,app_id,created_by)
 SELECT gen_random_uuid(),m.id,s.directory_app_id,'system:directory-change'
 FROM feishu_settings s JOIN feishu_application a ON a.id=s.directory_app_id
 JOIN feishu_identity_mapping m ON m.tenant_key=a.tenant_key AND m.kind=object_kind AND m.local_id=local_key
 WHERE s.sync_enabled AND a.enabled AND a.deleted_at IS NULL AND m.managed AND m.enabled
 ON CONFLICT(mapping_id) WHERE status IN ('PENDING','RUNNING','RETRY') DO NOTHING;
 RETURN NEW;
END $$;
CREATE TRIGGER feishu_org_outbox AFTER INSERT OR UPDATE OF name,parent_id,enabled,deleted_at ON org_unit FOR EACH ROW EXECUTE FUNCTION enqueue_feishu_directory();
CREATE TRIGGER feishu_user_outbox AFTER INSERT OR UPDATE OF display_name,org_id,enabled,deleted_at,work_contact ON app_user FOR EACH ROW EXECUTE FUNCTION enqueue_feishu_directory();
CREATE FUNCTION enqueue_feishu_message() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 INSERT INTO feishu_delivery(id,notification_id,rule_id)
 SELECT gen_random_uuid(),NEW.id,r.id FROM notification_job n JOIN feishu_message_rule r ON r.event=n.event
 JOIN feishu_application a ON a.id=r.app_id
 WHERE n.id=NEW.id AND r.enabled AND r.deleted_at IS NULL AND a.enabled AND a.deleted_at IS NULL
 ON CONFLICT(notification_id,rule_id) DO NOTHING;
 RETURN NEW;
END $$;
CREATE TRIGGER feishu_message_outbox AFTER INSERT ON inbox_message FOR EACH ROW EXECUTE FUNCTION enqueue_feishu_message();
INSERT INTO access_resource(id,name,kind,sort_order) VALUES
 ('applications:manage','管理移动应用与工作台','FUNCTION',240),('addresses:write','维护系统访问地址','FUNCTION',241),
 ('feishu:read','查看飞书集成','FUNCTION',242),('feishu:write','配置飞书应用与身份关联','FUNCTION',243),('feishu:sync','执行飞书组织同步','FUNCTION',244);
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource
 WHERE id IN ('applications:manage','addresses:write','feishu:read','feishu:write','feishu:sync');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','integration:upgrade','integration-v59','config','应用与集成','增加可配置移动工作台、集中地址与飞书集成；凭据和地址默认留空','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
