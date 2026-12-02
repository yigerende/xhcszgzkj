-- Current cross-document invariants also protect records pinned to earlier form releases.
CREATE FUNCTION xhc_ref_scalar(v jsonb) RETURNS jsonb LANGUAGE sql IMMUTABLE AS $$
 SELECT CASE WHEN jsonb_typeof(v)='object' THEN v->'id' ELSE v END
$$;
CREATE FUNCTION xhc_ref_matches(source jsonb, target jsonb, mappings jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
 SELECT NOT EXISTS(SELECT 1 FROM jsonb_each_text(coalesce(mappings,'{}')) m
 WHERE xhc_ref_scalar(source->m.key) IS DISTINCT FROM xhc_ref_scalar(target->m.value)
 OR xhc_ref_scalar(target->m.value) IS NULL OR xhc_ref_scalar(target->m.value)='null'::jsonb)
$$;
CREATE FUNCTION xhc_ref_rows(d jsonb,k text) RETURNS SETOF jsonb LANGUAGE sql IMMUTABLE AS $$
 SELECT value FROM jsonb_array_elements(CASE WHEN coalesce(k,'')='' THEN jsonb_build_array(d)
 WHEN jsonb_typeof(d->k)='array' THEN d->k ELSE '[]'::jsonb END)
$$;
CREATE FUNCTION xhc_reference_check(mid text,rid uuid,d jsonb) RETURNS void LANGUAGE plpgsql AS $$
DECLARE s jsonb; c jsonb; f jsonb; parent model_record%ROWTYPE; sid text; line jsonb;
 allowance numeric; consumed numeric; own_qty numeric; requested numeric; matches jsonb;
BEGIN
 SELECT r.schema INTO s FROM business_model m JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version WHERE m.id=mid;
 IF s ? 'serialization' THEN PERFORM pg_advisory_xact_lock(hashtextextended('record-domain:'||(s->'serialization'->>'group'),82745110)); END IF;
 FOR c IN SELECT value FROM jsonb_array_elements(coalesce(s->'constraints','[]')) WHERE value->>'type' IN ('REFERENCE_GUARD','REFERENCE_LIMIT') LOOP
  sid:=d->(c->>'reference')->>'id'; IF sid IS NULL THEN CONTINUE; END IF;
  SELECT value INTO f FROM jsonb_array_elements(s->'fields') WHERE value->>'key'=c->>'reference';
  SELECT * INTO parent FROM model_record WHERE id=sid::uuid AND model_id=f->'config'->>'target';
  IF NOT FOUND OR parent.archived THEN RAISE EXCEPTION 'Reference source unavailable' USING ERRCODE='23514'; END IF;
  IF c->>'type'='REFERENCE_GUARD' THEN
   IF coalesce((c->>'approved')::boolean,false) AND parent.approval_status<>'APPROVED' THEN
    RAISE EXCEPTION 'Reference approval required' USING ERRCODE='23514';
   END IF;
   IF coalesce(c->>'stateField','')<>'' AND NOT (c->'states' @> jsonb_build_array(parent.data->(c->>'stateField'))) THEN
    RAISE EXCEPTION 'Reference state not allowed' USING ERRCODE='23514';
   END IF;
  ELSE
   matches:=coalesce(c->'mappings','{}');
   FOR line IN SELECT * FROM xhc_ref_rows(d,c->>'targetRows') LOOP
    requested:=(line->>(c->>'field'))::numeric; IF requested IS NULL THEN CONTINUE; END IF;
    IF requested<0 THEN RAISE EXCEPTION 'Reference quantity cannot be negative' USING ERRCODE='23514'; END IF;
    SELECT coalesce(sum((p->>(c->>'source'))::numeric),0) INTO allowance
      FROM xhc_ref_rows(parent.data,c->>'rows') p WHERE xhc_ref_matches(p,line,matches);
    SELECT coalesce(sum((p->>(c->>'field'))::numeric),0) INTO own_qty
      FROM xhc_ref_rows(d,c->>'targetRows') p WHERE xhc_ref_matches(p,line,
       (SELECT coalesce(jsonb_object_agg(value,value),'{}') FROM jsonb_each_text(matches)));
    SELECT coalesce(sum((p->>(c->>'field'))::numeric),0) INTO consumed
      FROM model_record r CROSS JOIN LATERAL xhc_ref_rows(r.data,c->>'targetRows') p
      WHERE r.model_id=mid AND r.id<>rid AND r.data @> jsonb_build_object(c->>'reference',jsonb_build_object('id',sid))
      AND xhc_ref_matches(p,line,(SELECT coalesce(jsonb_object_agg(value,value),'{}') FROM jsonb_each_text(matches)));
    -- Archived documents retain their consumption. Archiving is never a quantity reversal.
    IF allowance<0 OR consumed+own_qty>allowance THEN
     RAISE EXCEPTION 'Cumulative quantity exceeds approved source' USING ERRCODE='23514';
    END IF;
   END LOOP;
  END IF;
 END LOOP;
END $$;
CREATE FUNCTION xhc_reference_dependents(rid uuid,mid text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE binding record; child record;
BEGIN
 FOR binding IN
  SELECT DISTINCT m.id,c->>'reference' AS ref FROM business_model m
  JOIN model_release r ON r.model_id=m.id AND r.version=m.published_version
  CROSS JOIN LATERAL jsonb_array_elements(coalesce(r.schema->'constraints','[]')) c
  JOIN LATERAL jsonb_array_elements(r.schema->'fields') f ON f->>'key'=c->>'reference'
  WHERE c->>'type' IN ('REFERENCE_GUARD','REFERENCE_LIMIT') AND f->'config'->>'target'=mid
 LOOP
  FOR child IN SELECT id,data FROM model_record WHERE model_id=binding.id
   AND data @> jsonb_build_object(binding.ref,jsonb_build_object('id',rid::text))
  LOOP PERFORM xhc_reference_check(binding.id,child.id,child.data); END LOOP;
 END LOOP;
END $$;
CREATE FUNCTION xhc_reference_record_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 -- Exact-ID test maintenance keeps history but may retire a whole fixture graph.
 IF coalesce(nullif(current_setting('xhc.fixture_cleanup_ids',true),''),'[]')::jsonb ? NEW.id::text THEN RETURN NEW; END IF;
 PERFORM xhc_reference_check(NEW.model_id,NEW.id,NEW.data);
 IF TG_OP='UPDATE' AND (OLD.data IS DISTINCT FROM NEW.data OR OLD.approval_status IS DISTINCT FROM NEW.approval_status OR OLD.archived IS DISTINCT FROM NEW.archived) THEN
  PERFORM xhc_reference_dependents(NEW.id,NEW.model_id);
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER xhc_reference_record_guard AFTER INSERT OR UPDATE ON model_record FOR EACH ROW EXECUTE FUNCTION xhc_reference_record_guard();
CREATE INDEX IF NOT EXISTS model_record_reference_data ON model_record USING gin(data jsonb_path_ops);
