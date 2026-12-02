CREATE TABLE business_model (
  id varchar(40) PRIMARY KEY, name varchar(100) NOT NULL, description varchar(300) NOT NULL DEFAULT '',
  schema jsonb NOT NULL, version integer NOT NULL DEFAULT 1, published_version integer NOT NULL DEFAULT 0,
  updated_by varchar(64) NOT NULL REFERENCES app_user(username), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE model_release (
  model_id varchar(40) NOT NULL REFERENCES business_model(id), version integer NOT NULL,
  name varchar(100) NOT NULL, description varchar(300) NOT NULL, schema jsonb NOT NULL,
  published_by varchar(64) NOT NULL REFERENCES app_user(username), published_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(model_id,version)
);
CREATE FUNCTION protect_model_release() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Published model versions are immutable'; END; $$;
CREATE TRIGGER model_release_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON model_release
  FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE SEQUENCE model_record_number;
CREATE TABLE model_record (
  id uuid PRIMARY KEY, number bigint NOT NULL DEFAULT nextval('model_record_number') UNIQUE,
  model_id varchar(40) NOT NULL, schema_version integer NOT NULL,
  owner varchar(64) NOT NULL REFERENCES app_user(username), data jsonb NOT NULL,
  request_key uuid NOT NULL, version integer NOT NULL DEFAULT 1, archived boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(model_id,schema_version) REFERENCES model_release(model_id,version), UNIQUE(model_id,owner,request_key)
);
CREATE INDEX model_record_owner_idx ON model_record(model_id,owner,archived,number DESC);
INSERT INTO access_resource(id,name,kind,parent_id,path,icon,sort_order,page_key,description) VALUES
 ('menu:applications:records','业务台账','SIDE_MENU','menu:applications','/records','layers',20,'records','已发布的业务表单与本人台账');
INSERT INTO access_resource(id,name,kind,sort_order,page_key) VALUES
 ('models:read','查看业务模型配置','FUNCTION',140,NULL),
 ('models:write','维护模型与表单草稿','FUNCTION',141,NULL),
 ('models:publish','发布模型表单版本','FUNCTION',142,NULL),
 ('records:read','访问业务台账','FUNCTION',143,'records'),
 ('records:write','填写和维护本人台账','FUNCTION',144,'records');
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('models:read','models:write','models:publish','records:read','records:write','menu:applications:records');
INSERT INTO access_rule(resource_id,subject_type,subject_id)
 SELECT id,'ROLE','EMPLOYEE' FROM access_resource WHERE id IN ('records:read','records:write','menu:applications:records');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','model:initialize','models-v8','config','建模引擎','初始化模型版本及本人台账权限；每个新模型仍需单独授权','model','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
