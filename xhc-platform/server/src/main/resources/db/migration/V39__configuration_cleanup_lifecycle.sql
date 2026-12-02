-- Deleted definitions retain immutable releases, business references and audit evidence.
ALTER TABLE business_model ADD COLUMN deleted_at timestamptz;
ALTER TABLE workflow_design ADD COLUMN deleted_at timestamptz;
ALTER TABLE workflow_run ADD COLUMN deleted_at timestamptz;
ALTER TABLE business_request ADD COLUMN deleted_at timestamptz;
ALTER TABLE workflow_run ADD CONSTRAINT deleted_run_is_finished
 CHECK (deleted_at IS NULL OR status NOT IN ('PENDING','RETURNED'));
ALTER TABLE business_request ADD CONSTRAINT deleted_request_is_finished
 CHECK (deleted_at IS NULL OR status <> 'PENDING');
CREATE INDEX business_model_live_directory ON business_model(category_id,updated_at DESC,id) WHERE deleted_at IS NULL;
CREATE INDEX workflow_design_live_directory ON workflow_design(category_id,updated_at DESC,id) WHERE deleted_at IS NULL;
