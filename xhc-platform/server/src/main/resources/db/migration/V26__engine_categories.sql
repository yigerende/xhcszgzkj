CREATE TABLE engine_category (
 id uuid PRIMARY KEY, kind varchar(10) NOT NULL CHECK (kind IN ('models','flows')),
 name varchar(80) NOT NULL CHECK (length(btrim(name))>0), description varchar(300) NOT NULL DEFAULT '',
 sort_order integer NOT NULL DEFAULT 10 CHECK (sort_order BETWEEN 0 AND 9999),
 version integer NOT NULL DEFAULT 1 CHECK (version>0), updated_by varchar(100) NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now(), deleted_at timestamptz,
 UNIQUE(kind,id)
);
CREATE UNIQUE INDEX engine_category_name ON engine_category(kind,lower(btrim(name))) WHERE deleted_at IS NULL;
CREATE INDEX engine_category_list ON engine_category(kind,sort_order,id) WHERE deleted_at IS NULL;
INSERT INTO engine_category(id,kind,name,description,updated_by)
 SELECT '00000000-0000-4000-8000-000000000001','models','历史模型','分类功能上线前的模型，请按业务调整分类','migration:V26' WHERE EXISTS(SELECT 1 FROM business_model);
INSERT INTO engine_category(id,kind,name,description,updated_by)
 SELECT '00000000-0000-4000-8000-000000000002','flows','历史流程','分类功能上线前的流程，请按业务调整分类','migration:V26' WHERE EXISTS(SELECT 1 FROM workflow_design);
ALTER TABLE business_model ADD COLUMN category_id uuid, ADD COLUMN category_kind varchar(10) NOT NULL DEFAULT 'models' CHECK (category_kind='models');
UPDATE business_model SET category_id='00000000-0000-4000-8000-000000000001';
ALTER TABLE business_model ALTER COLUMN category_id SET NOT NULL;
ALTER TABLE business_model ADD CONSTRAINT model_category_fk FOREIGN KEY(category_kind,category_id) REFERENCES engine_category(kind,id);
CREATE INDEX business_model_category ON business_model(category_id,updated_at DESC,id);
ALTER TABLE workflow_design ADD COLUMN category_id uuid, ADD COLUMN category_kind varchar(10) NOT NULL DEFAULT 'flows' CHECK (category_kind='flows');
UPDATE workflow_design SET category_id='00000000-0000-4000-8000-000000000002';
ALTER TABLE workflow_design ALTER COLUMN category_id SET NOT NULL;
ALTER TABLE workflow_design ADD CONSTRAINT flow_category_fk FOREIGN KEY(category_kind,category_id) REFERENCES engine_category(kind,id);
CREATE INDEX workflow_design_category ON workflow_design(category_id,updated_at DESC,id);
