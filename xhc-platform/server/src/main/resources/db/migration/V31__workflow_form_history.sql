-- Business form history is separate from the redacted general audit log.
CREATE TABLE workflow_form_event (
 id bigserial PRIMARY KEY,
 record_id uuid NOT NULL REFERENCES model_record(id) DEFERRABLE INITIALLY DEFERRED,
 run_id uuid REFERENCES workflow_run(id) DEFERRABLE INITIALLY DEFERRED,
 node_id text NOT NULL, node_name text NOT NULL, task_id text,
 actor text NOT NULL, initiated_by text NOT NULL,
 kind text NOT NULL, trust text NOT NULL CHECK(trust IN ('COMMITTED','PREVIEW','CLIENT_REPORTED')),
 workflow_version integer, workflow_revision integer,
 schema_snapshot jsonb NOT NULL, node_modes jsonb NOT NULL DEFAULT '{}',
 before_data jsonb NOT NULL, after_data jsonb NOT NULL,
 metadata jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX workflow_form_event_record ON workflow_form_event(record_id,id DESC);
CREATE INDEX workflow_form_event_run_node ON workflow_form_event(run_id,node_id,id DESC);
CREATE FUNCTION xhc_form_event(p_record uuid,p_kind text,p_before jsonb,p_after jsonb,p_metadata jsonb DEFAULT '{}',p_trust text DEFAULT 'COMMITTED') RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE c jsonb:=coalesce(nullif(current_setting('xhc.form_context',true),''),'{}')::jsonb;
 r workflow_run%ROWTYPE; m model_record%ROWTYPE; s jsonb; eid bigint;
BEGIN
 SELECT * INTO m FROM model_record WHERE id=p_record;
 IF c->>'recordId' IS DISTINCT FROM p_record::text THEN c:='{}'; END IF;
 IF c->>'runId' IS NOT NULL THEN SELECT * INTO r FROM workflow_run WHERE id=(c->>'runId')::uuid AND record_id=p_record;
 ELSE SELECT * INTO r FROM workflow_run WHERE record_id=p_record ORDER BY created_at DESC LIMIT 1; END IF;
 s:=c->'schema';
 IF s IS NULL THEN SELECT schema INTO s FROM model_release WHERE model_id=m.model_id AND version=m.schema_version; END IF;
 IF s IS NULL THEN RAISE EXCEPTION 'Missing form history schema'; END IF;
 INSERT INTO workflow_form_event(record_id,run_id,node_id,node_name,task_id,actor,initiated_by,kind,trust,workflow_version,workflow_revision,schema_snapshot,node_modes,before_data,after_data,metadata)
 VALUES(p_record,r.id,coalesce(c->>'nodeId',CASE WHEN r.id IS NULL THEN 'napplication' ELSE 'record' END),coalesce(c->>'nodeName',CASE WHEN r.id IS NULL THEN '申请草稿' ELSE '台账修改' END),c->>'taskId',coalesce(c->>'actor','SYSTEM'),coalesce(c->>'initiatedBy',c->>'actor','SYSTEM'),p_kind,p_trust,r.workflow_version,r.workflow_revision,s,coalesce(c->'modes','{}'),coalesce(p_before,'{}'),coalesce(p_after,'{}'),p_metadata||jsonb_build_object('phase',coalesce(c->>'phase','RECORD')))
 RETURNING id INTO eid;
 RETURN eid;
END $$;
CREATE FUNCTION xhc_form_record_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='INSERT' THEN
  PERFORM xhc_form_event(NEW.id,'CREATE','{}',NEW.data);
 ELSIF OLD.data IS DISTINCT FROM NEW.data THEN
  PERFORM xhc_form_event(NEW.id,'CHANGE',OLD.data,NEW.data);
 ELSIF OLD.archived IS DISTINCT FROM NEW.archived THEN
  PERFORM xhc_form_event(NEW.id,'ARCHIVE',OLD.data,NEW.data,jsonb_build_object('archived',NEW.archived));
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER xhc_form_record_change AFTER INSERT OR UPDATE ON model_record FOR EACH ROW EXECUTE FUNCTION xhc_form_record_change();
CREATE FUNCTION xhc_form_event_immutable() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Form history is append only'; END $$;
CREATE TRIGGER xhc_form_event_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON workflow_form_event FOR EACH STATEMENT EXECUTE FUNCTION xhc_form_event_immutable();
ALTER TABLE form_extension_execution ADD COLUMN form_context jsonb;
