ALTER TABLE enterprise_document ADD COLUMN editor_kind varchar(12) NOT NULL DEFAULT 'FILE' CHECK(editor_kind IN ('FILE','NATIVE'));
CREATE TABLE document_native_state (
 document_id uuid PRIMARY KEY REFERENCES enterprise_document(id),epoch uuid NOT NULL,step_version int NOT NULL DEFAULT 0,
 content jsonb NOT NULL,updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE document_native_steps (
 document_id uuid NOT NULL REFERENCES enterprise_document(id),epoch uuid NOT NULL,from_version int NOT NULL,to_version int NOT NULL,
 steps jsonb NOT NULL,client_id varchar(80) NOT NULL,actor varchar(64) NOT NULL REFERENCES app_user(username),request_id uuid NOT NULL,
 fingerprint varchar(64) NOT NULL,revision int NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(document_id,epoch,from_version),UNIQUE(document_id,actor,request_id)
);
CREATE TRIGGER document_native_steps_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON document_native_steps FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE document_presence (
 document_id uuid NOT NULL REFERENCES enterprise_document(id),client_id varchar(80) NOT NULL,actor varchar(64) NOT NULL REFERENCES app_user(username),
 seen_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(document_id,client_id)
);
CREATE INDEX document_presence_recent ON document_presence(document_id,seen_at);
CREATE TABLE document_asset(document_id uuid NOT NULL REFERENCES enterprise_document(id),file_id uuid NOT NULL UNIQUE REFERENCES business_file(id),PRIMARY KEY(document_id,file_id));
CREATE TABLE document_comment (
 id uuid PRIMARY KEY,document_id uuid NOT NULL REFERENCES enterprise_document(id),revision int NOT NULL,actor varchar(64) NOT NULL REFERENCES app_user(username),
 body varchar(3000) NOT NULL,quote varchar(500) NOT NULL DEFAULT '',resolved boolean NOT NULL DEFAULT false,deleted boolean NOT NULL DEFAULT false,
 version int NOT NULL DEFAULT 1,request_id uuid NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),UNIQUE(document_id,actor,request_id),
 FOREIGN KEY(document_id,revision) REFERENCES document_revision(document_id,revision)
);
CREATE INDEX document_comment_order ON document_comment(document_id,created_at DESC,id);
CREATE TABLE document_office_config (
 id int PRIMARY KEY CHECK(id=1),version int NOT NULL DEFAULT 1,enabled boolean NOT NULL DEFAULT false,
 public_url varchar(300) NOT NULL DEFAULT '',internal_url varchar(300) NOT NULL DEFAULT '',callback_base varchar(300) NOT NULL DEFAULT '',secret_cipher text,
 updated_by varchar(64),updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO document_office_config(id) VALUES(1);
CREATE TABLE document_office_session (
 id uuid PRIMARY KEY,document_id uuid NOT NULL REFERENCES enterprise_document(id),editor_key varchar(100) NOT NULL UNIQUE,
 base_revision int NOT NULL,current_revision int NOT NULL,config_version int NOT NULL,closed boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now(),expires_at timestamptz NOT NULL DEFAULT now()+interval '8 hours'
);
CREATE UNIQUE INDEX document_office_open ON document_office_session(document_id) WHERE NOT closed;
CREATE TABLE document_office_member (
 token_hash varchar(64) PRIMARY KEY,session_id uuid NOT NULL REFERENCES document_office_session(id),actor varchar(64) NOT NULL REFERENCES app_user(username),
 auth_version bigint NOT NULL,can_edit boolean NOT NULL,created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX document_office_members ON document_office_member(session_id);
CREATE TABLE document_office_save (
 session_id uuid NOT NULL REFERENCES document_office_session(id),fingerprint varchar(64) NOT NULL,revision int NOT NULL,
 actor varchar(64) NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(session_id,fingerprint)
);
CREATE TRIGGER document_office_save_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON document_office_save FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
INSERT INTO access_resource(id,name,kind,page_key) VALUES ('documents:comment','评论授权文档','FUNCTION','documents'),('documents:configure','配置在线文档服务','FUNCTION',NULL);
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('documents:comment','ROLE','EMPLOYEE'),('documents:comment','ROLE','ADMIN'),('documents:configure','ROLE','ADMIN');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','documents:cloud-initialize','documents-v34','config','文档中心','登记云文档协作版本、评论和受控 Office 会话','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
