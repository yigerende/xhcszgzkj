-- Existing approval runs keep their original forms; new submissions retain the
-- exact source revision independently of later CRM edits and configurable display.
ALTER TABLE crm_approval ADD COLUMN source_snapshot jsonb;
ALTER TABLE crm_approval ADD COLUMN source_fingerprint varchar(64);
CREATE FUNCTION protect_crm_source_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.source_snapshot IS DISTINCT FROM OLD.source_snapshot
    OR NEW.source_fingerprint IS DISTINCT FROM OLD.source_fingerprint
    OR NEW.record_id IS DISTINCT FROM OLD.record_id
    OR NEW.record_version IS DISTINCT FROM OLD.record_version
    OR NEW.model_record_id IS DISTINCT FROM OLD.model_record_id
    OR NEW.applicant IS DISTINCT FROM OLD.applicant THEN
  RAISE EXCEPTION 'CRM source approval snapshot is immutable';
 END IF;
 RETURN NEW;
END; $$;
CREATE TRIGGER crm_source_snapshot_immutable BEFORE UPDATE ON crm_approval
 FOR EACH ROW EXECUTE FUNCTION protect_crm_source_snapshot();
UPDATE crm_config SET data=data || '{"snapshotMappings":{}}'::jsonb,
 version=version+1,updated_by=COALESCE(updated_by,'admin'),updated_at=now() WHERE key='trade';
INSERT INTO crm_config_revision(key,version,data,actor)
 SELECT key,version,data,updated_by FROM crm_config WHERE key='trade';
