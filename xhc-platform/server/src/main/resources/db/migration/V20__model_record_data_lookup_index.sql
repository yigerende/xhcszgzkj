-- Parameterized data links use JSONB containment for scalar values and reference IDs.
-- Partial index retains archive semantics; authorization scopes remain in every query.
CREATE INDEX model_record_data_lookup_idx ON model_record USING gin (data jsonb_path_ops) WHERE NOT archived;
