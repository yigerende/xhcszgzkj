"""Short 50-person linkage probe with 10k source rows; not full project capacity acceptance."""
import json,time,uuid,random,threading,hashlib
from concurrent.futures import ThreadPoolExecutor
from category_fixtures import category_id
from smoke import ROOT,login,call,credentials,client
from audit import sql,literal

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 state=json.loads((ROOT/'.local/performance-state.json').read_text(encoding='utf-8'));assert state['cleaned'] and len(state['users'])==50
 a=login('admin');tag=uuid.uuid4().hex[:8];source='linkloadsrc_'+tag;target='linkload_'+tag;restored=[];resources=[];samples=[];lock=threading.Lock();barrier=threading.Barrier(50);inflight=0;peak=0;sessions=[]
 def req(method,path,body=None):
  r=call(a,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
 def grant(id):
  path='/api/admin/access/resources/'+id;x=req('GET',path);resources.append(id);rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]+[dict(subjectType='USER',subjectId=u,minLevel=0,maxLevel=100,includeDescendants=False) for u in state['users']];req('PUT',path,{**x['resource'],'rules':rules})
 def field(k,t='text'):return dict(key=k,label=k,type=t,width=1,required=k=='title',options=[])
 def model(id,schema):
  req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=id,name='CAPACITY LINK '+id,description='Isolated short linkage test',schema=schema));req('POST','/api/admin/models/'+id+'/publish',dict(version=1))
  for op in ['read','create','edit']:grant('model:'+id+':'+op)
 try:
  users={u['username']:u for u in req('GET','/api/admin/users')}
  for name in state['users']:
   assert not users[name]['enabled'];req('PUT','/api/admin/users/'+name+'/state',dict(version=users[name]['version'],enabled=True));restored.append(name)
  model(source,dict(titleField='title',fields=[field('title'),field('sku'),field('price','money')]))
  scope=req('POST','/api/admin/model-security/'+source+'/scopes',dict(operation='read',scope='ALL'))['resourceId'];grant(scope)
  sql("INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key) SELECT md5('"+tag+"-lookup-'||g)::uuid,"+literal(source)+",1,'admin',(SELECT org_id FROM app_user WHERE username='admin'),jsonb_build_object('title','SYNTHETIC LOOKUP '||g,'sku','SKU'||g,'price',g::numeric/100),md5('"+tag+"-key-'||g)::uuid FROM generate_series(1,10000) g; ANALYZE model_record;")
  sql("INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source) VALUES ('system:capacity-fixture','test:prepare',"+literal(source)+",'config','Capacity testing','Prepared 10000 labelled synthetic source rows for linkage probe','test-fixture','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system')")
  link=dict(id='lookup',name='lookup',trigger='sku',source=dict(type='MODEL',modelId=source,version=1),matches=[dict(source='sku',field='sku')],mappings=[dict(source='price',target='price')],conditions=[],match='ALL',empty='CLEAR',multiple='ERROR')
  model(target,dict(titleField='title',fields=[field('title'),field('sku'),field('price','money')],presentation=dict(dataLinks=[link])))
  def authenticate(name):
   s=client();t=s.get('http://127.0.0.1:15176/api/auth/csrf',timeout=20).json();r=s.post('http://127.0.0.1:15176/api/auth/login',data=dict(username=name,password=state['password']),headers={t['headerName']:t['token']},timeout=30);assert r.status_code==200;t=s.get('http://127.0.0.1:15176/api/auth/csrf').json();s.headers[t['headerName']]=t['token'];return s
  with ThreadPoolExecutor(max_workers=10) as pool:sessions=list(pool.map(authenticate,state['users']))
  def worker(i):
   nonlocal inflight,peak
   s=sessions[i];rng=random.Random(i);barrier.wait(timeout=30)
   for n in range(10):
    value=rng.randint(1,10000);kind='save' if n==9 else 'resolve';data=dict(title='CAPACITY LINK '+tag,sku='SKU'+str(value));body=dict(modelId=target,modelVersion=1,changed=['sku'],data=data) if kind=='resolve' else dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data);path='/api/form-links/resolve' if kind=='resolve' else '/api/models/'+target+'/records'
    with lock:inflight+=1;peak=max(peak,inflight)
    t=time.perf_counter();status=0;valid=False
    try:
     r=s.post('http://127.0.0.1:15176'+path,json=body,timeout=30);status=r.status_code;payload=r.json();valid=status==200 and payload['patch' if kind=='resolve' else 'data']['price']==value/100
    except Exception:pass
    finally:
     ms=(time.perf_counter()-t)*1000
     with lock:samples.append(dict(user=i,kind=kind,status=status,valid=valid,ms=round(ms,2)));inflight-=1
    time.sleep(rng.uniform(.1,.4))
  started=time.perf_counter()
  with ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(worker,range(50)))
  elapsed=time.perf_counter()-started
  def metrics(kind):
   rows=[x for x in samples if x['kind']==kind];xs=sorted(x['ms'] for x in rows);return dict(count=len(xs),p50=xs[int((len(xs)-1)*.5)],p95=xs[int((len(xs)-1)*.95)],p99=xs[int((len(xs)-1)*.99)],errors=sum(not x['valid'] for x in rows))
  report=dict(users=50,sourceRows=10000,kind='short concentrated linkage probe; not 30-minute capacity acceptance',elapsedSeconds=round(elapsed,2),peakInFlight=peak,resolve=metrics('resolve'),save=metrics('save'),backendSha256=hashlib.sha256((ROOT/'server/target/xhc-server.jar').read_bytes()).hexdigest(),samples=samples)
  (ROOT/('docs/verification/routing-linkage/concurrency-'+time.strftime('%Y%m%d-%H%M%S')+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
  (ROOT/'docs/verification/routing-linkage/concurrency.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='samples'}),flush=True)
  assert all(x['valid'] for x in samples)
 finally:
  for s in sessions:s.close()
  users={u['username']:u for u in req('GET','/api/admin/users')}
  for name in restored:req('PUT','/api/admin/users/'+name+'/state',dict(version=users[name]['version'],enabled=False))
  for id in resources:
   path='/api/admin/access/resources/'+id;x=req('GET',path);req('PUT',path,{**x['resource'],'enabled':False,'rules':x['rules']})
  print('Test identities deactivated; labelled fixtures and audits retained.',flush=True)
if __name__=='__main__':main()
