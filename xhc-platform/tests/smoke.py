"""Exercise the actual PostgreSQL-backed HTTP application. Creates labelled test data."""
import json
from pathlib import Path
import sys
import uuid
import requests

sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:18080'
credentials=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf-8'))
checks=[]

def check(name,condition):
    checks.append({'name':name,'passed':bool(condition)})
    print(('PASS ' if condition else 'FAIL ')+name,flush=True)
    if not condition:raise AssertionError(name)

def client():
    session=requests.Session();session.trust_env=False;return session

def call(session,method,path,**kwargs):return session.request(method,BASE+path,timeout=20,**kwargs)

def login(username):
    s=client();token=call(s,'GET','/api/auth/csrf').json()
    r=call(s,'POST','/api/auth/login',data={'username':username,'password':credentials[username]},headers={token['headerName']:token['token']})
    check(username+' login',r.status_code==200)
    token=call(s,'GET','/api/auth/csrf').json();s.headers[token['headerName']]=token['token'];return s

def main():
    anonymous=client()
    check('Database and backend health',call(anonymous,'GET','/actuator/health').json()['status']=='UP')
    check('Anonymous rejected',call(anonymous,'GET','/api/admin/org').status_code==401)
    admin=login('admin');employee=login('employee')
    check('Employee cannot access admin',call(employee,'GET','/api/admin/org').status_code==403)
    check('Employee cannot write organization',call(employee,'POST','/api/admin/org',json={'name':'should-not-exist','parentId':'company'}).status_code==403)
    check('Employee cannot write form configuration',call(employee,'PUT','/api/admin/forms/denied',json={}).status_code==403)
    no_csrf=client();no_csrf.cookies.update(admin.cookies)
    check('CSRF required for mutation',call(no_csrf,'POST','/api/admin/org',json={'name':'should-not-exist','parentId':'company'}).status_code==403)
    units=call(admin,'GET','/api/admin/org')
    check('Organization MyBatis mapping',units.status_code==200 and any(u['id']=='company' and u['parentId'] is None for u in units.json()))
    check('OpenAPI available to admin',call(admin,'GET','/api/openapi').status_code==200)
    check('Workflow deployed',len(call(admin,'GET','/api/admin/workflows').json())>=1)
    check('Agent honestly disconnected',call(employee,'GET','/api/agent/status').json()['connected'] is False)
    check('Blank workflow rejected',call(employee,'POST','/api/workflow/requests',json={'title':'','description':''}).status_code==400)
    prefix='SMOKE-'+str(uuid.uuid4())[:8]
    org=call(admin,'POST','/api/admin/org',json={'name':prefix+'验证部门','parentId':'example'})
    check('Organization creation persisted',org.status_code==200 and any(u['id']==org.json()['id'] for u in call(admin,'GET','/api/admin/org').json()))
    draft={'name':'自动验证表单','version':0,'rules':[{'type':'input','field':'title','title':'申请标题'}],'options':{}}
    form_id=prefix.lower()
    saved=call(admin,'PUT','/api/admin/forms/'+form_id,json=draft)
    check('Form saved as JSONB',saved.status_code==200 and saved.json()['version']==1)
    check('Form reload',call(admin,'GET','/api/admin/forms/'+form_id).json()['rules'][0]['field']=='title')
    check('Concurrent stale form rejected',call(admin,'PUT','/api/admin/forms/'+form_id,json=draft).status_code==409)
    draft['version']=1;draft['name']='自动验证表单已更新'
    check('Form optimistic update',call(admin,'PUT','/api/admin/forms/'+form_id,json=draft).json()['version']==2)
    created_ids=[]
    for approved in [True,False]:
        submitted=call(employee,'POST','/api/workflow/requests',json={'title':prefix+('通过' if approved else '拒绝'),'description':'基础平台自动验证，不是真实业务单据'})
        check('Workflow start '+str(approved),submitted.status_code==200)
        request_id=submitted.json()['id'];created_ids.append(request_id)
        task=next(t for t in call(admin,'GET','/api/workflow/tasks').json() if t['id']==request_id)
        check('Task scoped to assignee '+str(approved),not any(t['id']==request_id for t in call(employee,'GET','/api/workflow/tasks').json()))
        check('Applicant cannot self approve '+str(approved),call(employee,'POST','/api/workflow/tasks/'+task['taskId']+'/complete',json={'approved':True}).status_code==403)
        done=call(admin,'POST','/api/workflow/tasks/'+task['taskId']+'/complete',json={'approved':approved})
        check('Task completion '+str(approved),done.status_code==200)
        result=next(r for r in call(employee,'GET','/api/workflow/requests').json() if r['id']==request_id)
        check('Business result committed '+str(approved),result['status']==('APPROVED' if approved else 'REJECTED'))
        check('Repeated task completion rejected '+str(approved),call(admin,'POST','/api/workflow/tasks/'+task['taskId']+'/complete',json={'approved':approved}).status_code==404)
    check('Own-request data isolation',not any(r['id'] in created_ids for r in call(admin,'GET','/api/workflow/requests').json()))
    events=call(admin,'GET','/api/admin/audit').json()
    check('Business and audit recorded',all(any(e['resource_id']==rid and e['action']=='workflow:start' for e in events) for rid in created_ids))
    check('Logout accepted',call(employee,'POST','/api/auth/logout').status_code==204)
    check('Session invalidated on logout',call(employee,'GET','/api/auth/me').status_code==401)
    (ROOT/'.local/smoke-records.json').write_text(json.dumps({'requests':created_ids,'organization':org.json()['id'],'form':form_id},indent=2),encoding='utf-8')
    print(f'{len(checks)} checks passed',flush=True)

if __name__=='__main__':
    try:main()
    finally:
        (ROOT/'docs/verification').mkdir(parents=True,exist_ok=True)
        (ROOT/'docs/verification/smoke.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False),encoding='utf-8')
