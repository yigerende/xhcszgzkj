-- Explicit audited source imports retain provenance and unresolved ownership without using a public pool.
ALTER TABLE crm_record ADD COLUMN owner_pending boolean NOT NULL DEFAULT false;
ALTER TABLE crm_record DROP CONSTRAINT crm_record_check;
ALTER TABLE crm_record ADD CONSTRAINT crm_record_ownership_check CHECK (
 (owner IS NOT NULL AND pool_id IS NULL AND NOT owner_pending)
 OR (kind='customers' AND owner IS NULL AND pool_id IS NOT NULL AND NOT owner_pending)
 OR (owner IS NULL AND owner_org IS NULL AND pool_id IS NULL AND owner_pending)
);
CREATE TABLE crm_source_import (
 source_system varchar(80) NOT NULL, kind varchar(30) NOT NULL, source_id varchar(100) NOT NULL,
 record_id uuid NOT NULL UNIQUE REFERENCES crm_record(id), fingerprint varchar(64) NOT NULL,
 source_owner_id varchar(100) NOT NULL, source_owner_name varchar(100) NOT NULL,
 source_values jsonb NOT NULL, imported_by varchar(64) NOT NULL REFERENCES app_user(username),
 imported_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(source_system,kind,source_id)
);
CREATE TRIGGER crm_source_import_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON crm_source_import
FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
