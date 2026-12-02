CREATE TABLE business_action (
 id varchar(40) PRIMARY KEY,model_id varchar(40) NOT NULL REFERENCES business_model(id),model_version integer NOT NULL,
 name varchar(100) NOT NULL,definition jsonb NOT NULL,version integer NOT NULL DEFAULT 1,published_version integer NOT NULL DEFAULT 0,
 enabled boolean NOT NULL DEFAULT true,updated_by varchar(64) NOT NULL,updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(model_id,model_version) REFERENCES model_release(model_id,version)
);
CREATE TABLE business_action_release (
 action_id varchar(40) NOT NULL REFERENCES business_action(id),version integer NOT NULL,name varchar(100) NOT NULL,
 definition jsonb NOT NULL,published_by varchar(64) NOT NULL,published_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(action_id,version)
);
CREATE TABLE business_action_execution (
 id uuid PRIMARY KEY,action_id varchar(40) NOT NULL,action_version integer NOT NULL,record_id uuid NOT NULL REFERENCES model_record(id),
 actor varchar(64) NOT NULL,request_key varchar(180) NOT NULL UNIQUE,outcome varchar(30) NOT NULL,result jsonb NOT NULL DEFAULT '{}',created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(action_id,action_version) REFERENCES business_action_release(action_id,version)
);
CREATE TABLE integration_connector (
 id varchar(40) PRIMARY KEY,name varchar(100) NOT NULL,definition jsonb NOT NULL,secret_cipher text,
 version integer NOT NULL DEFAULT 1,published_version integer NOT NULL DEFAULT 0,enabled boolean NOT NULL DEFAULT true,
 updated_by varchar(64) NOT NULL,updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE integration_connector_release (
 connector_id varchar(40) NOT NULL REFERENCES integration_connector(id),version integer NOT NULL,name varchar(100) NOT NULL,
 definition jsonb NOT NULL,published_by varchar(64) NOT NULL,published_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(connector_id,version)
);
CREATE TABLE integration_job (
 id uuid PRIMARY KEY,connector_id varchar(40) NOT NULL,connector_version integer NOT NULL,execution_id uuid NOT NULL UNIQUE REFERENCES business_action_execution(id),
 actor varchar(64) NOT NULL,record_id uuid NOT NULL REFERENCES model_record(id),action_id varchar(40) NOT NULL,
 payload jsonb NOT NULL,status varchar(30) NOT NULL DEFAULT 'PENDING',attempts integer NOT NULL DEFAULT 0,
 last_code varchar(80),http_status integer,version integer NOT NULL DEFAULT 1,available_at timestamptz NOT NULL DEFAULT now(),
 started_at timestamptz,finished_at timestamptz,created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(connector_id,connector_version) REFERENCES integration_connector_release(connector_id,version)
);
CREATE INDEX integration_job_pending_idx ON integration_job(available_at,id) WHERE status IN ('PENDING','RETRY');
CREATE INDEX integration_job_actor_idx ON integration_job(actor,created_at DESC);
CREATE TABLE integration_job_resolution (
 id bigserial PRIMARY KEY,job_id uuid NOT NULL REFERENCES integration_job(id),actor varchar(64) NOT NULL,decision varchar(30) NOT NULL,
 reason varchar(300) NOT NULL,created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES
 ('actions:read','查看业务动作','FUNCTION','models:read','查看版本化建模按钮及流程动作'),
 ('actions:write','维护业务动作','FUNCTION','actions:read','配置字段回写、新建关联记录、站内通知和连接器动作'),
 ('actions:publish','发布业务动作','FUNCTION','actions:read','发布不可变业务动作版本'),
 ('connectors:read','查看接口连接器','FUNCTION','models:read','查看接口配置和可靠执行任务'),
 ('connectors:write','维护接口连接器','FUNCTION','connectors:read','配置服务端登记地址与加密凭据'),
 ('connectors:publish','发布接口连接器','FUNCTION','connectors:read','发布接口契约'),
 ('connectors:operate','核对与重试接口任务','FUNCTION','connectors:read','核对未知结果后重试或确认，不盲目重复写入');
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('actions:read','actions:write','actions:publish','connectors:read','connectors:write','connectors:publish','connectors:operate');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','engine:actions-initialize','business-actions-v17','config','业务动作','增加版本化业务动作、连接器与可靠任务','action','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
