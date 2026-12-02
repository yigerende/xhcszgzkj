"""Verify a real authorized directory import; no invented HR records or fixture deletion."""
import json
from pathlib import Path
from smoke import ROOT, call, login, check, checks
from audit import sql, literal, events

BASE = ROOT / '.local/oa-directory-import-20261110'
OUT = ROOT / 'docs/verification/oa-directory-import'


def main():
    plan = json.loads((BASE / 'import-plan.json').read_text('utf-8'))
    receipt = json.loads((BASE / 'import-manifest.json').read_text('utf-8'))
    session, employee = login('admin'), login('employee')
    path = '/api/portal/' + receipt['portal'] + '/directory/' + receipt['widget']
    def get(url, params=None):
        response = call(session, 'GET', url, params=params)
        assert response.status_code == 200, (url, response.status_code)
        return response.json()
    data = get(path, {'pageSize': 100})
    byid = {r['id']: r for r in data['items']}
    names = {r['username']: r['name'] for r in plan['people']}
    assert data['total'] == len(plan['people']) == len(byid)
    for person in plan['people']:
        row = byid[person['username']]
        assert row['name'] == person['name'] and row['department'] == person['organizationPath'][-1]
        assert row['branch'] == person['organizationPath'][1] and row['positions'] == person['position']
        for key in ['mobile', 'email', 'employeeNo', 'jobTitle', 'jobGrade']:
            assert row[key] == person['contact'][key]
        assert row['manager'] == (names[person['manager']] if person['manager'] else '')
        assert 'phone' not in row and 'location' not in row
    check('All imported directory values equal the reviewed source, only configured columns returned', True)
    pages = [get(path, {'page': page}) for page in [1, 2, 3]]
    check('Real 10-row pages cover all 26 people without duplicates', [len(p['items']) for p in pages] == [10, 10, 6] and len({r['id'] for p in pages for r in p['items']}) == 26)
    for size in [10, 50, 100, 1000]:
        result = get(path, {'pageSize': size})
        assert result['total'] == 26 and result['pageSize'] == size and len(result['items']) <= size
    check('All allowed page sizes and invalid size contract', call(session, 'GET', path, params={'pageSize': 20}).status_code == 400)
    person = next(p for p in plan['people'] if p['contact']['employeeNo'])
    check('Employee-number search returns exactly that person', get(path, {'q': person['contact']['employeeNo']})['items'][0]['id'] == person['username'] and get(path, {'q': person['contact']['employeeNo']})['total'] == 1)
    roots = get(path + '/organizations')
    check('Configured organization roots exclude old demo and test organizations', {r['id'] for r in roots['items']} == set(receipt['directoryRoots']) and get(path, {'organization': 'example'})['total'] == 0 and get(path + '/organizations', {'parent': 'example'})['total'] == 0)
    for root in roots['items']:
        assert get(path, {'organization': root['id']})['total'] == sum(p['organizationPath'][1] == root['name'] for p in plan['people'])
    check('Organization scope includes descendants and exact filtered count', True)
    target = '/api/admin/users/' + person['username'] + '/work-contact'
    contact = get(target)
    # A legacy client updating unchanged original fields must preserve added fields.
    response = call(session, 'PUT', target, json={key: contact.get(key) or '' for key in ['phone', 'email', 'location']} | {'version': contact['version']})
    assert response.status_code == 200
    updated = response.json()
    check('Legacy contact save preserves newer public fields', all(updated[k] == contact[k] for k in ['mobile', 'employeeNo', 'jobTitle', 'jobGrade']))
    chain = events(response)
    business = next(e for e in chain if e['stage'] == 'BUSINESS')
    check('Contact audit records field names, not raw contact data', business['action'] == 'user:work-contact' and business['details'].get('valuesOmitted') is True and person['contact']['mobile'] not in json.dumps(chain))
    invalid = dict(updated, employeeNo='x' * 65)
    check('Invalid metadata rejected without changing contact version', call(session, 'PUT', target, json=invalid).status_code == 400 and get(target)['version'] == updated['version'])
    check('Employee cannot modify another person public contact', call(employee, 'PUT', target, json=updated).status_code == 403)
    before_portals = json.loads((BASE / 'destination-portals-before.json').read_text('utf-8'))
    for pid, original in before_portals.items():
        if pid != receipt['portal']:
            assert get('/api/admin/portals/' + pid) == original
    check('Every other portal configuration and published version unchanged', True)
    current = get('/api/admin/access/options')
    users = {r['username']: r for r in current['users']}
    before = json.loads((BASE / 'users-before.json').read_text('utf-8'))
    changes = [p for p in before['users'] if users.get(p['username']) != p]
    import_requests = {r['requestId'] for r in receipt['requests']}
    for previous in changes:
        current_user = users[previous['username']]
        assert {k for k in previous if previous[k] != current_user[k]} <= {'enabled', 'version'}
        latest = json.loads(sql("SELECT row_to_json(e) FROM (SELECT request_id FROM audit_event WHERE stage='BUSINESS' AND action='user:state' AND resource_id=" + literal(previous['username']) + " ORDER BY id DESC LIMIT 1) e"))
        assert latest['request_id'] not in import_requests
    check('Import preserves existing profiles; concurrent account-state changes have independent audit', True)
    (OUT / 'concurrent-changes.json').write_text(json.dumps({'independentlyChangedAccountCount': len(changes), 'restoredOrOverwritten': False}, indent=2), 'utf-8')
    assert all(users[p['username']]['roles'] == [] for p in plan['people'])
    check('Imported identities receive no automatic business or administrator roles', True)
    for item in receipt['requests']:
        assert item['status'] == 200
        count = sql("SELECT count(*) FROM audit_event WHERE stage='BUSINESS' AND outcome='SUCCESS' AND request_id=" + literal(item['requestId']) + '::uuid')
        assert int(count) >= 1, item['path']
    check('Every import mutation has a durable correlated business audit', True)
    # Re-running the completed import must create nothing and must not republish.
    import subprocess
    count_before = sql('SELECT count(*) FROM app_user')
    published = get('/api/admin/portals/' + receipt['portal'])['publishedVersion']
    result = subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'scripts/import_oa_directory.py'), '--plan', str(BASE / 'import-plan.json'), '--receipt', str(BASE / 'import-manifest.json'), '--company', receipt['company'], '--portal', receipt['portal'], '--apply'], cwd=ROOT, capture_output=True, encoding='utf-8')
    assert result.returncode == 0, 'Idempotent import failed; see local receipt'
    check('Completed import rerun does not duplicate users or republish configuration', sql('SELECT count(*) FROM app_user') == count_before and get('/api/admin/portals/' + receipt['portal'])['publishedVersion'] == published)


if __name__ == '__main__':
    import sys
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        main()
    finally:
        (OUT / 'checks.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), 'utf-8')
