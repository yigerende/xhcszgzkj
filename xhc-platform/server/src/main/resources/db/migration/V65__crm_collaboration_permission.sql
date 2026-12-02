INSERT INTO access_resource(id,name,kind,parent_id,description)
VALUES ('crm:share','CRM 客户协作权限维护','FUNCTION','crm:customers:edit','仅维护当前可编辑客户的协作人员及只读/可编辑范围，不转移负责人或调整公海');
INSERT INTO access_rule(resource_id,subject_type,subject_id)
VALUES ('crm:share','ROLE','ADMIN');
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
VALUES ('system:migration','crm:share-initialize','crm:share','config','CRM','登记独立客户协作权限，保留已有权限配置','permission','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
