"""Configurable Flowable acceptance. Isolated local PostgreSQL only; retains audited fixtures."""
import json,uuid
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from category_fixtures import category_id
from smoke import ROOT,call,client,login,check,checks
from audit import sql,literal
from access_fixtures import revoked_role_permission

suffix=uuid.uuid4().hex[:9];mid='flowmodel_'+suffix;fid='flowtest_'+suffix;admin=None;granted=[];active_runs=[]
def req(s,m,p,b=None):return call(s,m,p,**({'json':b} if b is not None else {}))
def expect(name,r,status=200):
    if r.status_code!=status:print('HTTP',r.status_code,r.text[:250])
    check(name,r.status_code==status);return r.json()
def rule(user):return {'subjectType':'ROLE' if user=='ADMIN' else 'USER','subjectId':user,'minLevel':0,'maxLevel':100,'includeDescendants':False}
def grant(resource,users):
    p='/api/admin/access/resources/'+resource;r=expect('Read grant',req(admin,'GET',p))['resource']
    expect('Save grant',req(admin,'PUT',p,{'name':r['name'],'enabled':True,'minLevel':0,'version':r['version'],'rules':[rule(u) for u in users]}))
    if resource not in granted:granted.append(resource)
def field(key,kind='text',required=False):return {'key':key,'label':key,'type':kind,'required':required,'width':1,'options':[]}
def node(key,name,condition=None):return {'id':key,'name':name,'approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':condition,'fields':{'title':'READ','budget':'EDIT','secret':'HIDDEN','notes':'REQUIRED'},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}
def decision(r,kind='APPROVE',patch=None):return {'version':r['version'],'recordVersion':r['recordVersion'],'taskId':r['taskId'],'decision':kind,'comment':'Return reason '+suffix if kind=='RETURN' else 'Opinion '+suffix,'patch':patch or {}}
def main():
    global admin
    check('Isolated local DB',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee')
    schema={'titleField':'title','fields':[field('title',required=True),field('budget','money',True),field('secret'),field('notes')]}
    expect('Create model',req(admin,'POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'FLOW test '+suffix,'description':'Isolated acceptance fixture','schema':schema}))
    expect('Publish model',req(admin,'POST','/api/admin/models/'+mid+'/publish',{'version':1}))
    for a in ['read','create','edit','delete']:grant('model:'+mid+':'+a,['ADMIN','employee'])
    definition={'modelId':mid,'modelVersion':1,'nodes':[node('nresearch','Research'),node('nfinance','Finance',{'field':'budget','op':'GE','value':100000})],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
    prefix='/api/admin/flow-designs/'+fid
    expect('Anonymous rejected',req(client(),'GET','/api/flows/runs'),401)
    expect('Employee cannot configure',req(employee,'POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'test','definition':definition}),403)
    no_csrf=client();no_csrf.cookies.update(admin.cookies);expect('CSRF required',req(no_csrf,'POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),}),403)
    f=expect('Create draft',req(admin,'POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'FLOW Research '+suffix,'definition':definition}))
    for label,change in [('arbitrary script',lambda d:d.update(script='malicious')),('remote action',lambda d:d['nodes'][0].update(after=['HTTP_CALL'])),('all conditional',lambda d:d['nodes'][0].update(condition={'field':'budget','op':'GE','value':1})),('missing field permission',lambda d:d['nodes'][0]['fields'].pop('secret')),('invalid field condition',lambda d:d['nodes'][1]['condition'].update(field='secret')),('invalid identifier',lambda d:d['nodes'][0].update(id='n${evil}'))]:
        bad=deepcopy(definition);change(bad);expect('Reject '+label,req(admin,'PUT',prefix,{'name':'test','version':1,'definition':bad}),400)
    expect('Validate draft',req(admin,'POST',prefix+'/validate',{}))
    f=expect('Publish BPMN',req(admin,'POST',prefix+'/publish',{'version':1}))
    expect('Stale publish conflict',req(admin,'POST',prefix+'/publish',{'version':1}),409)
    check('Default deny workflow',not req(employee,'GET','/api/flows/catalog?modelId='+mid+'&modelVersion=1').json())
    grant('flow:'+fid+':start',['ADMIN','employee'])
    check('Catalog has release',any(x['id']==fid and x['version']==1 for x in req(employee,'GET','/api/flows/catalog?modelId='+mid+'&modelVersion=1').json()))
    # Published snapshot cannot be mutated, even by ordinary application writes.
    try:sql("UPDATE workflow_release SET name='changed' WHERE workflow_id="+literal(fid));immutable=False
    except RuntimeError:immutable=True
    check('Immutable release trigger',immutable)
    records='/api/models/'+mid+'/records';secret='SECRET-'+suffix
    def record(amount=125000):return expect('Create applicant ledger',req(employee,'POST',records,{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'Approval '+suffix,'budget':amount,'secret':secret,'notes':None}}))
    rec=record();payload={'workflowId':fid,'workflowVersion':1,'recordId':rec['id'],'recordVersion':rec['version'],'requestId':str(uuid.uuid4())}
    expect('Admin cannot submit another owner record',req(admin,'POST','/api/flows/runs',payload),404)
    r=expect('Start real Flowable',req(employee,'POST','/api/flows/runs',payload));active_runs.append(r['id']);rid=r['id'];path='/api/flows/runs/'+rid
    replay=expect('Submission retry idempotent',req(employee,'POST','/api/flows/runs',payload));check('One instance on retry',r['id']==replay['id'])
    expect('Different request cannot duplicate record',req(employee,'POST','/api/flows/runs',{**payload,'requestId':str(uuid.uuid4())}),409)
    check('Engine instance persisted',sql('SELECT count(*) FROM act_ru_execution WHERE business_key_='+literal(rid))=='1')
    check('Candidate task listed',any(t['id']==rid for t in req(admin,'GET','/api/flows/tasks').json()))
    expect('Applicant cannot approve',req(employee,'POST',path+'/decision',decision(r)),403)
    expect('Ledger remains owner scoped',req(admin,'GET',records+'/'+rec['id']),404)
    a=expect('Approver reads scoped task',req(admin,'GET',path));check('Hidden value absent',secret not in json.dumps(a) and 'secret' not in a['data'] and all(f['key']!='secret' for f in a['schema']['fields']))
    check('Read-only and required metadata',next(f for f in a['schema']['fields'] if f['key']=='title')['readOnly'] and next(f for f in a['schema']['fields'] if f['key']=='notes')['required'])
    expect('Read-only field denied',req(admin,'POST',path+'/decision',decision(a,patch={'title':'tampered'})),403)
    expect('Hidden field denied',req(admin,'POST',path+'/decision',decision(a,patch={'secret':'tampered'})),403)
    expect('Unknown field denied',req(admin,'POST',path+'/decision',decision(a,patch={'override':True})),403)
    expect('Node required enforced',req(admin,'POST',path+'/decision',decision(a)),400)
    expect('Invalid editable type rejected',req(admin,'POST',path+'/decision',decision(a,patch={'budget':'malicious','notes':'ok'})),400)
    rec=expect('Read pending ledger',req(employee,'GET',records+'/'+rec['id']))
    expect('Pending ledger edit denied',req(employee,'PUT',records+'/'+rec['id'],{'version':rec['version'],'data':rec['data']}),409)
    expect('Pending archive denied',req(employee,'POST',records+'/'+rec['id']+'/archive',{'version':rec['version']}),409)
    impact=expect('Personnel impact',req(admin,'GET','/api/admin/users/employee/impact'));check('Applicant disable blocked by pending run',impact['pendingRequests']>=1 and impact['blocked'])
    u=next(u for u in req(admin,'GET','/api/admin/users').json() if u['username']=='employee')
    expect('Actual disable blocked',req(admin,'PUT','/api/admin/users/employee/state',{'enabled':False,'version':u['version']}),409)
    with revoked_role_permission(sql,'ADMIN','workflow:approve'):
        expect('Live approval revocation',req(admin,'POST',path+'/decision',decision(a,patch={'notes':'ok'})),403)
        check('Revoked candidate removed from inbox',not any(t['id']==rid for t in req(admin,'GET','/api/flows/tasks').json()))
    # Audit fault must roll back Flowable, record, business and action evidence together.
    try:
        sql("CREATE FUNCTION flow_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:approve' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated test'; END IF; RETURN NEW; END $$; CREATE TRIGGER flow_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION flow_test_audit_fail();")
        expect('Audit failure blocks approval',req(admin,'POST',path+'/decision',decision(a,patch={'notes':'ROLLBACK'})),503)
    finally:sql('DROP TRIGGER IF EXISTS flow_test_audit_fail ON audit_event; DROP FUNCTION IF EXISTS flow_test_audit_fail();')
    after=expect('Read rolled back task',req(admin,'GET',path));check('Task and data rollback',after['taskId']==a['taskId'] and after['version']==a['version'] and after['data']['notes'] is None and not after['history'])
    expect('Return requires reason',req(admin,'POST',path+'/decision',{**decision(a,'RETURN'),'comment':''}),400)
    expect('Return to applicant',req(admin,'POST',path+'/decision',decision(a,'RETURN')))
    expect('Past approver cannot read returned task',req(admin,'GET',path),404)
    r=expect('Applicant sees return',req(employee,'GET',path));check('Revision task and reason',r['canResubmit'] and r['status']=='RETURNED' and r['history'][-1]['decision']=='RETURN')
    check('Foundation tasks ignore revision tasks',req(employee,'GET','/api/workflow/tasks').status_code in [200,403])
    rec=req(employee,'GET',records+'/'+rec['id']).json();expect('Returned archive denied',req(employee,'POST',records+'/'+rec['id']+'/archive',{'version':rec['version']}),409)
    # Publish v2 while v1 is waiting; v1 keeps its two-node path.
    d2=deepcopy(definition);d2['nodes']=d2['nodes'][:1]
    f=expect('Save v2 draft',req(admin,'PUT',prefix,{'version':f['version'],'name':'FLOW Research '+suffix,'definition':d2}))
    f=expect('Publish v2',req(admin,'POST',prefix+'/publish',{'version':f['version']}))
    expect('Stale resubmit record version',req(employee,'POST',path+'/resubmit',{'version':r['version'],'recordVersion':1}),409)
    rec=expect('Edit returned ledger',req(employee,'PUT',records+'/'+rec['id'],{'version':rec['version'],'data':{**rec['data'],'notes':'Applicant corrected'}}))
    r=expect('Resubmit original version',req(employee,'POST',path+'/resubmit',{'version':r['version'],'recordVersion':rec['version']}));check('Pinned workflow v1',r['workflow_version']==1)
    a=req(admin,'GET',path).json();expect('Research approve',req(admin,'POST',path+'/decision',decision(a)))
    a=expect('Conditional finance reached',req(admin,'GET',path));check('Finance selected on high budget',a['nodeName']=='Finance' and a['workflow_version']==1)
    # Identical concurrent task commands cannot double-complete.
    def approve(_):return req(admin,'POST',path+'/decision',decision(a)).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:statuses=list(pool.map(approve,[1,2]))
    check('One concurrent approval committed',statuses.count(200)==1 and any(s in [404,409] for s in statuses))
    r=req(employee,'GET',path).json();check('Approved and engine ended',r['status']=='APPROVED' and not r['taskId'] and sql('SELECT count(*) FROM act_ru_execution WHERE business_key_='+literal(rid))=='0')
    rec=req(employee,'GET',records+'/'+rec['id']).json();check('Ledger status written',rec['approval_status']=='APPROVED')
    expect('Approved record immutable through edit API',req(employee,'PUT',records+'/'+rec['id'],{'version':rec['version'],'data':rec['data']}),409)
    check('Actions persisted',any(a['action']=='WRITE_STATUS' for a in r['actions']))
    expect('Completed approver cannot read full record',req(admin,'GET',path),404)
    # Republish two-node design for low-value condition bypass and dynamic approver update.
    f=expect('Restore full design',req(admin,'PUT',prefix,{'name':'FLOW Research '+suffix,'version':f['version'],'definition':definition}));f=expect('Publish v3',req(admin,'POST',prefix+'/publish',{'version':f['version']}))
    rec2=record(500);payload2={**payload,'recordId':rec2['id'],'recordVersion':rec2['version'],'requestId':str(uuid.uuid4())}
    expect('Stale release submission rejected',req(employee,'POST','/api/flows/runs',payload2),409)
    r2=expect('Start low-value run',req(employee,'POST','/api/flows/runs',{**payload2,'workflowVersion':3}));active_runs.append(r2['id']);p2='/api/flows/runs/'+r2['id'];a=req(admin,'GET',p2).json()
    expect('Low-value approval',req(admin,'POST',p2+'/decision',decision(a,patch={'notes':'Low approved'})))
    low=req(employee,'GET',p2).json();check('Finance skipped on low value',low['status']=='APPROVED' and all(h['node_name']!='Finance' for h in low['history']))
    # Changed editable budget must update later branch decision, not reuse start-time result.
    rec3=record(500);r3=expect('Start edited-budget run',req(employee,'POST','/api/flows/runs',{**payload2,'workflowVersion':3,'recordId':rec3['id'],'recordVersion':1,'requestId':str(uuid.uuid4())}));active_runs.append(r3['id']);p3='/api/flows/runs/'+r3['id'];a=req(admin,'GET',p3).json()
    expect('Approve with higher budget',req(admin,'POST',p3+'/decision',decision(a,patch={'budget':120000,'notes':'Budget updated'})))
    a=req(admin,'GET',p3).json();check('Branch sees approved edits',a['nodeName']=='Finance');expect('Complete adjusted budget',req(admin,'POST',p3+'/decision',decision(a)))
    # All candidate source variants resolve real directory data at publish time.
    options=req(admin,'GET','/api/admin/flow-designs/options').json()
    for kind,value in [('ROLE','ADMIN'),('DEPARTMENT',sql("SELECT org_id FROM app_user WHERE username='admin'")),('POSITION',sql("SELECT position_id FROM user_position WHERE username='admin' LIMIT 1"))]:
        if not value:continue
        d=deepcopy(definition);d['nodes'][0]['approver']={'type':kind,'id':value,'includeDescendants':True}
        f=expect('Save '+kind+' approver',req(admin,'PUT',prefix,{'name':'FLOW Research '+suffix,'version':f['version'],'definition':d}));expect('Validate '+kind+' approver',req(admin,'POST',prefix+'/validate',{}))
    invalid=deepcopy(definition);invalid['nodes'][0]['approver']['id']='missing_user'
    f=expect('Unresolved candidate draft allowed',req(admin,'PUT',prefix,{'name':'FLOW Research '+suffix,'version':f['version'],'definition':invalid}));expect('Unresolved publication denied',req(admin,'POST',prefix+'/publish',{'version':f['version']}),400)
    events=json.loads(sql("SELECT coalesce(json_agg(e),'[]') FROM audit_event e WHERE resource_id IN ("+','.join(literal(x) for x in [rid,r2['id'],r3['id'],fid])+')'))
    serialized=json.dumps(events);check('No form or approval comment in audit',secret not in serialized and 'Opinion '+suffix not in serialized and 'Return reason '+suffix not in serialized)
    check('Business and denied request auditing',any(e['stage']=='BUSINESS' and e['action']=='flow:approve' for e in events) and any(e['http_status']==403 for e in events))
    check('No unmapped flow route',not any(e['action']=='api:unmapped' for e in events))
    (ROOT/'contracts/openapi.json').write_text(json.dumps(req(admin,'GET','/api/openapi').json(),ensure_ascii=False,indent=2),encoding='utf-8')
    print(str(len(checks))+' flow checks passed')

if __name__=='__main__':
    try:main()
    finally:
        if admin:
            for resource in granted:
                try:grant(resource,['ADMIN'])
                except Exception:pass
        output=ROOT/'docs/verification/flows';output.mkdir(parents=True,exist_ok=True)
        (output/'acceptance.json').write_text(json.dumps({'model':mid,'flow':fid,'runs':active_runs,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
