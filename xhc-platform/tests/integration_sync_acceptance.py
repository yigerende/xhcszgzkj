"""Local fixture HTTP receiver; never sends to Feishu/ERP/production."""
import json,uuid,time,threading
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
from category_fixtures import category_id
from access_fixtures import revoked_role_permission
OUT=ROOT/'docs/verification/integration-sync';OUT.mkdir(parents=True,exist_ok=True)

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='sync_'+tag;seen=[];plans=[];records=[]
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_POST(self):
   data=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))));seen.append(dict(key=self.headers.get('Idempotency-Key'),data=data))
   self.send_response(200);self.end_headers();self.wfile.write(b'{}')
 receiver=ThreadingHTTPServer(('127.0.0.1',18190),Handler);threading.Thread(target=receiver.serve_forever,daemon=True).start()
 def req(method,path,b=None,session=a,status=200):
  r=call(session,method,'/api'+path,**({'json':b} if b is not None else {}))
  if r.status_code!=status:print('Unexpected',path,r.status_code,r.text[:180])
  check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 def record(title,amount=10,session=a):
  r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title=title,amount=amount)),session);records.append(r);return r
 def wait(predicate):
  end=time.monotonic()+25
  while time.monotonic()<end:
   if predicate():return
   time.sleep(.2)
  raise AssertionError('Condition timed out')
 try:
  field=lambda k,t='text':dict(key=k,label=k,type=t,required=k=='title',width=1,options=[])
  req('POST','/admin/models',dict(categoryId=category_id('models'),id=mid,name='SYNC TEST '+tag,description='隔离接收端验收',schema=dict(titleField='title',fields=[field('title'),field('amount','money')])));req('POST','/admin/models/'+mid+'/publish',dict(version=1))
  for op in ['read','create']:
   key='model:'+mid+':'+op;r=req('GET','/admin/access/resources/'+key);req('PUT','/admin/access/resources/'+key,{**r['resource'],'rules':r['rules']+[dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
  cid='sc_'+tag;c=req('POST','/admin/connectors',dict(id=cid,name='SYNC RECEIVER '+tag,definition=dict(url='http://127.0.0.1:18190/sync',method='POST',timeoutMs=1000,idempotent=True,headers={})));req('POST','/admin/connectors/'+cid+'/publish',dict(version=c['version']))
  aid='sa_'+tag;definition=dict(type='CONNECTOR',placement='BOTH',connectorId=cid,connectorVersion=1,fields=dict(name=dict(source='title'),sum=dict(source='amount')),conditions=[dict(field='amount',op='GE',value=5)],match='ALL')
  action=req('POST','/admin/business-actions',dict(id=aid,name='SYNC MAPPING '+tag,modelId=mid,modelVersion=1,definition=definition));action=req('POST','/admin/business-actions/'+aid+'/publish',dict(version=action['version']))
  first=record('sync first');record('condition skipped',1);record('employee secret',session=e)
  cfg=dict(name='SYNC PLAN '+tag,actionId=aid,actionVersion=1,intervalMinutes=1,batchSize=10,enabled=False)
  p=req('POST','/admin/sync-plans',cfg);plans.append(p['id']);base='/admin/sync-plans/'+p['id']
  key=str(uuid.uuid4());r=req('POST',base+'/run',dict(version=p['version'],requestId=key));check('Scoped discovery queues one and skips one',r['queued']==1 and r['skipped']==1)
  check('Idempotent manual run',req('POST',base+'/run',dict(version=p['version'],requestId=key))['id']==r['id'])
  wait(lambda:len(seen)==1);check('Only authorized mapped values sent',seen[0]['data']=={'name':'sync first','sum':10})
  items=req('GET',base+'/runs/'+r['id']+'/items');job=next(i['job_id'] for i in items['items'] if i['job_id']);wait(lambda:sql('SELECT status FROM integration_job WHERE id='+literal(job))=='SUCCESS')
  check('Run reports actual completion',req('GET',base+'/runs')['items'][0]['succeeded']==1)
  attempts=req('GET','/admin/connectors/jobs/'+job+'/attempts');check('Dispatch/result logs persisted',{'dispatch','result'}<={x['phase'] for x in attempts['items']})
  r=req('POST',base+'/run',dict(version=p['version'],requestId=str(uuid.uuid4())));check('Unchanged versions never requeued',r['queued']==0 and r['skipped']==0)
  updated=req('PUT','/models/'+mid+'/records/'+first['id'],dict(version=first['version'],data={'title':'sync edited','amount':20}))
  with ThreadPoolExecutor(max_workers=2) as pool:rs=list(pool.map(lambda _:call(a,'POST','/api'+base+'/run',json=dict(version=p['version'],requestId=str(uuid.uuid4()))),range(2)))
  check('Competing scans enqueue once',all(x.status_code==200 for x in rs) and sum(x.json()['queued'] for x in rs)==1);wait(lambda:len(seen)==2)
  # Editing the underlying action does not change a plan pinned to its old release.
  definition['fields']['source_version']={'value':2};action=req('PUT','/admin/business-actions/'+aid,dict(version=action['version'],name='SYNC MAPPING V2',definition=definition));req('POST','/admin/business-actions/'+aid+'/publish',dict(version=action['version']))
  record('still v1');r=req('POST',base+'/run',dict(version=p['version'],requestId=str(uuid.uuid4())));wait(lambda:len(seen)==3);check('Plan pins original mapping version','source_version' not in seen[-1]['data'])
  req('PUT',base,{**cfg,'version':999},status=409);req('POST',base+'/run',dict(version=p['version'],requestId=str(uuid.uuid4())),session=e,status=403)
  p=req('PUT',base+'/state',dict(version=p['version'],enabled=True));record('scheduled');wait(lambda:any(x['data'].get('name')=='scheduled' for x in seen));check('Scheduled worker actually dispatches',True)
  p=req('PUT',base+'/state',dict(version=p['version'],enabled=False));record('disabled plan');time.sleep(1);check('Paused plan does not scan',not any(x['data'].get('name')=='disabled plan' for x in seen))
  # Audit failure rolls back both discovered jobs and run history.
  sql("CREATE FUNCTION sync_test_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='sync:enqueue' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'audit injected'; END IF; RETURN NEW; END $$; CREATE TRIGGER sync_test_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION sync_test_fail();")
  before=sql('SELECT count(*) FROM integration_sync_run WHERE plan_id='+literal(p['id']))
  try:req('POST',base+'/run',dict(version=p['version'],requestId=str(uuid.uuid4())),status=503)
  finally:sql('DROP TRIGGER sync_test_fail ON audit_event; DROP FUNCTION sync_test_fail()')
  check('Audit failure rolls back entire scan',sql('SELECT count(*) FROM integration_sync_run WHERE plan_id='+literal(p['id']))==before)
  with revoked_role_permission(sql,'ADMIN','sync:operate'):
   req('POST',base+'/run',dict(version=p['version'],requestId=str(uuid.uuid4())),status=403)
   # Existing enabled schedule loses owner execution permission before its next invocation.
   sql('UPDATE integration_sync_plan SET enabled=true,next_run_at=now() WHERE id='+literal(p['id']))
   wait(lambda:sql('SELECT enabled::text FROM integration_sync_plan WHERE id='+literal(p['id']))=='false')
   check('Scheduler disables revoked owner',sql('SELECT last_code FROM integration_sync_plan WHERE id='+literal(p['id']))=='AUTHORIZATION_OR_CONFIGURATION')
  for size in [10,50,100,1000]:check('Plan pagination '+str(size),req('GET','/admin/sync-plans?pageSize='+str(size))['pageSize']==size)
  req('GET','/admin/sync-plans?pageSize=20',status=400)
  check('No payload text copied to generic audit',sql("SELECT count(*) FROM audit_event WHERE details::text LIKE '%sync edited%'")=='0')
  (OUT/'fixtures.json').write_text(json.dumps(dict(plan=p['id'],model=mid,action=aid,connector=cid,job=job,tag=tag),indent=2),'utf8')
 finally:
  for id in plans:
   row=json.loads(sql('SELECT row_to_json(p) FROM integration_sync_plan p WHERE id='+literal(id)))
   if row['enabled']:req('PUT','/admin/sync-plans/'+id+'/state',dict(version=row['version'],enabled=False))
  receiver.shutdown();receiver.server_close();(OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 print('Integration checks:',len(checks))
if __name__=='__main__':main()
