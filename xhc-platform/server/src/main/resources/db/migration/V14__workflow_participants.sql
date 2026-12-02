ALTER TABLE app_user ADD COLUMN manager_username varchar(64) REFERENCES app_user(username);
ALTER TABLE app_user ADD CONSTRAINT app_user_manager_not_self CHECK (manager_username IS DISTINCT FROM username);
ALTER TABLE org_unit ADD COLUMN leader_username varchar(64) REFERENCES app_user(username);
CREATE INDEX app_user_manager_idx ON app_user(manager_username) WHERE manager_username IS NOT NULL;
CREATE TABLE workflow_participant_resolution (
 id bigserial PRIMARY KEY,
 run_id uuid NOT NULL REFERENCES workflow_run(id),
 node_id varchar(30) NOT NULL,
 execution_id varchar(64) NOT NULL,
 participants jsonb NOT NULL,
 evidence jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX workflow_resolution_run_idx ON workflow_participant_resolution(run_id,id);
