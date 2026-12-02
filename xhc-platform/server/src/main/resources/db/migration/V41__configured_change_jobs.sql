CREATE TABLE configured_change_job (
 id uuid PRIMARY KEY,
 execution_id uuid NOT NULL UNIQUE REFERENCES business_action_execution(id),
 record_id uuid NOT NULL REFERENCES model_record(id),
 action_id varchar(40) NOT NULL,
 action_version integer NOT NULL,
 actor varchar(64) NOT NULL REFERENCES app_user(username),
 target_id uuid NOT NULL REFERENCES model_record(id),
 target_version integer NOT NULL,
 source_data jsonb NOT NULL,
 directory_version integer,
 available_on date NOT NULL,
 status varchar(20) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','SUCCESS','BLOCKED','FAILED','CANCELLED')),
 attempts integer NOT NULL DEFAULT 0,
 last_code varchar(200),
 created_at timestamptz NOT NULL DEFAULT now(),
 finished_at timestamptz
);
CREATE INDEX configured_change_due ON configured_change_job(available_on,created_at) WHERE status='PENDING';
CREATE INDEX configured_change_record ON configured_change_job(record_id,created_at DESC);
