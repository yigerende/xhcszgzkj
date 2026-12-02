CREATE TABLE model_view_navigation (
    model_id varchar(40) PRIMARY KEY REFERENCES business_model(id),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    configuration jsonb NOT NULL CHECK (jsonb_typeof(configuration) = 'object'),
    updated_by varchar(100) NOT NULL REFERENCES app_user(username),
    updated_at timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE model_view_navigation IS 'Model-owned view tabs; navigation revisions do not change pinned business form releases';
