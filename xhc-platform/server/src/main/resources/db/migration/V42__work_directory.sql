-- Public work contact details are isolated from private HR/payroll data.
ALTER TABLE app_user ADD COLUMN work_contact jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE app_user ADD COLUMN work_contact_version integer NOT NULL DEFAULT 1;
INSERT INTO access_resource(id,name,kind,description) VALUES
 ('directory:read','企业通讯录：查看工作资料','FUNCTION','只开放姓名、组织岗位和明确维护的工作联系方式，不开放工资和私人档案');
INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('directory:read','ROLE','ADMIN');
