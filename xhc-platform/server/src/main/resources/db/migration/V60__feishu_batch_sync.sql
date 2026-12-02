CREATE TABLE feishu_sync_policy (
 id boolean PRIMARY KEY DEFAULT true CHECK(id), version integer NOT NULL DEFAULT 1,
 source_root varchar(64) REFERENCES org_unit(id), target_root varchar(100) NOT NULL DEFAULT '0',
 include_users boolean NOT NULL DEFAULT true, create_missing boolean NOT NULL DEFAULT true,
 auto_changes boolean NOT NULL DEFAULT true, updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO feishu_sync_policy(id) VALUES(true);
CREATE TABLE feishu_sync_batch (
 id uuid PRIMARY KEY, created_by varchar(64) NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 policy_version integer NOT NULL, settings_version integer NOT NULL, app_id uuid REFERENCES feishu_application(id), app_version integer,
 source_hash varchar(64) NOT NULL, status varchar(20) NOT NULL DEFAULT 'PREVIEW' CHECK(status IN ('PREVIEW','QUEUED')),
 executed_at timestamptz, item_count integer NOT NULL, plan jsonb NOT NULL
);
ALTER TABLE feishu_identity_mapping ADD COLUMN parent_external_id varchar(100);
ALTER TABLE feishu_sync_job ADD COLUMN batch_id uuid REFERENCES feishu_sync_batch(id);
ALTER TABLE feishu_sync_job ADD COLUMN depends_on uuid REFERENCES feishu_sync_job(id);
ALTER TABLE feishu_sync_job ADD COLUMN expected_source_hash varchar(64);
ALTER TABLE feishu_sync_job ADD COLUMN expected_mapping_version integer;
CREATE INDEX feishu_sync_batch_items ON feishu_sync_job(batch_id,created_at);
CREATE OR REPLACE FUNCTION enqueue_feishu_directory() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE local_key text; object_kind text;
BEGIN
 IF TG_TABLE_NAME='org_unit' THEN local_key=NEW.id;object_kind='DEPARTMENT';
 ELSE local_key=NEW.username;object_kind='USER'; END IF;
 INSERT INTO feishu_sync_job(id,mapping_id,app_id,created_by)
 SELECT gen_random_uuid(),m.id,s.directory_app_id,'system:directory-change'
 FROM feishu_settings s JOIN feishu_application a ON a.id=s.directory_app_id
 JOIN feishu_identity_mapping m ON m.tenant_key=a.tenant_key AND m.kind=object_kind AND m.local_id=local_key
 JOIN feishu_sync_policy p ON p.id
 WHERE s.sync_enabled AND p.auto_changes AND a.enabled AND a.deleted_at IS NULL AND m.managed AND m.enabled
 ON CONFLICT(mapping_id) WHERE status IN ('PENDING','RUNNING','RETRY') DO NOTHING;
 RETURN NEW;
END $$;
