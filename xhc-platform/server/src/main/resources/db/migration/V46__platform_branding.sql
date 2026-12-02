CREATE TABLE platform_brand_asset (
 hash varchar(64) PRIMARY KEY,
 content bytea NOT NULL CHECK(octet_length(content) <= 300000),
 created_by varchar(64) NOT NULL REFERENCES app_user(username),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE platform_branding (
 id boolean PRIMARY KEY DEFAULT true CHECK(id),
 version integer NOT NULL DEFAULT 1,
 definition jsonb NOT NULL,
 updated_by varchar(64) REFERENCES app_user(username),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE platform_branding_revision (
 version integer PRIMARY KEY,
 definition jsonb NOT NULL,
 actor varchar(64),
 created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO platform_branding(id,definition) VALUES(true,
 '{"assistantName":"芯华超助手","assistantMark":"CHIP","assistantTheme":"OCEAN","assistantMotion":true,"faviconMark":"MONOGRAM","faviconTheme":"OCEAN"}');
INSERT INTO platform_branding_revision(version,definition) SELECT version,definition FROM platform_branding;
INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES
 ('branding:write','维护企业品牌图标','FUNCTION','platform:read','配置助手名称、标识、配色和动效，以及登录前公开展示的浏览器标签图标');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES('branding:write','ROLE','ADMIN');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','branding:initialize','platform','config','企业品牌','初始化芯华超助手与浏览器标签图标配置','branding','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
