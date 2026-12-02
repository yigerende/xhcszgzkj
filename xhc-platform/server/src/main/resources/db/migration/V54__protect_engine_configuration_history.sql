-- V53 is already applied. Protect the independent configuration histories append-only.
CREATE TRIGGER model_ledger_revision_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON model_ledger_revision
FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();

CREATE TRIGGER model_flow_entry_revision_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON model_flow_entry_revision
FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
