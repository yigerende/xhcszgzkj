CREATE TABLE model_ledger_configuration (
    model_id varchar(40) PRIMARY KEY REFERENCES business_model(id),
    version integer NOT NULL CHECK (version > 0),
    model_version integer NOT NULL,
    configuration jsonb NOT NULL CHECK (jsonb_typeof(configuration) = 'object'),
    updated_by varchar(100) NOT NULL REFERENCES app_user(username),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (model_id, model_version) REFERENCES model_release(model_id, version)
);
CREATE TABLE model_ledger_revision (
    model_id varchar(40) NOT NULL REFERENCES business_model(id),
    version integer NOT NULL,
    model_version integer NOT NULL,
    configuration jsonb NOT NULL,
    published_by varchar(100) NOT NULL REFERENCES app_user(username),
    published_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(model_id, version),
    FOREIGN KEY (model_id, model_version) REFERENCES model_release(model_id, version)
);
COMMENT ON TABLE model_ledger_configuration IS 'Independent ledger display configuration referencing an immutable model release; no duplicated records or workflow definitions';
CREATE TABLE model_flow_entry (
    model_id varchar(40) PRIMARY KEY REFERENCES business_model(id),
    version integer NOT NULL CHECK(version>0),
    configuration jsonb NOT NULL,
    updated_by varchar(100) NOT NULL REFERENCES app_user(username),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE model_flow_entry_revision (
    model_id varchar(40) NOT NULL REFERENCES business_model(id),
    version integer NOT NULL CHECK(version>0),
    configuration jsonb NOT NULL,
    published_by varchar(100) NOT NULL REFERENCES app_user(username),
    published_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(model_id, version)
);
