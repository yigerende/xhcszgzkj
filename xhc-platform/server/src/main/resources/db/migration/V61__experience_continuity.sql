-- UI preferences hold navigation settings only; workflow drafts refer to the original record.
CREATE TABLE user_experience_preference (
 actor varchar(64) NOT NULL REFERENCES app_user(username),
 preference_key varchar(160) NOT NULL,
 value jsonb NOT NULL DEFAULT '{}',version integer NOT NULL DEFAULT 1,
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(actor,preference_key)
);
CREATE TABLE workflow_form_draft (
 record_id uuid PRIMARY KEY REFERENCES model_record(id),
 workflow_id varchar(40) NOT NULL,
 workflow_version integer NOT NULL,workflow_revision integer NOT NULL DEFAULT 0,
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(workflow_id,workflow_version) REFERENCES workflow_release(workflow_id,version)
);
CREATE INDEX workflow_form_draft_recent ON workflow_form_draft(updated_at DESC,record_id);
