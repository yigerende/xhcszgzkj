-- Keep audit pagination and pending-at-snapshot semantics unchanged while avoiding
-- fetching large event payloads to count visible events and completed requests.
CREATE INDEX audit_event_summary_idx ON audit_event(created_at, id)
    INCLUDE (stage, outcome, request_id);
CREATE INDEX audit_event_completion_idx ON audit_event(request_id, id)
    WHERE stage <> 'ATTEMPT' AND request_id IS NOT NULL;
