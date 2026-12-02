-- Historical department names, including null, retain the ordering of the audit filter.
CREATE INDEX audit_department_names ON audit_event ((org_name IS NULL), coalesce(org_name,''), org_id)
    WHERE org_id IS NOT NULL;

-- Under a snapshot, all attempts for a request disappear at its first non-attempt event.
-- Hold writers through backfill and trigger installation so the projection has no gap.
LOCK TABLE audit_event IN SHARE ROW EXCLUSIVE MODE;
CREATE TABLE audit_request_bounds (
    request_id uuid PRIMARY KEY,
    first_attempt bigint,
    first_result bigint
);
INSERT INTO audit_request_bounds
SELECT request_id, min(id) FILTER (WHERE stage='ATTEMPT'), min(id) FILTER (WHERE stage<>'ATTEMPT')
FROM audit_event WHERE request_id IS NOT NULL GROUP BY request_id;
CREATE INDEX audit_request_pending_window ON audit_request_bounds USING gist (int8range(least(first_attempt,first_result),first_result,'[)'))
    WHERE first_attempt IS NOT NULL AND (first_result IS NULL OR first_result>first_attempt);
CREATE INDEX audit_unlinked_attempt ON audit_event (id) WHERE stage='ATTEMPT' AND request_id IS NULL;

CREATE FUNCTION audit_track_request() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO audit_request_bounds AS b (request_id,first_attempt,first_result)
    VALUES (NEW.request_id, CASE WHEN NEW.stage='ATTEMPT' THEN NEW.id END, CASE WHEN NEW.stage<>'ATTEMPT' THEN NEW.id END)
    ON CONFLICT (request_id) DO UPDATE SET
        first_attempt=least(b.first_attempt,excluded.first_attempt),
        first_result=least(b.first_result,excluded.first_result)
    WHERE excluded.first_attempt IS NOT NULL AND (b.first_attempt IS NULL OR excluded.first_attempt<b.first_attempt)
       OR excluded.first_result IS NOT NULL AND (b.first_result IS NULL OR excluded.first_result<b.first_result);
    RETURN NULL;
END;
$$;
CREATE TRIGGER audit_track_request AFTER INSERT ON audit_event FOR EACH ROW
    WHEN (NEW.request_id IS NOT NULL) EXECUTE FUNCTION audit_track_request();
ANALYZE audit_request_bounds;
