-- Protect configured predecessor chains, including records entered on older form releases.
CREATE FUNCTION xhc_check_predecessor(mid text, rid uuid, d jsonb, retired boolean, rule jsonb)
RETURNS void LANGUAGE plpgsql VOLATILE AS $$
DECLARE
  edge text := rule->>'reference';
  partition_key text := rule->>'field';
  parent_id uuid := (d->edge->>'id')::uuid;
  group_value jsonb := xhc_ref_scalar(d->partition_key);
  cyclic boolean;
BEGIN
  IF EXISTS (SELECT 1 FROM model_record child WHERE child.model_id=mid AND NOT child.archived
    AND child.data @> jsonb_build_object(edge,jsonb_build_object('id',rid::text))
    AND (retired OR xhc_ref_scalar(child.data->partition_key) IS DISTINCT FROM group_value)) THEN
    RAISE EXCEPTION 'Predecessor has active dependents' USING ERRCODE='23514';
  END IF;
  IF retired OR parent_id IS NULL THEN RETURN; END IF;
  IF group_value IS NULL OR group_value='null'::jsonb OR NOT EXISTS (
    SELECT 1 FROM model_record p WHERE p.id=parent_id AND p.model_id=mid AND NOT p.archived
      AND xhc_ref_scalar(p.data->partition_key)=group_value) THEN
    RAISE EXCEPTION 'Predecessor scope mismatch' USING ERRCODE='23514';
  END IF;
  WITH RECURSIVE ancestors(id) AS (
    SELECT parent_id UNION
    SELECT (p.data->edge->>'id')::uuid FROM ancestors a JOIN model_record p ON p.id=a.id
    WHERE p.model_id=mid AND NOT p.archived AND p.data->edge->>'id' IS NOT NULL
  ) SELECT EXISTS (SELECT 1 FROM ancestors WHERE id=rid) INTO cyclic;
  IF cyclic THEN RAISE EXCEPTION 'Predecessor cycle' USING ERRCODE='23514'; END IF;
END $$;

CREATE FUNCTION xhc_predecessor_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE rule jsonb;
BEGIN
  IF coalesce(nullif(current_setting('xhc.fixture_cleanup_ids',true),''),'[]')::jsonb ? NEW.id::text THEN RETURN NEW; END IF;
  FOR rule IN
    SELECT c FROM business_model m JOIN model_release v ON v.model_id=m.id AND v.version=m.published_version
    CROSS JOIN LATERAL jsonb_array_elements(v.schema->'constraints') c
    WHERE m.id=NEW.model_id AND c->>'type'='PREDECESSOR'
  LOOP
    -- READ COMMITTED takes fresh snapshots for the checks after the serializing lock.
    PERFORM pg_advisory_xact_lock(hashtextextended('predecessor:'||NEW.model_id,314157));
    PERFORM xhc_check_predecessor(NEW.model_id,NEW.id,NEW.data,NEW.archived,rule);
  END LOOP;
  RETURN NEW;
END $$;

CREATE TRIGGER xhc_predecessor_guard AFTER INSERT OR UPDATE OF data, archived ON model_record
FOR EACH ROW EXECUTE FUNCTION xhc_predecessor_guard();
CREATE INDEX integration_job_unresolved_record ON integration_job(record_id,execution_id) WHERE status IN ('FAILED','BLOCKED','UNKNOWN');
