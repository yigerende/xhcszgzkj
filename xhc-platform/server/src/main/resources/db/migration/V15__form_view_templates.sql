CREATE TABLE form_view_template (
 id varchar(40) PRIMARY KEY,
 model_id varchar(40) NOT NULL REFERENCES business_model(id),
 model_version integer NOT NULL,
 name varchar(100) NOT NULL,
 definition jsonb NOT NULL,
 version integer NOT NULL DEFAULT 1,
 published_version integer NOT NULL DEFAULT 0,
 updated_by varchar(64) NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(model_id,model_version) REFERENCES model_release(model_id,version)
);
CREATE TABLE form_view_release (
 template_id varchar(40) NOT NULL REFERENCES form_view_template(id),
 version integer NOT NULL,
 name varchar(100) NOT NULL,
 definition jsonb NOT NULL,
 published_by varchar(64) NOT NULL,
 published_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(template_id,version)
);
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','engine:views-initialize','form-views-v15','config','表单视图','增加独立表单视图与不可变发布版本','form-view','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
