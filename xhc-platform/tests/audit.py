"""Audit acceptance against the isolated local PostgreSQL instance; retains labelled fixtures."""
import json, os, subprocess, uuid
from pathlib import Path
from smoke import ROOT, credentials, client, call, login, check, checks
from access_fixtures import revoked_role_permission

tools=json.loads((ROOT/'.local/tools.json').read_text(encoding='utf-8'))
def sql(query,expect_failure=False):
    env=os.environ.copy();env['PGPASSWORD']=credentials['databaseApp']
    r=subprocess.run([str(Path(tools['postgres'])/'psql.exe'),'-h','127.0.0.1','-p','15432','-U','xhc_app','-d','xhc_enterprise','-v','ON_ERROR_STOP=1','-At','-c',query],env=env,capture_output=True,encoding='utf-8')
    if expect_failure:return r.returncode!=0 and 'Audit events are append-only' in r.stderr
    if r.returncode:raise RuntimeError('Local audit test SQL failed (details withheld)')
    return r.stdout.strip()
def literal(value):return "'"+str(value).replace("'","''")+"'"
def events(response):
    rid=response.headers.get('X-Request-Id')
    check('Request correlation header present',bool(rid))
    return json.loads(sql("SELECT coalesce(json_agg(e ORDER BY e.id),'[]') FROM audit_event e WHERE request_id="+literal(rid)+"::uuid"))
def result(response,outcome,reason=None):
    rows=events(response);last=rows[-1]
    check('Durable attempt and result '+outcome,rows[0]['stage']=='ATTEMPT' and last['outcome']==outcome)
    if reason:check('Safe reason '+reason,last['reason_code']==reason)
    return rows

def main():
    check('Isolated development database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee');prefix='AUDIT-'+uuid.uuid4().hex[:10]
    check('Successful login records verified actor',sql("SELECT actor FROM audit_event WHERE action='auth:login' AND stage='RESULT' AND outcome='SUCCESS' ORDER BY id DESC LIMIT 1")=='employee')
    rows=result(call(employee,'GET','/api/workflow/requests'),'SUCCESS')
    check('Actor organization and roles captured',rows[-1]['actor']=='employee' and rows[-1]['org_id']=='example' and 'EMPLOYEE' in rows[-1]['roles'])
    check('Read result count recorded','returnedCount' in rows[-1]['details'])
    result(call(employee,'GET','/api/admin/audit/events'),'DENIED','ACCESS_DENIED')
    result(call(client(),'GET','/api/admin/audit/events'),'DENIED','AUTHENTICATION_REQUIRED')
    no_csrf=client();no_csrf.cookies.update(admin.cookies)
    result(call(no_csrf,'POST','/api/admin/org',json={'name':prefix,'parentId':'company'}),'DENIED','CSRF_REJECTED')
    failed=client();token=call(failed,'GET','/api/auth/csrf').json();secret='PRIVATE-'+uuid.uuid4().hex
    failed_rows=result(call(failed,'POST','/api/auth/login',data={'username':'employee','password':secret},headers={token['headerName']:token['token']}),'FAILURE','LOGIN_FAILED')
    check('Failed login does not impersonate attempted account',failed_rows[-1]['actor']=='anonymous' and failed_rows[-1]['details']['attemptedAccount']=='employee')
    invalid=call(employee,'POST','/api/workflow/requests',json={'title':'','description':''})
    check('Validation returns 400',invalid.status_code==400);result(invalid,'FAILURE','VALIDATION_FAILED')
    form_id=prefix.lower()
    draft={'name':prefix,'version':0,'rules':[{'type':'input','field':'demo','value':secret,'props':{'password':secret}}],'options':{'token':secret}}
    saved=call(admin,'PUT','/api/admin/forms/'+form_id,json=draft);check('Form saves successfully',saved.status_code==200)
    saved_rows=events(saved);business=next(e for e in saved_rows if e['stage']=='BUSINESS')
    check('Creation captures safe changes',any(c['field']=='version' and c['before'] is None and c['after']==1 for c in business['changes']))
    check('No raw schema persisted in audit',secret not in json.dumps(saved_rows))
    result(call(admin,'PUT','/api/admin/forms/'+form_id,json=draft),'FAILURE','VERSION_OR_STATE_CONFLICT')
    draft.update(version=1,name=prefix+'-updated')
    updated=call(admin,'PUT','/api/admin/forms/'+form_id,json=draft)
    updated_event=next(e for e in events(updated) if e['stage']=='BUSINESS')
    check('Version and name before-after',any(c['field']=='version' and c['before']==1 and c['after']==2 for c in updated_event['changes']) and any(c['field']=='name' and c['before']==prefix for c in updated_event['changes']))
    detail=call(admin,'GET',f"/api/admin/audit/events/{business['id']}")
    check('Detail includes request chain and related history',detail.status_code==200 and len(detail.json()['chain'])==3 and detail.json()['relatedTotal']>=2)
    result(detail,'SUCCESS')
    first=call(admin,'GET','/api/admin/audit/events',params={'pageSize':10}).json()
    boundary=first['snapshot'];fixed={'pageSize':10,'snapshot':boundary,'from':first['from'],'to':first['to']}
    again=call(admin,'GET','/api/admin/audit/events',params=fixed).json()
    second=call(admin,'GET','/api/admin/audit/events',params={**fixed,'page':2}).json()
    check('Audit reads do not disturb current pagination',[e['id'] for e in first['items']]==[e['id'] for e in again['items']] and not ({e['id'] for e in first['items']}&{e['id'] for e in second['items']}))
    filtered=call(admin,'GET','/api/admin/audit/events',params={'outcome':'DENIED','actor':'employee'}).json()
    check('Server filters outcome and actor',filtered['total']>0 and all(e['outcome']=='DENIED' and e['actor']=='employee' for e in filtered['items']))
    for params in [{'page':0},{'pageSize':20},{'from':'2020-01-01T00:00:00Z','to':'2026-01-01T00:00:00Z'},{'outcome':"' OR 1=1--"}]:
        check('Invalid audit filters rejected',call(admin,'GET','/api/admin/audit/events',params=params).status_code==400)
    for permission,path in [('audit:detail',f"/api/admin/audit/events/{business['id']}"),('audit:read','/api/admin/audit/events')]:
        with revoked_role_permission(sql,'ADMIN',permission):
            response=call(admin,'GET',path);check('Revoked '+permission+' enforced immediately',response.status_code==403);result(response,'DENIED')
            if permission=='audit:detail':check('Read permission independent of detail',call(admin,'GET','/api/admin/audit/events').status_code==200)
            else:check('Legacy endpoint cannot bypass audit permission',call(admin,'GET','/api/admin/audit').status_code==403)
    report=call(employee,'POST','/api/activity/events',json={'page':'requests','action':'cancel','control':'cancel','actor':'admin','outcome':'SUCCESS'})
    reported=events(report)[-1]
    check('UI telemetry cannot forge actor or business evidence',report.status_code==200 and reported['actor']=='employee' and reported['trust']=='client_reported' and reported['stage']=='CLIENT')
    check('Arbitrary UI content rejected',call(employee,'POST','/api/activity/events',json={'page':secret,'action':'click','control':'button'}).status_code==400)
    req=call(employee,'POST','/api/workflow/requests',json={'title':prefix,'description':secret});check('Workflow submitted',req.status_code==200)
    request_id=req.json()['id'];task=next(t for t in call(admin,'GET','/api/workflow/tasks').json() if t['id']==request_id)
    done=call(admin,'POST','/api/workflow/tasks/'+task['taskId']+'/complete',json={'approved':True})
    event=next(e for e in events(done) if e['stage']=='BUSINESS')
    check('Workflow transition linked to process and task',event['changes']==[{'field':'status','label':'申请状态','before':'PENDING','after':'APPROVED'}] and event['details']['taskId']==task['taskId'])
    history=call(employee,'GET',f'/api/workflow/requests/{request_id}/history')
    check('Applicant has scoped business history',history.status_code==200 and len(history.json())==2 and all('ip' not in e and 'roles' not in e for e in history.json()))
    private=call(admin,'POST','/api/workflow/requests',json={'title':prefix+'-private','description':'test'}).json()['id']
    check('Other applicant cannot access history',call(employee,'GET',f'/api/workflow/requests/{private}/history').status_code==404)
    # Fault injection is restricted to a unique test form / uniquely labelled test request.
    rollback_title=prefix+'-rollback'
    try:
        sql("CREATE FUNCTION audit_acceptance_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='BUSINESS' AND (NEW.resource_id="+literal(form_id)+" OR (NEW.action='workflow:start' AND EXISTS(SELECT 1 FROM business_request WHERE id=NEW.resource_id AND title="+literal(rollback_title)+"))) THEN RAISE EXCEPTION 'acceptance test'; END IF; RETURN NEW; END $$; CREATE TRIGGER audit_acceptance_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION audit_acceptance_fault()")
        draft.update(version=2,name=prefix+'-must-rollback')
        response=call(admin,'PUT','/api/admin/forms/'+form_id,json=draft)
        check('Audit failure prevents form commit',response.status_code==503 and call(admin,'GET','/api/admin/forms/'+form_id).json()['version']==2)
        result(response,'FAILURE','AUDIT_UNAVAILABLE')
        before_processes=sql('SELECT count(*) FROM act_hi_procinst')
        response=call(employee,'POST','/api/workflow/requests',json={'title':rollback_title,'description':'test'})
        check('Business and Flowable rollback together',response.status_code==503 and sql('SELECT count(*) FROM business_request WHERE title='+literal(rollback_title))=='0' and sql('SELECT count(*) FROM act_hi_procinst')==before_processes)
        result(response,'FAILURE','AUDIT_UNAVAILABLE')
    finally:sql('DROP TRIGGER IF EXISTS audit_acceptance_fault ON audit_event; DROP FUNCTION IF EXISTS audit_acceptance_fault()')
    try:
        sql("CREATE FUNCTION audit_acceptance_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='RESULT' AND ((NEW.action='agent:status' AND NEW.actor='employee') OR NEW.action='auth:login') THEN RAISE EXCEPTION 'acceptance response fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER audit_acceptance_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION audit_acceptance_fault()")
        withheld=call(employee,'GET','/api/agent/status')
        check('Read result withheld when final audit is unavailable',withheld.status_code==503 and 'connected' not in withheld.json())
        incomplete=events(withheld)
        check('Interrupted result remains an honest pending attempt',len(incomplete)==1 and incomplete[0]['outcome']=='PENDING')
        pending=call(admin,'GET','/api/admin/audit/events',params={'outcome':'PENDING','q':withheld.headers['X-Request-Id']}).json()
        check('Pending attempts visible in audit center',pending['total']==1 and pending['items'][0]['id']==incomplete[0]['id'])
        denied_login=client();token=call(denied_login,'GET','/api/auth/csrf').json()
        response=call(denied_login,'POST','/api/auth/login',data={'username':'employee','password':credentials['employee']},headers={token['headerName']:token['token']})
        check('Login session revoked when final audit fails',response.status_code==503 and call(denied_login,'GET','/api/auth/me').status_code==401)
    finally:sql('DROP TRIGGER IF EXISTS audit_acceptance_fault ON audit_event; DROP FUNCTION IF EXISTS audit_acceptance_fault()')
    try:
        sql("CREATE FUNCTION audit_acceptance_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='ATTEMPT' AND NEW.action='form:save' AND NEW.resource_id="+literal(form_id)+" THEN RAISE EXCEPTION 'acceptance preflight fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER audit_acceptance_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION audit_acceptance_fault()")
        response=call(admin,'PUT','/api/admin/forms/'+form_id,json=draft)
        check('Operation blocked before business execution when audit unavailable',response.status_code==503 and call(admin,'GET','/api/admin/forms/'+form_id).json()['version']==2)
    finally:sql('DROP TRIGGER IF EXISTS audit_acceptance_fault ON audit_event; DROP FUNCTION IF EXISTS audit_acceptance_fault()')
    for command in ['UPDATE audit_event SET actor=actor WHERE false','DELETE FROM audit_event WHERE false','TRUNCATE audit_event']:
        check('Append-only blocks '+command.split()[0],sql('BEGIN; '+command+'; ROLLBACK;',expect_failure=True))
    check('Sensitive input absent from all audit data',sql('SELECT count(*) FROM audit_event e WHERE position('+literal(secret)+' in row_to_json(e)::text)>0')=='0')
    enabled=sql("SELECT enabled FROM app_user WHERE username='employee'")=='t'
    try:
        sql("UPDATE app_user SET enabled=false WHERE username='employee'")
        revoked=call(employee,'GET','/api/workflow/requests')
        check('Disabled account loses active session',revoked.status_code==401);result(revoked,'DENIED','ACCOUNT_REVOKED')
    finally:
        if enabled:sql("UPDATE app_user SET enabled=true WHERE username='employee'")
    employee=login('employee')
    logout=call(employee,'POST','/api/auth/logout');rows=result(logout,'SUCCESS')
    check('Logout retains actor identity',rows[-1]['actor']=='employee')
    check('Logout invalidates session',call(employee,'GET','/api/auth/me').status_code==401)
    print(str(len(checks))+' audit checks passed',flush=True)

if __name__=='__main__':
    try:main()
    finally:(ROOT/'docs/verification/audit-acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
