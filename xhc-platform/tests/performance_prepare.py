"""Local-only capacity fixtures. Configuration is audited HTTP; historical volume is explicitly synthetic SQL.
Never run against external systems. Retains labelled history; secrets stay in .local.
"""
import json,sys,uuid,os,subprocess,secrets
from pathlib import Path
from category_fixtures import category_id
from smoke import ROOT,login,call,credentials
from audit import sql,literal,tools

STATE=ROOT/'.local/performance-state.json'
def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    if STATE.exists():
        previous=json.loads(STATE.read_text(encoding='utf-8'))
        if not previous.get('cleaned'):print('Existing capacity fixtures retained.');return
        archive=ROOT/'.local/performance-fixtures';archive.mkdir(exist_ok=True)
        STATE.rename(archive/(previous['tag']+'.json'))
    admin=login('admin');tag=uuid.uuid4().hex[:6];mid='capacity_'+tag;fid=mid+'_flow';role='CAP_'+tag.upper();approver=role+'_APPROVER';password=secrets.token_urlsafe(18);saved={}
    def req(method,path,data=None):
        r=call(admin,method,path,**({'json':data} if data is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:120]);return r.json()
    def grant(id,roles,remember=False):
        x=req('GET','/api/admin/access/resources/'+id)
        if remember:saved[id]=x
        rules=x['rules'] if remember else []
        rules=rules+[{'subjectType':'ROLE','subjectId':u,'minLevel':0,'maxLevel':100,'includeDescendants':False} for u in roles]
        req('PUT','/api/admin/access/resources/'+id,{**x['resource'],'rules':rules})
    for code in [role,approver]:req('POST','/api/admin/roles',{'code':code,'name':'CAPACITY TEST '+code,'description':'Isolated capacity test only'})
    orgs=[req('POST','/api/admin/org',{'name':'CAPACITY '+tag+' '+str(n),'parentId':'example','kind':'DEPARTMENT'})['id'] for n in range(5)]
    users=[]
    for i in range(50):
        username='cap_'+tag+'_'+str(i).zfill(2);roles=['EMPLOYEE',role]+([approver] if 40<=i<45 else [])+(['ADMIN'] if i>=45 else [])
        req('POST','/api/admin/users',{'username':username,'displayName':'CAPACITY TEST '+str(i+1),'orgId':orgs[i%5],'securityLevel':30+(i%5)*10,'password':password,'roles':roles,'positions':[]});users.append(username)
    def f(key,kind='text',required=False,**kw):return {'key':key,'label':key,'type':kind,'required':required,'width':1,'options':[],**kw}
    fields=[f('title',required=True),f('customer'),f('delivery','date'),f('notes','textarea'),f('items','subtable',True,config={'fields':[f('product',required=True),f('quantity','number',True),f('price','money',True),f('amount','money',calculation={'op':'MULTIPLY','left':'quantity','right':'price','scale':2})]}),f('total','money',calculation={'op':'SUM','table':'items','field':'amount','scale':2})]
    schema={'titleField':'title','columns':2,'fields':fields,'view':{'columns':[{'field':'customer','width':180},{'field':'total','width':140}],'filters':['customer'],'sort':'number','direction':'DESC'}}
    req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'CAPACITY TEST '+tag,'description':'Synthetic volume fixtures; not company business records.','schema':schema});req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
    for action in ['read','create','edit','delete']:grant('model:'+mid+':'+action,['ADMIN',role])
    scope=req('POST','/api/admin/model-security/'+mid+'/scopes',{'operation':'read','scope':'DEPARTMENT'})['resourceId'];grant(scope,[role])
    for resource in ['workflow:approve','workflow:tasks','menu:workflow:tasks']:grant(resource,[approver],True)
    definition={'modelId':mid,'modelVersion':1,'nodes':[{'id':'n'+str(n),'name':'Capacity step '+str(n),'approver':{'type':'ROLE','id':approver,'includeDescendants':False},'condition':None,'fields':{f['key']:'READ' for f in fields},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']} for n in range(1,6)],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
    req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'CAPACITY TEST FLOW '+tag,'definition':definition});req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':1});grant('flow:'+fid+':start',['ADMIN',role])
    info={'tag':tag,'model':mid,'flow':fid,'role':role,'approverRole':approver,'users':users,'password':password,'orgs':orgs,'savedResources':saved,'prepared':False}
    STATE.write_text(json.dumps(info,indent=2),encoding='utf-8')
    # Artificial completed history exercises query volume only. Measured writes use real HTTP/Flowable.
    users_sql=','.join(literal(u) for u in users)
    seed=f"""
BEGIN;
CREATE TEMP TABLE capacity_users AS SELECT username,org_id,row_number() OVER(ORDER BY username)-1 AS n FROM app_user WHERE username IN ({users_sql});
INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key,approval_status,created_at,updated_at)
 SELECT md5('cap-{tag}-record-'||g)::uuid,{literal(mid)},1,u.username,u.org_id,
 jsonb_build_object('title','CAPACITY SYNTHETIC '||g,'customer','C'||(g%100),'delivery','2026-12-31','notes','Synthetic preload, not a real approval','items',jsonb_build_array(jsonb_build_object('product','CAP-MATERIAL','quantity',10,'price',12.35,'amount',123.5)),'total',123.5),
 md5('cap-{tag}-request-'||g)::uuid,'APPROVED',now()-(g%180)*interval '1 day',now()-(g%180)*interval '1 day'
 FROM generate_series(1,10000) g JOIN capacity_users u ON u.n=g%50;
INSERT INTO workflow_run(id,workflow_id,workflow_version,workflow_revision,record_id,applicant,status,request_key,process_id,created_at,completed_at)
 SELECT md5('cap-{tag}-run-'||g)::uuid,{literal(fid)},1,0,md5('cap-{tag}-record-'||g)::uuid,u.username,'APPROVED',md5('cap-{tag}-flowkey-'||g)::uuid,'synthetic-{tag}-'||g,now()-(g%180)*interval '1 day',now()-(g%180)*interval '1 day'
 FROM generate_series(1,10000) g JOIN capacity_users u ON u.n=g%50;
INSERT INTO workflow_decision(run_id,task_id,node_id,node_name,actor,decision,comment,created_at)
 SELECT md5('cap-{tag}-run-'||g)::uuid,'synthetic-{tag}-'||g||'-'||n,'n'||n,'Capacity step '||n,{literal(users[40])},'APPROVE','SYNTHETIC PRELOAD; NOT EXECUTED BY FLOWABLE',now()-(g%180)*interval '1 day'
 FROM generate_series(1,10000) g CROSS JOIN generate_series(1,5) n;
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source,created_at)
 SELECT 'system:capacity-fixture','test:synthetic-history','capacity-{tag}','config','Capacity testing','SYNTHETIC AUDIT VOLUME FIXTURE - NOT BUSINESS EVIDENCE','test-fixture','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system',now()-(g%180)*interval '1 day'
 FROM generate_series(1,100000) g;
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES ('system:capacity-fixture','test:prepare','capacity-{tag}','config','Capacity testing','Prepared 10000 synthetic records, 50000 synthetic decisions, 100000 synthetic audit events for isolated load testing','test-fixture','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
COMMIT;
ANALYZE model_record;ANALYZE workflow_run;ANALYZE workflow_decision;ANALYZE audit_event;
"""
    env=os.environ.copy();env['PGPASSWORD']=credentials['databaseApp'];env['PGCLIENTENCODING']='UTF8'
    result=subprocess.run([str(Path(tools['postgres'])/'psql.exe'),'-h','127.0.0.1','-p','15432','-U','xhc_app','-d','xhc_enterprise','-v','ON_ERROR_STOP=1'],input=seed,env=env,text=True,encoding='utf-8',capture_output=True)
    if result.returncode:raise RuntimeError('Capacity fixture transaction failed; inspect private state, no reset performed: '+result.stderr[:300])
    info['prepared']=True;STATE.write_text(json.dumps(info,indent=2),encoding='utf-8')
    print('Prepared 50 identities / 5 departments / 10000 records / 50000 synthetic decisions / 100000 synthetic audit rows.',flush=True)

if __name__=='__main__':main()
