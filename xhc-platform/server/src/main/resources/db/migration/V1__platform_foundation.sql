CREATE TABLE org_unit (
    id varchar(64) PRIMARY KEY,
    parent_id varchar(64) REFERENCES org_unit(id),
    name varchar(100) NOT NULL,
    sort_order integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app_user (
    username varchar(64) PRIMARY KEY,
    display_name varchar(100) NOT NULL,
    password_hash varchar(100) NOT NULL,
    org_id varchar(64) NOT NULL REFERENCES org_unit(id),
    enabled boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app_role (code varchar(32) PRIMARY KEY, name varchar(80) NOT NULL);
CREATE TABLE user_role (
    username varchar(64) REFERENCES app_user(username),
    role_code varchar(32) REFERENCES app_role(code),
    PRIMARY KEY(username,role_code)
);
CREATE TABLE role_permission (
    role_code varchar(32) REFERENCES app_role(code),
    permission varchar(100),
    PRIMARY KEY(role_code,permission)
);
CREATE TABLE form_definition (
    id varchar(64) PRIMARY KEY,
    name varchar(100) NOT NULL,
    rules jsonb NOT NULL,
    options jsonb NOT NULL DEFAULT '{}',
    version integer NOT NULL DEFAULT 1,
    updated_by varchar(64) NOT NULL REFERENCES app_user(username),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE business_request (
    id varchar(64) PRIMARY KEY,
    title varchar(160) NOT NULL,
    description varchar(2000) NOT NULL,
    applicant varchar(64) NOT NULL REFERENCES app_user(username),
    approver varchar(64) NOT NULL REFERENCES app_user(username),
    process_id varchar(64) UNIQUE,
    status varchar(32) NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED')),
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz
);
CREATE INDEX business_request_applicant_idx ON business_request(applicant,created_at DESC);
CREATE TABLE audit_event (
    id bigserial PRIMARY KEY,
    actor varchar(64) NOT NULL,
    action varchar(100) NOT NULL,
    resource_id varchar(100) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE spring_session (
    primary_id char(36) NOT NULL PRIMARY KEY,
    session_id char(36) NOT NULL,
    creation_time bigint NOT NULL,
    last_access_time bigint NOT NULL,
    max_inactive_interval integer NOT NULL,
    expiry_time bigint NOT NULL,
    principal_name varchar(100)
);
CREATE UNIQUE INDEX spring_session_ix1 ON spring_session(session_id);
CREATE INDEX spring_session_ix2 ON spring_session(expiry_time);
CREATE INDEX spring_session_ix3 ON spring_session(principal_name);
CREATE TABLE spring_session_attributes (
    session_primary_id char(36) NOT NULL REFERENCES spring_session(primary_id) ON DELETE CASCADE,
    attribute_name varchar(200) NOT NULL,
    attribute_bytes bytea NOT NULL,
    PRIMARY KEY(session_primary_id,attribute_name)
);
