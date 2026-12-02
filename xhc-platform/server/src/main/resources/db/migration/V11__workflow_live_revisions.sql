CREATE TABLE workflow_release_revision (
 workflow_id varchar(40) NOT NULL, version integer NOT NULL, revision integer NOT NULL CHECK(revision>0),
 name varchar(100) NOT NULL, definition jsonb NOT NULL, process_definition_id varchar(100) NOT NULL UNIQUE,
 published_by varchar(64) NOT NULL REFERENCES app_user(username), published_at timestamptz NOT NULL DEFAULT now(),
 reason varchar(300) NOT NULL,
 PRIMARY KEY(workflow_id,version,revision), FOREIGN KEY(workflow_id,version) REFERENCES workflow_release(workflow_id,version)
);
CREATE TRIGGER workflow_revision_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_release_revision
 FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE VIEW workflow_snapshot AS
 SELECT workflow_id,version,0 AS revision,name,definition,process_definition_id,published_by,published_at,''::varchar AS reason FROM workflow_release
 UNION ALL SELECT workflow_id,version,revision,name,definition,process_definition_id,published_by,published_at,reason FROM workflow_release_revision;
CREATE VIEW workflow_current_release AS
 SELECT DISTINCT ON (workflow_id,version) * FROM workflow_snapshot ORDER BY workflow_id,version,revision DESC;
ALTER TABLE workflow_run ADD COLUMN workflow_revision integer NOT NULL DEFAULT 0 CHECK(workflow_revision>=0);
CREATE INDEX workflow_run_revision_idx ON workflow_run(workflow_id,workflow_version,status,id);
CREATE TABLE workflow_revision_application (
 id bigserial PRIMARY KEY, workflow_id varchar(40) NOT NULL, workflow_version integer NOT NULL, revision integer NOT NULL,
 run_id uuid NOT NULL REFERENCES workflow_run(id), previous_revision integer NOT NULL,
 node_id varchar(40) NOT NULL, actor varchar(64) NOT NULL REFERENCES app_user(username), created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(workflow_id,workflow_version,revision) REFERENCES workflow_release_revision(workflow_id,version,revision)
);
CREATE TRIGGER workflow_revision_application_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_revision_application
 FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
INSERT INTO access_resource(id,name,kind,sort_order) VALUES ('flows:revise','修订原版本并更新运行流程','FUNCTION',153);
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('flows:revise','ROLE','ADMIN');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','flow:revision-initialize','flows-v11','config','流程引擎','支持新版本发布和原版本受控修订；保留快照与迁移证据','workflow-design','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
