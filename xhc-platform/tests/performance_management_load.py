"""Short local performance reads with real policy/audit and restored fixture users."""
import json
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from smoke import ROOT, call, client, credentials, login

OUT = ROOT / 'docs/verification/performance-management'
STATE = ROOT / '.local/performance-management-load-state.json'
PORTAL = json.loads((ROOT / '.local/performance-configuration.json').read_text('utf-8'))['portal']
ROUTES = [
    ('goals', '/models/pm_goal/records?pageSize=10'),
    ('results', '/models/pm_result/records?pageSize=10'),
    ('templates', '/models/pm_template/records?pageSize=10'),
    ('progress', f'/portal/{PORTAL}/analytics/progress?from=2026-01-01&to=2026-12-31'),
    ('department-score', f'/portal/{PORTAL}/analytics/department_score?from=2026-01-01&to=2026-12-31'),
]


def stats(events):
    times = sorted(e['ms'] for e in events)
    return dict(requests=len(times), failures=sum(e['status'] != 200 for e in events),
                p50_ms=times[len(times)//2], p95_ms=times[min(len(times)-1, int(len(times)*.95))], max_ms=max(times))


def timed(s, index):
    kind, path = ROUTES[index % len(ROUTES)]
    start = time.monotonic()
    status, error = 0, ''
    try:
        r = call(s, 'GET', '/api' + path)
        status = r.status_code
    except Exception as exc:
        error = type(exc).__name__
    return dict(kind=kind, status=status, error=error, ms=round((time.monotonic()-start)*1000, 2))


def burst():
    credentials['demo_manager'] = 'admin'
    s = login('demo_manager')
    for i in range(10):
        assert timed(s, i)['status'] == 200
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=50) as pool:
        events = list(pool.map(lambda i: timed(s, i), range(250)))
    result = dict(kind='Same single identity/session, 50 concurrent requests, warmed local backend; not 50 people',
                  **stats(events), elapsed_seconds=round(time.monotonic()-start, 2), rows=events)
    (OUT / 'read-concurrency-after.json').write_text(json.dumps(result, indent=2), 'utf-8')
    print(json.dumps({k:v for k,v in result.items() if k != 'rows'}), flush=True)
    assert result['failures'] == 0


def people():
    retained = json.loads((ROOT / '.local/performance-state.json').read_text('utf-8'))
    assert retained.get('cleaned') and len(retained['users']) == 50
    a = login('admin')
    def profiles():
        r = call(a, 'GET', '/api/admin/users');r.raise_for_status()
        return {u['username']:u for u in r.json()}
    initial = profiles()
    assert all(not initial[u]['enabled'] for u in retained['users'])
    changed = []
    def persist(restored=False):
        STATE.write_text(json.dumps(dict(users={u:initial[u] for u in changed}, restored=restored), ensure_ascii=False, indent=2), 'utf-8')
    def access(user, profile, roles):
        call(a, 'PUT', '/api/admin/access/users/'+user, json=dict(version=profile['version'],
             orgId=profile['orgId'], securityLevel=profile['securityLevel'], roles=roles, positions=profile['positionIds'])).raise_for_status()
    try:
        for user in retained['users']:
            changed.append(user);persist()
            access(user, initial[user], list(dict.fromkeys(initial[user]['roleIds']+['PM_EXECUTIVE'])))
        current = profiles()
        for user in changed:
            call(a, 'PUT', '/api/admin/users/'+user+'/state', json=dict(version=current[user]['version'], enabled=True)).raise_for_status()
        def authenticate(user):
            s = client();token=call(s,'GET','/api/auth/csrf').json()
            call(s,'POST','/api/auth/login',data=dict(username=user,password=retained['password']),headers={token['headerName']:token['token']}).raise_for_status()
            return s
        with ThreadPoolExecutor(max_workers=10) as pool:
            sessions = list(pool.map(authenticate, changed))
        for i in range(5):
            assert timed(sessions[0], i)['status'] == 200
        events, lock = [], threading.Lock()
        barrier = threading.Barrier(50)
        epoch = time.monotonic()
        print('50 isolated users: 10 seconds warmup + 60 seconds measured reads; current policy and audit enabled.', flush=True)
        def worker(i):
            rng=random.Random(i);barrier.wait(timeout=20);cycle=i
            while time.monotonic()-epoch < 70:
                at=time.monotonic()-epoch
                event=timed(sessions[i],cycle);cycle+=1
                with lock:events.append(dict(**event, at=round(at,2)))
                time.sleep(rng.uniform(1,2))
        with ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(worker,range(50)))
        measured=[e for e in events if e['at']>=10]
        result=dict(identities=50,warmup_seconds=10,measurement_seconds=60,think_time_seconds=[1,2],
                    **stats(measured), total_requests=len(events),
                    groups={kind:stats([e for e in measured if e['kind']==kind]) for kind,_ in ROUTES},
                    scope='Local short read-only backend regression on current small data volume, not production mixed load or 50 browser rendering acceptance', events=events)
        (OUT/'load-50-identities.json').write_text(json.dumps(result,indent=2),'utf-8')
        print(json.dumps({k:v for k,v in result.items() if k!='events'}),flush=True)
        assert all(e['status']==200 for e in events)
    finally:
        current=profiles()
        for user in changed:
            if current[user]['enabled']:
                call(a,'PUT','/api/admin/users/'+user+'/state',json=dict(version=current[user]['version'],enabled=False)).raise_for_status()
        current=profiles()
        for user in changed:
            access(user,current[user],initial[user]['roleIds'])
        final=profiles()
        assert all(not final[u]['enabled'] and set(final[u]['roleIds'])==set(initial[u]['roleIds']) and final[u]['orgId']==initial[u]['orgId'] and final[u]['positionIds']==initial[u]['positionIds'] for u in changed)
        persist(True)
        print('All fixture accounts disabled and original roles restored. No business fixtures created.',flush=True)


if __name__ == '__main__':
    burst() if '--burst' in sys.argv else people()
