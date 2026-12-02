"""Isolated local category, menu pagination, lifecycle and audit acceptance."""
import json,uuid,os
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client,check,checks
from audit import sql,literal
from access_fixtures import revoked_role_permission
TAG=uuid.uuid4().hex[:8];OUT=ROOT/os.environ.get('XHC_CATEGORY_REPORT','docs/verification/engine-categories');OUT.mkdir(parents=True,exist_ok=True)
a=None

def request(method,path,body=None,session=None,status=200):
 r=call(session or a,method,path,**({'json':body} if body is not None else {}));check(method+' '+path+' status '+str(status),r.status_code==status)
 return r.json()
def path(kind):return '/api/admin/engine-categories/'+kind
def cat(kind,name):return request('POST',path(kind),dict(name=name,description='隔离验收分类',sortOrder=10,version=0))
def main():
 global a
 check('Isolated development DB',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432');a=login('admin');e=login('employee')
 check('Migration preserves category completeness',sql('SELECT (SELECT count(*) FROM business_model WHERE category_id IS NULL)+(SELECT count(*) FROM workflow_design WHERE category_id IS NULL)')=='0')
 model=cat('models','分类验收模型 '+TAG);flow=cat('flows','分类验收流程 '+TAG);spare=cat('models','分类验收调整 '+TAG)
 request('GET',path('models'),session=e,status=403);request('POST',path('models'),dict(name='denied',description='',sortOrder=1),session=e,status=403)
 request('POST',path('models'),dict(name=model['name'],description='',sortOrder=1),status=409)
 request('POST',path('models'),dict(name='   ',description='',sortOrder=1),status=400)
 request('POST',path('invalid'),dict(name='bad',description='',sortOrder=1),status=400)
 request('GET',path('models')+'?pageSize=20',status=400)
 for size in [10,50,100,1000]:check('Category page size '+str(size),request('GET',path('models')+'?pageSize='+str(size))['pageSize']==size)
 stale=dict(name=spare['name'],description='renamed',sortOrder=2,version=spare['version'])
 spare=request('PUT',path('models')+'/'+spare['id'],stale);request('PUT',path('models')+'/'+spare['id'],stale,status=409)
 with revoked_role_permission(sql,'ADMIN','models:write'):
  request('GET',path('models'));request('POST',path('models'),dict(name='deny',description='',sortOrder=1),status=403)
 schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
 mid='category_'+TAG;body=dict(id=mid,name='分类验收模型 '+TAG,description='隔离验收，非真实业务',schema=schema)
 request('POST','/api/admin/models',body,status=400)
 request('POST','/api/admin/models',{**body,'categoryId':flow['id']},status=400)
 request('POST','/api/admin/models',{**body,'categoryId':str(uuid.uuid4())},status=400)
 m=request('POST','/api/admin/models',{**body,'categoryId':model['id']});m=request('POST','/api/admin/models/'+mid+'/publish',dict(version=m['version']))
 d=dict(modelId=mid,modelVersion=1,nodes=[dict(id='nreview',name='审批',approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={'title':'READ'},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 fid='categoryflow_'+TAG;fb=dict(id=fid,name='分类验收流程 '+TAG,definition=d)
 request('POST','/api/admin/flow-designs',fb,status=400);request('POST','/api/admin/flow-designs',{**fb,'categoryId':model['id']},status=400)
 f=request('POST','/api/admin/flow-designs',{**fb,'categoryId':flow['id']});f=request('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=f['version']))
 record=request('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':'分类调整运行验收 '+TAG}))
 run=request('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())))
 before=request('GET','/api/flows/runs/'+run['id'])
 request('DELETE',path('models')+'/'+model['id']+'?version=1',status=409);request('DELETE',path('flows')+'/'+flow['id']+'?version=1',status=409)
 release=request('GET','/api/admin/models/'+mid+'/versions/1');fr=request('GET','/api/admin/flow-designs/'+fid+'/versions/1')
 request('PUT',path('models')+'/assign/'+mid,dict(categoryId=spare['id'],version=m['version']-1),status=409)
 request('PUT',path('models')+'/assign/'+mid,dict(categoryId=flow['id'],version=m['version']),status=400)
 try:
  sql("CREATE FUNCTION category_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action LIKE 'category:%' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated category audit failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER category_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION category_test_audit_fail();")
  request('PUT',path('models')+'/assign/'+mid,dict(categoryId=spare['id'],version=m['version']),status=503)
 finally:sql('DROP TRIGGER IF EXISTS category_test_audit_fail ON audit_event; DROP FUNCTION IF EXISTS category_test_audit_fail();')
 check('Audit failure rolls back reassignment',request('GET','/api/admin/models/'+mid)['category_id']==model['id'])
 moved=request('PUT',path('models')+'/assign/'+mid,dict(categoryId=spare['id'],version=m['version']))
 check('Reassignment advances draft version only',moved['version']==m['version']+1 and request('GET','/api/admin/models/'+mid+'/versions/1')==release)
 check('Category filter actual results',request('GET','/api/admin/lists/models?categoryId='+spare['id'])['items'][0]['id']==mid)
 check('Old category empty after move',request('GET','/api/admin/lists/models?categoryId='+model['id'])['total']==0)
 request('DELETE',path('models')+'/'+model['id']+'?version=1');request('POST','/api/admin/models',{**body,'id':'deleted_'+TAG,'categoryId':model['id']},status=400)
 request('PUT',path('models')+'/assign/'+mid,dict(categoryId=model['id'],version=moved['version']),status=400)
 target=cat('flows','分类验收流程调整 '+TAG);request('PUT',path('flows')+'/assign/'+fid,dict(categoryId=target['id'],version=f['version']))
 check('Flow definition release remains immutable',request('GET','/api/admin/flow-designs/'+fid+'/versions/1')==fr)
 after=request('GET','/api/flows/runs/'+run['id']);check('Running task, snapshot, record and process unchanged by reassignment',all(before.get(k)==after.get(k) for k in ['taskId','version','recordVersion','workflow_version','workflow_revision','data','process_id','schema']))
 request('POST','/api/flows/runs/'+run['id']+'/decision',dict(version=after['version'],recordVersion=after['recordVersion'],taskId=after['taskId'],decision='APPROVE',comment='分类调整保持运行流程验收',patch={}))
 check('Model filtered flow list retained',request('GET','/api/admin/lists/flows?modelId='+mid+'&categoryId='+target['id'])['items'][0]['id']==fid)
 request('DELETE',path('flows')+'/'+flow['id']+'?version=1')
 # Real multi-page category result, retained audited fixtures are deleted only via public API.
 batch=[cat('models','分页验收 '+TAG+' '+str(i).zfill(2)) for i in range(11)]
 first=request('GET',path('models')+'?q='+TAG+'&pageSize=10');second=request('GET',path('models')+'?q='+TAG+'&page=2&pageSize=10')
 check('Backend count and non-overlapping category pages',first['total']==12 and len(first['items'])==10 and len(second['items'])==2 and not set(x['id'] for x in first['items'])&set(x['id'] for x in second['items']))
 race=batch[0];payload=dict(name=race['name'],description='race',sortOrder=10,version=1)
 with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(lambda _:call(a,'PUT',path('models')+'/'+race['id'],json=payload).status_code,range(2)))
 check('Concurrent category edit one winner',sorted(codes)==[200,409])
 for row in batch:
  row=request('GET',path('models')+'/'+row['id']);request('DELETE',path('models')+'/'+row['id']+'?version='+str(row['version']))
 menus=request('GET','/api/admin/menus');crm=next(m for m in menus if m['id']=='menu:crm');desc=[];parents={crm['id']}
 while True:
  new=[m for m in menus if m['parentId'] in parents and m['id'] not in parents]
  if not new:break
  desc+=new;parents.update(m['id'] for m in new)
 got=[];p=1
 while True:
  result=request('GET','/api/admin/menus/page?rootId='+crm['id']+'&page='+str(p));got+=result['items']
  if len(got)>=result['total']:break
  p+=1
 check('Every CRM submenu visible in backend subtree pages',len(desc)>=20 and {m['id'] for m in got}=={m['id'] for m in desc})
 check('Parent retained as context',crm['id'] in {m['id'] for m in result['ancestors']})
 print('CRM registered descendant pages:',len(desc))
 for row in [spare,target]:
  kind=row['kind'];ev=json.loads(sql("SELECT coalesce(json_agg(action),'[]') FROM audit_event WHERE resource_id="+literal(row['id'])+" AND stage='BUSINESS'"));check('Category changes audited '+kind,'category:create' in ev)
 check('Category access mapped to audit',sql("SELECT count(*) FROM audit_event WHERE action='category:read' AND stage='RESULT'")!='0')
 print(len(checks),'checks passed')
if __name__=='__main__':
 try:main()
 finally:(OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
