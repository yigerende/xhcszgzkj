"""Directory lifecycle acceptance against the isolated local development instance."""
import json
import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT, call, client, login, check, checks
from audit import sql, literal

tag = 'DIR' + uuid.uuid4().hex[:8]
created = {'users': [], 'units': [], 'positions': [], 'roles': [], 'resources': []}
admin = None

def expect(name, response, status=200):
    check(name, response.status_code == status)
    return response.json()

def request(method, path, body=None, session=None):
    return call(session or admin, method, '/api/admin' + path, **({'json': body} if body is not None else {}))

def user(name):
    return next(u for u in request('GET', '/users').json() if u['username'] == name)

def unit(id):
    return next(u for u in request('GET', '/org').json() if u['id'] == id)

def role(id):
    return next(r for r in request('GET', '/roles').json() if r['code'] == id)

def position(id):
    return next(p for p in request('GET', '/positions').json() if p['id'] == id)

def org(name, parent='company'):
    result = expect('Create organization', request('POST', '/org', {'name': name, 'parentId': parent}))
    created['units'].append(result['id'])
    return result['id']

def employee_login(name, password):
    session = client()
    token = call(session, 'GET', '/api/auth/csrf').json()
    result = call(session, 'POST', '/api/auth/login', data={'username': name, 'password': password}, headers={token['headerName']: token['token']})
    check('New employee can log in', result.status_code == 200)
    token = call(session, 'GET', '/api/auth/csrf').json()
    session.headers[token['headerName']] = token['token']
    return session

def permissions(session):
    return call(session, 'GET', '/api/auth/me').json().get('permissions', [])

def grant(resource, subject_type, subject_id):
    query = "INSERT INTO access_resource(id,name,kind) VALUES (" + literal(resource) + ',' + literal(resource) + ",'FUNCTION');"
    query += "INSERT INTO access_rule(resource_id,subject_type,subject_id,include_descendants) VALUES (" + literal(resource) + ',' + literal(subject_type) + ',' + literal(subject_id) + ',' + ('true' if subject_type == 'DEPARTMENT' else 'false') + ');'
    sql(query)
    created['resources'].append(resource)

def main():
    global admin
    check('Isolated database', sql("SELECT current_database()||':'||inet_server_port()") == 'xhc_enterprise:15432')
    admin = login('admin')
    employee = login('employee')
    parent = org(tag + '父部门')
    child = org(tag + '子部门', parent)
    other = org(tag + '接收部门')
    expect('Duplicate sibling name rejected', request('POST', '/org', {'name': tag + '子部门', 'parentId': parent}), 409)
    expect('Cyclic organization rejected', request('PUT', '/org/' + parent, {**unit(parent), 'parentId': child}), 409)
    expect('Root cannot be disabled', request('PUT', '/org/company', {**unit('company'), 'enabled': False}), 409)
    job = expect('Create position', request('POST', '/positions', {'name': tag + '岗位', 'orgId': child}))['id']
    created['positions'].append(job)
    rid = tag.upper()
    expect('Create role', request('POST', '/roles', {'code': rid, 'name': tag + '角色', 'description': '隔离验收'}))
    created['roles'].append(rid)
    expect('Duplicate role rejected', request('POST', '/roles', {'code': rid, 'name': '重复', 'description': ''}), 409)
    name = tag.lower()
    password = secrets.token_urlsafe(18)
    draft = {'username': name, 'displayName': tag + '员工', 'orgId': child, 'securityLevel': 35, 'roles': ['EMPLOYEE', rid], 'positions': [job], 'password': password}
    expect('Create employee and memberships', request('POST', '/users', draft))
    created['users'].append(name)
    expect('Duplicate username case-insensitive', request('POST', '/users', {**draft, 'username': name.upper()}), 409)
    expect('Employee cannot create account', request('POST', '/users', {**draft, 'username': name + 'x'}, employee), 403)
    expect('Employee cannot reset administrator', request('PUT', '/users/admin/password', {'password': password, 'version': 1}, employee), 403)
    expect('Employee cannot create role', request('POST', '/roles', {'code': rid + 'X', 'name': '禁止', 'description': ''}, employee), 403)
    no_csrf = client()
    no_csrf.cookies.update(admin.cookies)
    expect('CSRF required for personnel write', request('POST', '/users', {**draft, 'username': name + 'z'}, no_csrf), 403)
    expect('Oversized BCrypt UTF-8 value rejected', request('PUT', '/users/' + name + '/password', {'password': '密' * 25, 'version': 1}), 400)
    session = employee_login(name, password)
    role_resource = 'directory:' + name + '_role'
    position_resource = 'directory:' + name + '_position'
    org_resource = 'directory:' + name + '_org'
    grant(role_resource, 'ROLE', rid)
    grant(position_resource, 'POSITION', job)
    grant(org_resource, 'DEPARTMENT', parent)
    check('Role position and organization grants effective', {role_resource, position_resource, org_resource} <= set(permissions(session)))
    expect('Disable assigned role', request('PUT', '/roles/' + rid, {**role(rid), 'enabled': False}))
    check('Disabled role revokes grant in existing session', role_resource not in permissions(session))
    expect('Disabled role cannot be newly assigned', request('PUT', '/access/users/' + name, {'orgId': child, 'securityLevel': 35, 'version': user(name)['version'], 'roles': ['EMPLOYEE', rid], 'positions': [job]}), 400)
    expect('Re-enable role', request('PUT', '/roles/' + rid, {**role(rid), 'enabled': True}))
    check('Re-enabled role restores grant', role_resource in permissions(session))
    expect('Disable position', request('PUT', '/positions/' + job, {**position(job), 'enabled': False}))
    check('Disabled position revokes grant in existing session', position_resource not in permissions(session))
    expect('Enable and rename position', request('PUT', '/positions/' + job, {**position(job), 'name': tag + '岗位已更新', 'enabled': True}))
    expect('Move department to new parent', request('PUT', '/org/' + child, {**unit(child), 'parentId': other}))
    check('Organization move refreshes descendant grant', org_resource not in permissions(session))
    impact = expect('Read department impact', request('GET', '/org/' + child + '/impact'))
    check('Impact includes people and positions', impact['activeUsers'] == 1 and impact['activePositions'] == 1 and impact['blocked'])
    expect('Occupied department cannot be disabled', request('PUT', '/org/' + child, {**unit(child), 'enabled': False}), 409)
    edit = {'displayName': tag + '员工已更新', 'orgId': child, 'securityLevel': 65, 'version': user(name)['version'], 'roles': ['EMPLOYEE', rid], 'positions': [job]}
    expect('Edit employee details', request('PUT', '/users/' + name, edit))
    check('Identity refreshed in existing session', call(session, 'GET', '/api/auth/me').json()['securityLevel'] == 65)
    expect('Stale user edit rejected', request('PUT', '/users/' + name, edit), 409)
    payload = {**edit, 'version': user(name)['version']}
    def concurrent(i):
        connection = client()
        connection.cookies.update(admin.cookies)
        connection.headers.update(admin.headers)
        return request('PUT', '/users/' + name, {**payload, 'displayName': tag + '并发' + str(i)}, connection).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(concurrent, range(2)))
    check('Concurrent edit has exactly one winner', sorted(statuses) == [200, 409])
    new_password = secrets.token_urlsafe(18)
    expect('Reset password', request('PUT', '/users/' + name + '/password', {'version': user(name)['version'], 'password': new_password}))
    check('Reset revokes previous session', call(session, 'GET', '/api/auth/me').status_code == 401)
    session = employee_login(name, new_password)
    expect('Disable idle employee', request('PUT', '/users/' + name + '/state', {'version': user(name)['version'], 'enabled': False}))
    check('Disable revokes previous session', call(session, 'GET', '/api/auth/me').status_code == 401)
    expect('Re-enable employee', request('PUT', '/users/' + name + '/state', {'version': user(name)['version'], 'enabled': True}))
    check('Re-enable cannot revive old session', call(session, 'GET', '/api/auth/me').status_code == 401)
    session = employee_login(name, new_password)
    submitted = expect('Employee starts real workflow', call(session, 'POST', '/api/workflow/requests', json={'title': tag + '停用检查', 'description': '验收测试，保留业务和审计证据'}))
    impact = expect('Read employee pending impact', request('GET', '/users/' + name + '/impact'))
    check('Pending request blocks offboarding', impact['pendingRequests'] == 1 and impact['blocked'])
    expect('Cannot disable with pending request', request('PUT', '/users/' + name + '/state', {'version': user(name)['version'], 'enabled': False}), 409)
    task = next(t for t in call(admin, 'GET', '/api/workflow/tasks').json() if t['id'] == submitted['id'])
    expect('Complete acceptance request', call(admin, 'POST', '/api/workflow/tasks/' + task['taskId'] + '/complete', json={'approved': True}))
    expect('Cannot disable own account', request('PUT', '/users/admin/state', {'version': user('admin')['version'], 'enabled': False}), 409)
    expect('Cannot disable administrator recovery role', request('PUT', '/roles/ADMIN', {**role('ADMIN'), 'enabled': False}), 409)
    before = user(name)
    try:
        sql("CREATE FUNCTION directory_acceptance_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='BUSINESS' AND NEW.action='user:update' AND NEW.resource_id=" + literal(name) + " THEN RAISE EXCEPTION 'directory fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER directory_acceptance_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION directory_acceptance_fault()")
        expect('Audit failure rejects personnel edit', request('PUT', '/users/' + name, {**edit, 'version': before['version'], 'displayName': tag + '不应保存'}), 503)
        check('Audit failure rolls back profile and membership', user(name) == before)
    finally:
        sql('DROP TRIGGER IF EXISTS directory_acceptance_fault ON audit_event; DROP FUNCTION IF EXISTS directory_acceptance_fault()')
    event_rows = json.loads(sql("SELECT coalesce(json_agg(e),'[]') FROM audit_event e WHERE resource_id=" + literal(name)))
    actions = {e['action'] for e in event_rows if e['stage'] == 'BUSINESS'}
    check('Personnel writes have business audit', {'user:create', 'user:update', 'user:password', 'user:state'} <= actions)
    check('Audit excludes passwords and hashes', password not in json.dumps(event_rows) and new_password not in json.dumps(event_rows) and '$2a$' not in json.dumps(event_rows))
    expect('Disable completed employee', request('PUT', '/users/' + name + '/state', {'version': user(name)['version'], 'enabled': False}))
    expect('Disable position before department', request('PUT', '/positions/' + job, {**position(job), 'enabled': False}))
    expect('Disable department preserving history', request('PUT', '/org/' + child, {**unit(child), 'enabled': False}))
    expect('No child under disabled department', request('POST', '/org', {'name': tag + '不应创建', 'parentId': child}), 400)
    expect('No position under disabled department', request('POST', '/positions', {'name': tag + '不应创建', 'orgId': child}), 400)
    expect('No enabling employee in disabled department', request('PUT', '/users/' + name + '/state', {'version': user(name)['version'], 'enabled': True}), 400)
    check('Historical workflow remains available', call(admin, 'GET', '/api/workflow/requests/' + submitted['id'] + '/history').status_code == 200)
    print(str(len(checks)) + ' directory checks passed', flush=True)

if __name__ == '__main__':
    try:
        main()
    finally:
        for rid in created['resources']:
            sql('BEGIN; DELETE FROM access_rule WHERE resource_id=' + literal(rid) + '; DELETE FROM access_resource WHERE id=' + literal(rid) + '; COMMIT;')
        out = ROOT / 'docs/verification/directory'
        out.mkdir(parents=True, exist_ok=True)
        (out / 'acceptance.json').write_text(json.dumps({'checks': checks, 'fixtures': created}, ensure_ascii=False, indent=2), encoding='utf-8')
