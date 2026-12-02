"""Explicit local directory import from a reviewed normalized JSON plan.

No remote credentials, database writes, guessed HR facts, or automatic role grants.
Source data and resumable receipts must live in the ignored .local folder.
"""
import argparse
import copy
import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from smoke import call, login


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--company', required=True)
    parser.add_argument('--portal', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    local = (ROOT / '.local').resolve()
    assert args.plan.resolve().is_relative_to(local) and args.receipt.resolve().is_relative_to(local)
    plan = json.loads(args.plan.read_text('utf-8'))
    people = plan['people']
    assert len(people) == plan['expectedPeople']
    assert len({p['username'].lower() for p in people}) == len(people)
    if not args.apply:
        print(json.dumps({'people': len(people), 'organizations': len(plan['organizations']) - 1, 'exceptions': len(plan['exceptions']), 'apply': False}))
        return
    session = login('admin')
    receipt = json.loads(args.receipt.read_text('utf-8')) if args.receipt.exists() else dict(source=plan['source'], company=args.company, portal=args.portal, users=[], organizations=[], positions=[], requests=[], exceptions=plan['exceptions'])
    assert receipt['source'] == plan['source'] and receipt['company'] == args.company and receipt['portal'] == args.portal

    def save():
        args.receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), 'utf-8')

    def api(method, path, body=None):
        response = call(session, method, path, **({'json': body} if body is not None else {}))
        if method != 'GET':
            receipt['requests'].append(dict(method=method, path=path, status=response.status_code, requestId=response.headers.get('X-Request-Id')))
            save()
        if response.status_code != 200:
            raise RuntimeError(f'{method} {path}: HTTP {response.status_code}; import receipt retained, no automatic rollback')
        return response.json()

    existing = api('GET', '/api/admin/access/options')
    users = {u['username']: u for u in existing['users']}
    previous_users = set(receipt['users'])
    for person in people:
        if person['username'] in users and person['username'] not in previous_users:
            raise RuntimeError('Destination username already exists outside this import; reconcile before proceeding')
        if person['username'] not in users and any(u['displayName'] == person['name'] for u in existing['users']):
            raise RuntimeError('Destination already contains a person with this name; reconcile before proceeding')
    before_path = args.receipt.with_name('destination-portals-before.json')
    if not before_path.exists():
        listed = api('GET', '/api/admin/portals?pageSize=100')
        before = {p['id']: api('GET', '/api/admin/portals/' + p['id']) for p in listed['items']}
        before_path.write_text(json.dumps(before, ensure_ascii=False, indent=2), 'utf-8')
    units = api('GET', '/api/admin/org')
    root = next(u for u in units if u['id'] == args.company)
    assert root['kind'] == 'COMPANY' and root['enabled']
    paths = {(plan['companyName'],): args.company}
    for org in plan['organizations'][1:]:
        path = tuple(org['path'])
        parent = paths[path[:-1]]
        matches = [u for u in units if u['parentId'] == parent and u['name'] == path[-1]]
        if matches:
            assert len(matches) == 1 and matches[0]['enabled'] and matches[0]['kind'] == org['kind']
            unit = matches[0]
        else:
            created = api('POST', '/api/admin/org', dict(name=path[-1], parentId=parent, kind=org['kind']))
            unit = dict(id=created['id'], name=path[-1], parentId=parent, kind=org['kind'], enabled=True)
            units.append(unit)
            receipt['organizations'].append(created['id'])
            save()
        paths[path] = unit['id']
    receipt['pathMap'] = {' / '.join(p): v for p, v in paths.items()}
    save()
    positions = api('GET', '/api/admin/positions')
    position_map = {}
    for person in people:
        org = paths[tuple(person['organizationPath'])]
        key = (org, person['position'])
        if not key[1] or key in position_map:
            continue
        matches = [p for p in positions if p['orgId'] == org and p['name'] == key[1] and p['enabled']]
        if matches:
            assert len(matches) == 1
            position = matches[0]
        else:
            position = api('POST', '/api/admin/positions', dict(name=key[1], orgId=org))
            receipt['positions'].append(position['id'])
            save()
        position_map[key] = position['id']
    print('Organization and positions ready', flush=True)
    for index, person in enumerate(people, 1):
        username = person['username']
        org = paths[tuple(person['organizationPath'])]
        if username not in users:
            api('POST', '/api/admin/users', dict(username=username, displayName=person['name'], orgId=org, securityLevel=0, roles=[], positions=[position_map[(org, person['position'])]] if person['position'] else [], password=secrets.token_urlsafe(36)))
            receipt['users'].append(username)
            save()
        before = api('GET', '/api/admin/users/' + username + '/work-contact')
        expected = person['contact']
        if any((before.get(key) or '') != value for key, value in expected.items()):
            current = api('PUT', '/api/admin/users/' + username + '/work-contact', dict(version=before['version'], **expected))
            assert all((current.get(key) or '') == value for key, value in expected.items())
        print(f'Contacts imported {index}/{len(people)}', flush=True)
    relations = {u['username']: u for u in api('GET', '/api/admin/reporting-relations')['users']}
    for person in people:
        current = relations[person['username']]
        if current['manager_username'] != person['manager']:
            result = api('PUT', '/api/admin/reporting-relations/users/' + person['username'], dict(version=current['version'], person=person['manager']))
            current.update(version=result['version'], manager_username=person['manager'])

    portal = api('GET', '/api/admin/portals/' + args.portal)
    config = copy.deepcopy(portal['configuration'])
    widgets = [w for w in config['widgets'] if w['type'] == 'directory']
    assert len(widgets) == 1
    widget = widgets[0]
    widget['directoryFields'] = ['department', 'branch', 'mobile', 'positions', 'email', 'employeeNo', 'manager', 'jobTitle', 'jobGrade']
    widget['directoryRoots'] = [paths[tuple(o['path'])] for o in plan['organizations'] if len(o['path']) == 2]
    if config != portal['configuration']:
        portal = api('PUT', '/api/admin/portals/' + args.portal, dict(version=portal['version'], configuration=config))
        portal = api('POST', '/api/admin/portals/' + args.portal + '/publish', dict(version=portal['version']))
    receipt['portalPublishedVersion'] = portal['publishedVersion']
    receipt['widget'] = widget['id']
    receipt['directoryRoots'] = widget['directoryRoots']
    receipt['importComplete'] = True
    save()
    print('Directory import complete; receipt contains exact IDs and audit request IDs', flush=True)


if __name__ == '__main__':
    main()
