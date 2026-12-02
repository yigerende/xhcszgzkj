CREATE SEQUENCE crm_record_number;
CREATE TABLE crm_pool (
 id uuid PRIMARY KEY,name varchar(100) NOT NULL UNIQUE,enabled boolean NOT NULL DEFAULT true,
 department_id varchar(64) REFERENCES org_unit(id),claim_mode varchar(20) NOT NULL DEFAULT 'SELF' CHECK(claim_mode IN ('SELF','MANAGER')),
 protect_days int NOT NULL DEFAULT 7 CHECK(protect_days BETWEEN 1 AND 365),recycle_days int NOT NULL DEFAULT 30 CHECK(recycle_days BETWEEN 1 AND 365),
 capacity int NOT NULL DEFAULT 100 CHECK(capacity BETWEEN 1 AND 10000),version int NOT NULL DEFAULT 1,
 updated_by varchar(64) NOT NULL REFERENCES app_user(username),updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE crm_record (
 id uuid PRIMARY KEY,number bigint NOT NULL DEFAULT nextval('crm_record_number') UNIQUE,
 kind varchar(30) NOT NULL,name varchar(180) NOT NULL,normalized_name varchar(180) NOT NULL,
 data jsonb NOT NULL DEFAULT '{}',status varchar(40) NOT NULL,owner varchar(64) REFERENCES app_user(username),
 owner_org varchar(64) REFERENCES org_unit(id),customer_id uuid REFERENCES crm_record(id),source_id uuid REFERENCES crm_record(id),
 pool_id uuid REFERENCES crm_pool(id),recycle_pool_id uuid REFERENCES crm_pool(id),security_level int NOT NULL DEFAULT 0 CHECK(security_level BETWEEN 0 AND 100),
 archived boolean NOT NULL DEFAULT false,merged_into uuid REFERENCES crm_record(id),version int NOT NULL DEFAULT 1,
 created_by varchar(64) NOT NULL REFERENCES app_user(username),created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
 last_follow_at timestamptz,protected_until timestamptz,
 CHECK((owner IS NOT NULL AND pool_id IS NULL) OR (kind='customers' AND owner IS NULL AND pool_id IS NOT NULL))
);
CREATE UNIQUE INDEX crm_customer_name_unique ON crm_record(normalized_name) WHERE kind='customers' AND NOT archived;
CREATE UNIQUE INDEX crm_customer_credit_unique ON crm_record((data->>'credit_code')) WHERE kind='customers' AND NOT archived AND coalesce(data->>'credit_code','')<>'';
CREATE UNIQUE INDEX crm_product_sku_unique ON crm_record((data->>'sku')) WHERE kind='products' AND NOT archived;
CREATE INDEX crm_record_list ON crm_record(kind,archived,number DESC);
CREATE INDEX crm_record_owner ON crm_record(kind,owner,archived,number DESC);
CREATE INDEX crm_record_org ON crm_record(kind,owner_org,archived,number DESC);
CREATE INDEX crm_record_customer ON crm_record(customer_id,kind,archived,number DESC);
CREATE INDEX crm_record_pool ON crm_record(pool_id,archived,number DESC);
CREATE TABLE crm_member (
 customer_id uuid NOT NULL REFERENCES crm_record(id),username varchar(64) NOT NULL REFERENCES app_user(username),can_edit boolean NOT NULL DEFAULT false,
 PRIMARY KEY(customer_id,username)
);
CREATE INDEX crm_member_user ON crm_member(username,customer_id);
CREATE TABLE crm_reference (
 record_id uuid NOT NULL REFERENCES crm_record(id),field_key varchar(40) NOT NULL,target_id uuid NOT NULL REFERENCES crm_record(id),
 PRIMARY KEY(record_id,field_key,target_id)
);
CREATE INDEX crm_reference_target ON crm_reference(target_id,record_id);
CREATE TABLE crm_file (
 record_id uuid NOT NULL REFERENCES crm_record(id),file_id uuid NOT NULL REFERENCES business_file(id),PRIMARY KEY(record_id,file_id)
);
CREATE TABLE crm_command (
 actor varchar(64) NOT NULL REFERENCES app_user(username),request_key uuid NOT NULL,operation varchar(80) NOT NULL,
 fingerprint varchar(64) NOT NULL,result_id uuid NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(actor,request_key)
);
CREATE TABLE crm_config (
 key varchar(40) PRIMARY KEY,data jsonb NOT NULL,version int NOT NULL DEFAULT 1,updated_by varchar(64) REFERENCES app_user(username),updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE crm_config_revision (
 key varchar(40) NOT NULL,version int NOT NULL,data jsonb NOT NULL,actor varchar(64) NOT NULL REFERENCES app_user(username),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(key,version)
);
CREATE TRIGGER crm_config_revision_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON crm_config_revision FOR EACH STATEMENT EXECUTE FUNCTION protect_model_release();
CREATE TABLE crm_approval (
 id uuid PRIMARY KEY,record_id uuid NOT NULL REFERENCES crm_record(id),record_version int NOT NULL,
 model_record_id uuid NOT NULL UNIQUE REFERENCES model_record(id),run_id uuid UNIQUE REFERENCES workflow_run(id),
 applicant varchar(64) NOT NULL REFERENCES app_user(username),created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX crm_approval_record ON crm_approval(record_id,created_at DESC);
CREATE FUNCTION protect_crm_approval_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.data IS DISTINCT FROM OLD.data AND EXISTS(SELECT 1 FROM crm_approval WHERE model_record_id=OLD.id) THEN
  RAISE EXCEPTION 'CRM approval snapshot data is immutable';
 END IF;
 RETURN NEW;
END; $$;
CREATE TRIGGER crm_snapshot_immutable BEFORE UPDATE ON model_record FOR EACH ROW EXECUTE FUNCTION protect_crm_approval_snapshot();
INSERT INTO crm_config(key,data) VALUES
 ('customer','{"dedup":"NAME_AND_CREDIT","defaultLevel":"B 重点客户","followDays":14}'),
 ('sales','{"stages":["需求确认","方案评估","报价送样","商务谈判","赢单","丢单","暂停"],"required":{"方案评估":["need"],"报价送样":["amount","expected_date"],"商务谈判":["amount"],"赢单":["amount"]},"stagnantDays":14}'),
 ('trade','{"approvalKinds":["quotes","contracts","orders","invoices","samples","registrations"],"workflows":{},"discountThreshold":10,"remindDays":3}'),
 ('service','{"highPriorityDays":1,"normalPriorityDays":3,"requireResolution":true}'),
 ('automation','{"followReminders":true,"receivableReminders":true,"serviceReminders":true,"recycleEnabled":false}'),
 ('objects','{"fields":{}}');
INSERT INTO notification_rule(event,name) VALUES ('CRM','CRM 业务通知');
INSERT INTO access_resource(id,name,kind,path,icon,sort_order) VALUES ('menu:crm','客户管理','TOP_MENU',NULL,'briefcase',35);
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('menu:crm','ALL','*');
DO $$ DECLARE k text; n text; pos int:=0;
BEGIN
 FOR k,n IN SELECT * FROM (VALUES
 ('overview','销售工作台'),('customers','客户管理'),('contacts','联系人'),('leads','线索管理'),('pool','客户公海'),
 ('opportunities','商机管理'),('activities','跟进与拜访'),('products','产品与价格'),('quotes','报价管理'),('samples','样品与技术协同'),
 ('contracts','合同管理'),('orders','销售订单'),('receivables','回款计划'),('payments','回款登记'),('invoices','开票申请'),
 ('service','售后与客户成功'),('campaigns','市场营销'),('partners','渠道伙伴'),('registrations','渠道商机报备'),('analytics','销售分析')) AS t(k,n)
 LOOP
  pos:=pos+10;
  INSERT INTO access_resource(id,name,kind,parent_id,path,icon,sort_order,page_key) VALUES ('menu:crm:'||k,n,'SIDE_MENU','menu:crm','/crm/'||k,'briefcase',pos,'crm-'||k);
  INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('menu:crm:'||k,'ALL','*');
  INSERT INTO access_resource(id,name,kind,page_key) VALUES ('crm:'||k||':read',n||'：查看','FUNCTION','crm-'||k);
  INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('crm:'||k||':read','ROLE','ADMIN'),('crm:'||k||':read','ROLE','EMPLOYEE');
  IF k NOT IN ('overview','pool','analytics') THEN
   INSERT INTO access_resource(id,name,kind,page_key) SELECT 'crm:'||k||':'||op,n||'：'||label,'FUNCTION','crm-'||k FROM (VALUES ('create','新建'),('edit','编辑与推进'),('archive','归档'),('export','导出')) t(op,label);
   INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT 'crm:'||k||':'||op,'ROLE','ADMIN' FROM unnest(ARRAY['create','edit','archive','export']) op;
   IF k NOT IN ('payments','products') THEN
    INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT 'crm:'||k||':'||op,'ROLE','EMPLOYEE' FROM unnest(ARRAY['create','edit']) op;
   END IF;
  END IF;
 END LOOP;
END $$;
INSERT INTO access_resource(id,name,kind,page_key) VALUES
 ('crm:manage','CRM 管理配置','FUNCTION',NULL),('crm:transfer','CRM 客户转移与交接','FUNCTION','crm-customers'),
 ('crm:claim','CRM 公海领取','FUNCTION','crm-pool'),('crm:import','CRM 客户批量导入','FUNCTION','crm-customers'),
 ('crm:merge','CRM 客户合并','FUNCTION','crm-customers'),
 ('crm:scope:department:read','CRM 数据范围：本部门读取','FUNCTION',NULL),('crm:scope:department:edit','CRM 数据范围：本部门编辑','FUNCTION',NULL),
 ('crm:scope:all:read','CRM 数据范围：全公司读取','FUNCTION',NULL),('crm:scope:all:edit','CRM 数据范围：全公司编辑','FUNCTION',NULL),
 ('crm:financial:read','CRM 金额与财务字段读取','FUNCTION',NULL),('crm:financial:write','CRM 金额与财务字段编辑','FUNCTION',NULL),
 ('crm:contact:read','CRM 联系电话与邮箱读取','FUNCTION',NULL),('crm:contact:write','CRM 联系电话与邮箱编辑','FUNCTION',NULL);
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','ADMIN' FROM access_resource WHERE id IN ('crm:manage','crm:transfer','crm:claim','crm:import','crm:merge','crm:scope:all:read','crm:scope:all:edit','crm:financial:read','crm:financial:write','crm:contact:read','crm:contact:write');
INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT id,'ROLE','EMPLOYEE' FROM access_resource WHERE id IN ('crm:claim','crm:financial:read','crm:financial:write','crm:contact:read','crm:contact:write');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:migration','crm:initialize','crm-v24','config','CRM','注册可挂载 CRM 页面、领域数据和独立授权资源；不导入虚构经营数据','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');

CREATE TABLE crm_automation_state(actor varchar(64) PRIMARY KEY REFERENCES app_user(username),cursor_number bigint NOT NULL DEFAULT 0);
CREATE TABLE crm_automation_run(id uuid PRIMARY KEY,actor varchar(64) NOT NULL REFERENCES app_user(username),scanned int NOT NULL,notifications int NOT NULL,recycled int NOT NULL,created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX crm_automation_run_time ON crm_automation_run(created_at DESC,id);
CREATE UNIQUE INDEX crm_quote_successor ON crm_record(source_id) WHERE kind='quotes' AND source_id IS NOT NULL;
