CREATE TABLE form_extension (
 id varchar(40) PRIMARY KEY,
 name varchar(100) NOT NULL,
 code text NOT NULL,
 version integer NOT NULL DEFAULT 1,
 published_version integer NOT NULL DEFAULT 0,
 enabled boolean NOT NULL DEFAULT true,
 updated_by varchar(64) NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE form_extension_release (
 extension_id varchar(40) NOT NULL REFERENCES form_extension(id),
 version integer NOT NULL,
 name varchar(100) NOT NULL,
 code text NOT NULL,
 digest varchar(64) NOT NULL,
 sdk_version integer NOT NULL DEFAULT 1,
 published_by varchar(64) NOT NULL,
 published_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(extension_id,version)
);
CREATE TABLE form_extension_execution (
 id uuid PRIMARY KEY,
 actor varchar(64) NOT NULL,
 extension_id varchar(40) NOT NULL,
 extension_version integer NOT NULL,
 event varchar(30) NOT NULL,
 outcome varchar(30) NOT NULL DEFAULT 'ISSUED',
 duration_ms integer,
 command_count integer,
 created_at timestamptz NOT NULL DEFAULT now(),
 reported_at timestamptz,
 FOREIGN KEY(extension_id,extension_version) REFERENCES form_extension_release(extension_id,version)
);
CREATE INDEX form_extension_execution_actor_idx ON form_extension_execution(actor,created_at DESC);
INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES
 ('extensions:read','查看表单事件扩展','FUNCTION','models:read','表单 JavaScript 扩展配置与版本'),
 ('extensions:write','维护表单事件扩展','FUNCTION','extensions:read','维护隔离 SDK 脚本草稿，不允许直接访问页面或凭据'),
 ('extensions:publish','发布表单事件扩展','FUNCTION','extensions:read','发布不可变脚本版本并维护启用状态');
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('extensions:read','extensions:write','extensions:publish');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','engine:extensions-initialize','form-extensions-v16','config','表单扩展','增加版本化脚本及客户端执行反馈记录','extension','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
