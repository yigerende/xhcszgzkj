"""Restore exact scoped-role rules after isolated revocation tests (V4 authority source)."""
from contextlib import contextmanager

@contextmanager
def revoked_role_permission(sql,role,permission):
    def literal(v):return "'"+v.replace("'","''")+"'"
    where="subject_type='ROLE' AND subject_id="+literal(role)+" AND resource_id="+literal(permission)
    snapshot=sql("SELECT coalesce(json_agg(r),'[]') FROM access_rule r WHERE "+where)
    try:
        sql('DELETE FROM access_rule WHERE '+where)
        yield
    finally:
        sql('BEGIN; DELETE FROM access_rule WHERE '+where+'; INSERT INTO access_rule SELECT * FROM json_populate_recordset(NULL::access_rule,'+literal(snapshot)+'); COMMIT;')
