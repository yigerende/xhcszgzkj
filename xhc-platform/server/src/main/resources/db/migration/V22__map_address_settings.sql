CREATE TABLE map_address_settings (
 id boolean PRIMARY KEY DEFAULT true CHECK(id),
 enabled boolean NOT NULL DEFAULT false,
 secret_cipher text,
 qps integer NOT NULL DEFAULT 2 CHECK(qps BETWEEN 1 AND 50),
 version integer NOT NULL DEFAULT 1,
 updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO map_address_settings(id) VALUES(true);
INSERT INTO access_resource(id,name,kind,parent_id,description) VALUES
 ('maps:read','查看地图地址配置','FUNCTION','connectors:read','查看地址解析设置，不返回地图密钥'),
 ('maps:write','维护地图地址配置','FUNCTION','maps:read','设置高德服务端 Key、启停与测试'),
 ('location:resolve','获取定位地址','FUNCTION','records:read','将主动获取的定位坐标解析为地址');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES
 ('maps:read','ROLE','ADMIN'),('maps:write','ROLE','ADMIN'),('location:resolve','ALL','*');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','map:initialize','maps-v22','config','地图服务','初始化高德地址解析配置与独立权限，默认未配置','map-settings','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
