CREATE TABLE workflow_subflow (
 id uuid PRIMARY KEY,
 parent_run_id uuid NOT NULL REFERENCES workflow_run(id),
 child_record_id uuid NOT NULL UNIQUE REFERENCES model_record(id),
 child_run_id uuid UNIQUE REFERENCES workflow_run(id),
 action_id varchar(40) NOT NULL REFERENCES business_action(id),
 action_version integer NOT NULL,
 node_id varchar(30) NOT NULL,
 phase varchar(16) NOT NULL,
 actor varchar(100) NOT NULL REFERENCES app_user(username),
 parent_view boolean NOT NULL DEFAULT false,
 child_view boolean NOT NULL DEFAULT false,
 sibling_view boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX workflow_subflow_parent_idx ON workflow_subflow(parent_run_id,created_at,id);
COMMENT ON TABLE workflow_subflow IS 'Independent child workflow launches; link visibility never grants record or workflow permissions';
