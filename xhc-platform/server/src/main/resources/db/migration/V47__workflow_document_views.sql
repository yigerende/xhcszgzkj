-- Receipt of an authenticated workflow document being displayed, not approval or proof of reading.
CREATE TABLE workflow_document_view (
 run_id uuid NOT NULL REFERENCES workflow_run(id),
 task_id varchar(255) NOT NULL,
 viewer varchar(64) NOT NULL REFERENCES app_user(username),
 first_viewed_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(run_id,task_id,viewer)
);
