-- Dedicated document lifecycle; file bytes reuse the existing authenticated storage.
ALTER TABLE engine_category DROP CONSTRAINT engine_category_kind_check;
ALTER TABLE engine_category ADD CONSTRAINT engine_category_kind_check CHECK(kind IN ('models','flows','portals','documents'));
ALTER TABLE business_file ADD COLUMN purpose varchar(20) NOT NULL DEFAULT 'BUSINESS' CHECK(purpose IN ('BUSINESS','DOCUMENT'));
CREATE TABLE enterprise_document (
 id uuid PRIMARY KEY, category_id uuid NOT NULL,category_kind varchar(10) NOT NULL DEFAULT 'documents' CHECK(category_kind='documents'),
 owner varchar(64) NOT NULL REFERENCES app_user(username),version int NOT NULL DEFAULT 1,current_revision int NOT NULL DEFAULT 1,published_revision int,
 audience jsonb NOT NULL,editors jsonb NOT NULL,downloaders jsonb NOT NULL,
 archived boolean NOT NULL DEFAULT false,created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
 request_id uuid NOT NULL,fingerprint varchar(64) NOT NULL,UNIQUE(owner,request_id),
 FOREIGN KEY(category_kind,category_id) REFERENCES engine_category(kind,id)
);
CREATE TABLE document_revision (
 document_id uuid NOT NULL REFERENCES enterprise_document(id),revision int NOT NULL,title varchar(150) NOT NULL,description varchar(2000) NOT NULL DEFAULT '',
 tags jsonb NOT NULL DEFAULT '[]',file_id uuid NOT NULL REFERENCES business_file(id),note varchar(300) NOT NULL DEFAULT '',
 actor varchar(64) NOT NULL REFERENCES app_user(username),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(document_id,revision)
);
ALTER TABLE enterprise_document ADD CONSTRAINT document_current_revision_fk FOREIGN KEY(id,current_revision) REFERENCES document_revision(document_id,revision) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE enterprise_document ADD CONSTRAINT document_published_revision_fk FOREIGN KEY(id,published_revision) REFERENCES document_revision(document_id,revision) DEFERRABLE INITIALLY DEFERRED;
CREATE TRIGGER document_revision_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON document_revision FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE document_publication(document_id uuid NOT NULL,revision int NOT NULL,actor varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(document_id,revision),FOREIGN KEY(document_id,revision) REFERENCES document_revision(document_id,revision));
CREATE TRIGGER document_publication_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON document_publication FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE document_favorite(document_id uuid NOT NULL REFERENCES enterprise_document(id),username varchar(64) NOT NULL REFERENCES app_user(username),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(document_id,username));
CREATE TABLE document_link(id uuid PRIMARY KEY,document_id uuid NOT NULL REFERENCES enterprise_document(id),kind varchar(10) NOT NULL CHECK(kind IN ('RECORD','FLOW')),target_id uuid NOT NULL,created_by varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),deleted_at timestamptz);
CREATE UNIQUE INDEX document_link_active ON document_link(document_id,kind,target_id) WHERE deleted_at IS NULL;
CREATE INDEX document_category_order ON enterprise_document(category_id,updated_at DESC,id);
CREATE INDEX document_owner_order ON enterprise_document(owner,updated_at DESC,id);
CREATE INDEX document_revision_file ON document_revision(file_id);
CREATE TABLE document_event(id bigserial PRIMARY KEY,document_id uuid NOT NULL REFERENCES enterprise_document(id),revision int,action varchar(40) NOT NULL,actor varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX document_event_order ON document_event(document_id,id DESC);
CREATE TRIGGER document_event_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON document_event FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();

-- Plans invoke existing pinned CONNECTOR actions. No second external dispatcher.
CREATE TABLE integration_sync_plan (
 id uuid PRIMARY KEY,name varchar(100) NOT NULL,action_id varchar(40) NOT NULL,action_version int NOT NULL,
 actor varchar(64) NOT NULL REFERENCES app_user(username),interval_minutes int NOT NULL CHECK(interval_minutes BETWEEN 1 AND 10080),
 batch_size int NOT NULL DEFAULT 50 CHECK(batch_size BETWEEN 1 AND 100),enabled boolean NOT NULL DEFAULT false,version int NOT NULL DEFAULT 1,
 next_run_at timestamptz NOT NULL DEFAULT now(),last_code varchar(50),created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(action_id,action_version) REFERENCES business_action_release(action_id,version)
);
CREATE TABLE integration_sync_run (
 id uuid PRIMARY KEY,plan_id uuid NOT NULL REFERENCES integration_sync_plan(id),plan_version int NOT NULL,actor varchar(64) NOT NULL,
 status varchar(20) NOT NULL CHECK(status IN ('QUEUED','SKIPPED','BLOCKED','FAILED')),queued int NOT NULL DEFAULT 0,skipped int NOT NULL DEFAULT 0,
 code varchar(60),request_id uuid NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),UNIQUE(plan_id,request_id)
);
CREATE TABLE integration_sync_item (
 plan_id uuid NOT NULL REFERENCES integration_sync_plan(id),action_id varchar(40) NOT NULL,action_version int NOT NULL,
 record_id uuid NOT NULL REFERENCES model_record(id),record_version int NOT NULL,run_id uuid NOT NULL REFERENCES integration_sync_run(id),job_id uuid REFERENCES integration_job(id),
 outcome varchar(20) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(plan_id,action_id,action_version,record_id,record_version)
);
CREATE INDEX sync_plan_due ON integration_sync_plan(next_run_at,id) WHERE enabled;
CREATE INDEX sync_run_history ON integration_sync_run(plan_id,created_at DESC,id);
CREATE INDEX sync_item_job ON integration_sync_item(job_id);
CREATE TABLE integration_job_attempt(id bigserial PRIMARY KEY,job_id uuid NOT NULL REFERENCES integration_job(id),phase varchar(20) NOT NULL,status varchar(30) NOT NULL,code varchar(80),http_status int,created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX job_attempt_history ON integration_job_attempt(job_id,id DESC);
CREATE TRIGGER job_attempt_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON integration_job_attempt FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();

INSERT INTO access_resource(id,name,kind,parent_id,path,icon,sort_order,page_key) VALUES
 ('menu:home:documents','文档中心','SIDE_MENU','menu:home','/documents','file',50,'documents');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('menu:home:documents','ALL','*');
INSERT INTO access_resource(id,name,kind,page_key) VALUES
 ('documents:read','查看授权文档','FUNCTION','documents'),('documents:write','创建与编辑授权文档','FUNCTION','documents'),
 ('documents:download','下载授权文档原件','FUNCTION','documents'),('documents:publish','发布与撤下授权文档','FUNCTION','documents'),
 ('documents:share','调整文档范围','FUNCTION','documents'),('documents:manage','文档分类与管理入口','FUNCTION',NULL),
 ('sync:read','查看同步计划与运行记录','FUNCTION',NULL),('sync:write','维护同步计划','FUNCTION',NULL),('sync:operate','执行同步计划','FUNCTION',NULL);
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id LIKE 'documents:%' OR id LIKE 'sync:%';
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','EMPLOYEE' FROM access_resource WHERE id IN ('documents:read','documents:write','documents:download');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','documents:initialize','documents-v32','config','文档与集成','登记文档生命周期、分类和受控同步计划；不连接外部生产系统','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
