"""Model publication and record authorization against the isolated local database only."""
import json, uuid
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from category_fixtures import category_id
from smoke import ROOT, call, client, login, check, checks
from audit import sql, literal
from access_fixtures import revoked_role_permission

model_id='test_'+uuid.uuid4().hex[:10]
admin=None
def expect(label,response,status=200):
    check(label,response.status_code==status)
    return response.json()
def req(session,method,path,body=None):
    return call(session,method,path,**({'json':body} if body is not None else {}))
def field(key,type='text',required=False):
    return {'key':key,'label':key,'type':type,'required':required,'width':1,'options':['A','B'] if type=='select' else []}
def grant(action,rules):
    path='/api/admin/access/resources/model:'+model_id+':'+action
    r=expect('Read model grant',req(admin,'GET',path))['resource']
    return expect('Update model grant',req(admin,'PUT',path,{'name':r['name'],'enabled':True,'minLevel':0,'version':r['version'],'rules':rules}))
admin_rule={'subjectType':'ROLE','subjectId':'ADMIN','includeDescendants':False,'minLevel':0,'maxLevel':100}
employee_rule={'subjectType':'USER','subjectId':'employee','includeDescendants':False,'minLevel':0,'maxLevel':100}

def main():
    global admin
    check('Isolated development database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee')
    schema={'titleField':'title','fields':[field('title',required=True),field('budget','money',True),field('date','date'),field('choice','select'),field('flag','boolean'),field('notes','textarea')]}
    prefix='/api/admin/models/'+model_id;records='/api/models/'+model_id+'/records'
    body={'categoryId':category_id('models'),'id':model_id,'name':'MODEL 验收模型 '+model_id,'description':'自动验收夹具，非真实业务','schema':schema}
    expect('Anonymous rejected',req(client(),'GET','/api/models'),401)
    expect('Employee cannot configure model',req(employee,'POST','/api/admin/models',body),403)
    no_csrf=client();no_csrf.cookies.update(admin.cookies)
    expect('CSRF required',req(no_csrf,'POST','/api/admin/models',body),403)
    model=expect('Create model',req(admin,'POST','/api/admin/models',body))
    expect('Duplicate model rejected',req(admin,'POST','/api/admin/models',body),409)
    check('Draft absent from employee catalog',not any(m['id']==model_id for m in req(employee,'GET','/api/models').json()))
    expect('Unpublished definition unavailable',req(admin,'GET','/api/models/'+model_id),404)
    malicious=deepcopy(schema);malicious['fields'][0]['on']={'change':'alert(1)'}
    expect('Executable schema rejected',req(admin,'PUT',prefix,{'name':body['name'],'description':'','version':1,'schema':malicious}),400)
    malicious=deepcopy(schema);malicious['fields'][1]['key']='title'
    expect('Duplicate field rejected',req(admin,'PUT',prefix,{'name':body['name'],'description':'','version':1,'schema':malicious}),400)
    malicious=deepcopy(schema);malicious['fields'][1]['type']='upload'
    expect('Unsupported components rejected',req(admin,'PUT',prefix,{'name':body['name'],'description':'','version':1,'schema':malicious}),400)
    model=expect('Publish first version',req(admin,'POST',prefix+'/publish',{'version':1}))
    expect('Stale publish rejected',req(admin,'POST',prefix+'/publish',{'version':1}),409)
    expect('Default deny model',req(employee,'GET','/api/models/'+model_id),403)
    for action in ['read','create','edit','delete']:grant(action,[admin_rule,employee_rule])
    check('Grant effective in existing session',any(m['id']==model_id for m in req(employee,'GET','/api/models').json()))
    data={'title':'MODEL '+model_id,'budget':125000.25,'date':'2026-12-20','choice':'A','flag':False,'notes':'CONFIDENTIAL-'+model_id}
    payload={'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':data}
    for label,bad in [('required',{**data,'title':''}),('amount',{**data,'budget':-1}),('precision',{**data,'budget':1.234}),('type',{**data,'budget':'500'}),('date',{**data,'date':'2026-02-30'}),('option',{**data,'choice':'OTHER'}),('unknown',{**data,'admin':True})]:
        expect('Validate '+label,req(employee,'POST',records,{**payload,'data':bad}),400)
    record=expect('Create real employee record',req(employee,'POST',records,payload))
    check('Typed values preserved',record['data']==data and record['owner']=='employee' and record['schema_version']==1)
    same=expect('Idempotent retry',req(employee,'POST',records,payload));check('No duplicate created',same['id']==record['id'])
    expect('Reused key with different values rejected',req(employee,'POST',records,{**payload,'data':{**data,'title':'different'}}),409)
    path=records+'/'+record['id']
    expect('Admin cannot read employee record',req(admin,'GET',path),404)
    expect('Admin cannot edit employee record',req(admin,'PUT',path,{'version':1,'data':data}),404)
    expect('Admin cannot view employee history',req(admin,'GET',path+'/history'),404)
    check('Other owner list isolated',req(admin,'GET',records).json()['total']==0)
    check('Search title matches',req(employee,'GET',records+'?q='+model_id).json()['total']==1)
    check('Search filters',req(employee,'GET',records+'?q=does_not_exist').json()['total']==0)
    expect('Invalid pagination rejected',req(employee,'GET',records+'?pageSize=1000'),400)
    updated=expect('Edit record',req(employee,'PUT',path,{'version':1,'data':{**data,'title':'Updated '+model_id}}))
    expect('Stale edit rejected',req(employee,'PUT',path,{'version':1,'data':data}),409)
    v2=deepcopy(schema);v2['fields'].append(field('new_required',required=True))
    draft=expect('Save new schema draft',req(admin,'PUT',prefix,{'name':body['name'],'description':'V2','version':model['version'],'schema':v2}))
    check('Draft does not change published schema',len(req(employee,'GET','/api/models/'+model_id).json()['schema']['fields'])==6)
    expect('Publish second schema',req(admin,'POST',prefix+'/publish',{'version':draft['version']}))
    expect('Stale new submission rejected',req(employee,'POST',records,{**payload,'requestId':str(uuid.uuid4())}),409)
    expect('New version requires new field',req(employee,'POST',records,{**payload,'requestId':str(uuid.uuid4()),'schemaVersion':2}),400)
    old=expect('Old record keeps original schema',req(employee,'GET',path));check('Old schema fixed',len(old['schema']['fields'])==6 and old['schema_version']==1)
    updated=expect('Old record editable against original version',req(employee,'PUT',path,{'version':updated['version'],'data':data}))
    grant('edit',[admin_rule]);expect('Edit revoked in original session',req(employee,'PUT',path,{'version':updated['version'],'data':data}),403);grant('edit',[admin_rule,employee_rule])
    with revoked_role_permission(sql,'EMPLOYEE','records:read'):
        expect('Parent page function revocation effective',req(employee,'GET',records),403)
    # Concurrent writes share a version, exactly one is allowed to commit.
    def concurrent(n):return req(employee,'PUT',path,{'version':updated['version'],'data':{**data,'title':'Parallel '+str(n)}}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:statuses=list(pool.map(concurrent,[1,2]))
    check('Concurrent update conflict',sorted(statuses)==[200,409])
    current=req(employee,'GET',path).json()
    # A BUSINESS audit failure must roll back the record update as well.
    try:
        sql("CREATE FUNCTION model_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='record:edit' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'test failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER model_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION model_test_audit_fail();")
        expect('Audit failure blocks update',req(employee,'PUT',path,{'version':current['version'],'data':{**data,'title':'MUST ROLLBACK'}}),503)
    finally:sql('DROP TRIGGER IF EXISTS model_test_audit_fail ON audit_event; DROP FUNCTION IF EXISTS model_test_audit_fail();')
    after=req(employee,'GET',path).json();check('Audit failure rolls back record',after['version']==current['version'] and after['data']==current['data'])
    expect('Archive preserves record',req(employee,'POST',path+'/archive',{'version':current['version']}))
    check('Archived excluded from active list',req(employee,'GET',records).json()['total']==0)
    check('Archived included in archive list',req(employee,'GET',records+'?archived=true').json()['total']==1)
    archived=req(employee,'GET',path).json();expect('Archived edit rejected',req(employee,'PUT',path,{'version':archived['version'],'data':data}),409)
    check('Business history accessible',len(req(employee,'GET',path+'/history').json())>=4)
    events=json.loads(sql("SELECT coalesce(json_agg(e),'[]') FROM audit_event e WHERE resource_id="+literal(record['id'])))
    check('Audit includes success and rejection',any(e['stage']=='BUSINESS' for e in events) and any(e['http_status']==404 for e in events))
    check('Audit excludes field content','CONFIDENTIAL-'+model_id not in json.dumps(events))
    check('Reads and histories mapped',not any(e['action']=='api:unmapped' for e in events))
    check('Published versions retained',len(req(admin,'GET',prefix+'/versions').json())==2)
    (ROOT/'contracts/openapi.json').write_text(json.dumps(req(admin,'GET','/api/openapi').json(),ensure_ascii=False,indent=2),encoding='utf-8')
    print(str(len(checks))+' model checks passed')

if __name__=='__main__':
    try:main()
    finally:
        if admin:
            for action in ['read','create','edit','delete']:
                try:grant(action,[admin_rule])
                except Exception:pass
        output=ROOT/'docs/verification/models';output.mkdir(parents=True,exist_ok=True)
        (output/'acceptance.json').write_text(json.dumps({'model':model_id,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
