"""Disposable employee identity; never enables or changes an existing account."""
import json
import secrets
import uuid
from contextlib import contextmanager
from smoke import ROOT, call, client


@contextmanager
def employee_identity(admin, roles=None, with_position=False):
    def request(method, path, body=None):
        r = call(admin, method, '/api' + path, **({'json': body} if body is not None else {}))
        assert r.status_code == 200, (path, r.status_code, r.text[:300])
        return r.json()

    username = 'rdana_' + uuid.uuid4().hex[:10]
    password = secrets.token_urlsafe(24)
    org = next(u['orgId'] for u in request('GET', '/admin/users') if u['username'] == 'admin')
    positions=[]
    if with_position:
        existing=next(p for p in request('GET','/admin/positions') if p['enabled'])
        org=existing['orgId'];positions=[existing['id']]
    request('POST', '/admin/users', dict(username=username, displayName='RD-VERIFY 门户权限验收',
        orgId=org, securityLevel=30, roles=roles or ['EMPLOYEE'], positions=positions, password=password))
    receipt = ROOT / 'docs/verification/research-optimization-20261110' / (username + '.json')
    receipt.write_text(json.dumps(dict(username=username, enabled=True)), 'utf-8')
    try:
        session = client()
        csrf = call(session, 'GET', '/api/auth/csrf').json()
        response = call(session, 'POST', '/api/auth/login', data=dict(username=username, password=password),
                        headers={csrf['headerName']: csrf['token']})
        assert response.status_code == 200, response.status_code
        csrf = call(session, 'GET', '/api/auth/csrf').json()
        session.headers[csrf['headerName']] = csrf['token']
        yield username, session
    finally:
        user = next(u for u in request('GET', '/admin/users') if u['username'] == username)
        request('PUT', '/admin/users/' + username + '/state', dict(version=user['version'], enabled=False))
        receipt.write_text(json.dumps(dict(username=username, enabled=False)), 'utf-8')
