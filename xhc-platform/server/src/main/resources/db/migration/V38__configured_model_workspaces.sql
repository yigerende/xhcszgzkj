-- Generic model references and participant scopes; no business-specific tables or seeds.
ALTER TABLE model_scope_rule DROP CONSTRAINT model_scope_rule_scope_check;
ALTER TABLE model_scope_rule ADD CONSTRAINT model_scope_rule_scope_check CHECK(scope IN ('DEPARTMENT','SUBTREE','SPECIFIED','ALL','PERSON_FIELD','RELATED_PERSON'));
ALTER TABLE model_scope_rule ADD COLUMN configuration jsonb NOT NULL DEFAULT '{}'::jsonb;

CREATE TABLE model_record_reference (
 record_id uuid NOT NULL REFERENCES model_record(id), field_path varchar(160) NOT NULL,
 model_target uuid REFERENCES model_record(id), crm_target uuid REFERENCES crm_record(id), document_target uuid REFERENCES enterprise_document(id),
 document_revision integer,
 CHECK(num_nonnulls(model_target,crm_target,document_target)=1),
 CHECK((document_target IS NULL)=(document_revision IS NULL)),
 PRIMARY KEY(record_id,field_path),
 FOREIGN KEY(document_target,document_revision) REFERENCES document_revision(document_id,revision)
);
CREATE INDEX model_reference_target_idx ON model_record_reference(model_target,record_id) WHERE model_target IS NOT NULL;
CREATE INDEX model_reference_crm_idx ON model_record_reference(crm_target) WHERE crm_target IS NOT NULL;
CREATE INDEX model_reference_document_idx ON model_record_reference(document_target) WHERE document_target IS NOT NULL;


