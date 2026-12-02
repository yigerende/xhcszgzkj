-- Generic business-key and immutable-record guarantees for configured applications.
CREATE TABLE model_unique_value (
 model_id varchar(40) NOT NULL REFERENCES business_model(id),
 rule_key varchar(40) NOT NULL,
 record_id uuid NOT NULL REFERENCES model_record(id),
 value jsonb NOT NULL,
 PRIMARY KEY(model_id,rule_key,record_id),
 UNIQUE(model_id,rule_key,value)
);
CREATE INDEX model_unique_value_record ON model_unique_value(record_id);
CREATE FUNCTION xhc_record_locked(s jsonb,d jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
 SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(coalesce(s->'constraints','[]')) c
 WHERE c->>'type'='IMMUTABLE_AFTER' AND c->'values' @> jsonb_build_array(d->(c->>'field')))
$$;
CREATE FUNCTION xhc_configured_record_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s jsonb; c jsonb; k text; key_value jsonb; v jsonb; complete boolean; exceptions text[];
BEGIN
 SELECT schema INTO s FROM model_release WHERE model_id=NEW.model_id AND version=NEW.schema_version;
 IF TG_OP='UPDATE' THEN
  FOR c IN SELECT value FROM jsonb_array_elements(coalesce(s->'constraints','[]')) WHERE value->>'type'='IMMUTABLE_AFTER' LOOP
   IF c->'values' @> jsonb_build_array(OLD.data->(c->>'field')) THEN
    SELECT coalesce(array_agg(value),'{}'::text[]) INTO exceptions FROM jsonb_array_elements_text(coalesce(c->'except','[]'));
    IF (OLD.data - exceptions) IS DISTINCT FROM (NEW.data - exceptions) THEN
     RAISE EXCEPTION 'Configured record is locked' USING ERRCODE='23514';
    END IF;
    -- Only the exact-ID local fixture-maintenance transaction may archive a locked fixture.
    IF OLD.archived IS DISTINCT FROM NEW.archived AND NOT
       (coalesce(nullif(current_setting('xhc.fixture_cleanup_ids',true),''),'[]')::jsonb ? NEW.id::text) THEN
     RAISE EXCEPTION 'Locked records cannot be archived' USING ERRCODE='23514';
    END IF;
   END IF;
  END LOOP;
 END IF;
 DELETE FROM model_unique_value WHERE record_id=NEW.id;
 IF NOT NEW.archived THEN
  FOR c IN SELECT value FROM jsonb_array_elements(coalesce(s->'constraints','[]')) WHERE value->>'type'='UNIQUE' LOOP
   key_value:='[]';complete:=true;
   FOR k IN SELECT value FROM jsonb_array_elements_text(c->'fields') LOOP
    v:=NEW.data->k;
    IF v IS NULL OR v='null'::jsonb OR v='""'::jsonb THEN complete:=false;EXIT; END IF;
    IF jsonb_typeof(v)='object' THEN v:=v->'id'; END IF;
    IF v IS NULL OR v='null'::jsonb THEN complete:=false;EXIT; END IF;
    key_value:=key_value||jsonb_build_array(v);
   END LOOP;
   IF complete THEN
    IF octet_length(key_value::text)>1500 THEN
     RAISE EXCEPTION 'Configured business key is too long' USING ERRCODE='23514';
    END IF;
    BEGIN
     INSERT INTO model_unique_value(model_id,rule_key,record_id,value) VALUES(NEW.model_id,c->>'id',NEW.id,key_value);
    EXCEPTION WHEN unique_violation THEN
     RAISE EXCEPTION 'Configured business key already exists' USING ERRCODE='23505';
    END;
   END IF;
  END LOOP;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER xhc_configured_record_guard AFTER INSERT OR UPDATE ON model_record
 FOR EACH ROW EXECUTE FUNCTION xhc_configured_record_guard();
