-- A durable revision revokes Redis sessions even if an account is disabled and re-enabled
-- between requests. Password values are never copied into session metadata or audit.
ALTER TABLE app_user ADD COLUMN auth_version bigint NOT NULL DEFAULT 1;
CREATE FUNCTION app_user_auth_revision() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.password_hash IS DISTINCT FROM OLD.password_hash OR NEW.enabled IS DISTINCT FROM OLD.enabled THEN
   NEW.auth_version := OLD.auth_version + 1;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER app_user_auth_revision BEFORE UPDATE ON app_user
 FOR EACH ROW EXECUTE FUNCTION app_user_auth_revision();
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source,details)
 VALUES ('system:migration','session:migrate','redis','config','身份认证','切换 Redis 会话并启用凭据变更撤销机制','session','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system','{"migration":"V3","oldJdbcSessions":"retained-unused"}');
