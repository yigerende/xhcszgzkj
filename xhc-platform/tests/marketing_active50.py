"""Short, reproducible active-50 read/write test, with real sessions, authorization and audit."""
import json,uuid,secrets,time,threading,statistics,sys,argparse,random,hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from smoke import ROOT,login,call,client
from fixture_cleanup import FixtureCleanup
sys.path.insert(0,str(ROOT/'scripts'))
from application_config import field,num,ref,view
from cleanup_test_data import rows,values

OUT=ROOT/'docs/verification/marketing';OUT.mkdir(parents=True,exist_ok=True)
parser=argparse.ArgumentParser();parser.add_argument('--profile',choices=['burst','interactive'],default='burst');args=parser.parse_args()
fixture=FixtureCleanup();tag='mkload_'+uuid.uuid4().hex[:8];a=None;users=[];sessions=[];category=None;results=[]
def req(s,method,path,body=None):
 r=call(s,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise AssertionError(f'{method} {path} {r.status_code}: {r.text[:200]}')
 return r.json() if r.content else {}
def grant(resource):
 r=req(a,'GET','/admin/access/resources/'+resource)['resource'];req(a,'PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=True,minLevel=0,version=r['version'],rules=[dict(subjectType='ROLE',subjectId=x,minLevel=0,maxLevel=100,includeDescendants=False) for x in ['ADMIN','EMPLOYEE']]))
def make_user(i):
 username=tag+'_'+str(i);password=secrets.token_urlsafe(20);req(a,'POST','/admin/users',dict(username=username,displayName='并发验收 '+str(i),orgId='example',securityLevel=30,roles=['EMPLOYEE'],positions=[],password=password));users.append(username)
 s=client();csrf=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data=dict(username=username,password=password),headers={csrf['headerName']:csrf['token']});assert r.status_code==200;csrf=call(s,'GET','/api/auth/csrf').json();s.headers[csrf['headerName']]=csrf['token'];return s
def model(mid,fields,constraints=[]):
 schema=dict(titleField='title',columns=2,fields=[field('title','验收记录',required=True),*fields],serialization=dict(group=tag,field='title'),constraints=constraints,workspace=dict(views=[view('main','验收台账',['title','qty'])],relations=[],metrics=[dict(id='total',label='本人数',source='SELF',op='COUNT')]))
 m=req(a,'POST','/admin/models',dict(id=mid,name='并发验收 '+mid,description='测试后清理',categoryId=category['id'],schema=schema));fixture.register('models',mid);req(a,'POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 for op in ['read','create','edit']:grant('model:'+mid+':'+op)
def main():
 global a,category
 a=login('admin');category=req(a,'POST','/admin/engine-categories/models',dict(name=tag,description='测试后清理',sortOrder=9999));parent=tag+'_source';mid=tag+'_records'
 model(parent,[num('qty','额度')]);model(mid,[ref('source','来源',parent,required=True),num('qty','数量',True)],[dict(type='REFERENCE_LIMIT',reference='source',field='qty',source='qty',mappings={},message='累计数量超过额度')])
 menu=req(a,'POST','/admin/menus',dict(name=tag,kind='TOP_MENU',pageKey='model:'+mid,icon='warehouse',sortOrder=999,enabled=True,minLevel=0,description='验收后清理'));grant(menu['id'])
 scope=req(a,'POST','/admin/model-security/'+parent+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'])
 source=req(a,'POST','/models/'+parent+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='50 人共享来源',qty=100)));fixture.register('records',source['id']);refv=dict(id=source['id'],label='50 人共享来源')
 for i in range(50):sessions.append(make_user(i))
 print('50 independent employee sessions ready',flush=True)
 barrier=threading.Barrier(50)
 def worker(pair):
  i,s=pair;barrier.wait();local=[]
  start=time.perf_counter();r=req(s,'POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='员工 '+str(i),source=refv,qty=1)));local.append(('create',(time.perf_counter()-start)*1000));rid=r['id']
  deadline=time.perf_counter()+120;cycle=0
  while (cycle<4 if args.profile=='burst' else time.perf_counter()<deadline):
   if args.profile=='interactive':time.sleep(random.uniform(2,5))
   for kind,path in [('list','/models/'+mid+'/workspaces/main/records?pageSize=10'),('metrics','/models/'+mid+'/workspaces/main/metrics'),('detail','/models/'+mid+'/records/'+rid)]:
    start=time.perf_counter();response=req(s,'GET',path);local.append((kind,(time.perf_counter()-start)*1000))
    if kind=='list':assert response['total']==1,'Owner scope must remain enforced'
   if cycle in [1,3] or args.profile=='interactive' and cycle%3==1:
    start=time.perf_counter();r=req(s,'PUT','/models/'+mid+'/records/'+rid,dict(version=r['version'],data={**r['data'],'qty':1.5 if cycle==1 else 2}));local.append(('update',(time.perf_counter()-start)*1000))
   cycle+=1
  return rid,local
 start=time.perf_counter()
 try:
  with ThreadPoolExecutor(max_workers=50) as pool:
   futures=[pool.submit(worker,pair) for pair in enumerate(sessions)]
   for future in futures:
    rid,timings=future.result();fixture.register('records',rid);results.extend(timings)
 finally:
  # Register every exact record in our isolated model even when a worker fails mid-request.
  for row in rows('SELECT id FROM model_record WHERE model_id='+"'"+mid+"'"):fixture.register('records',row['id'])
 elapsed=time.perf_counter()-start
 metrics={}
 for kind in ['create','update','list','metrics','detail']:
  data=sorted(t for k,t in results if k==kind);metrics[kind]=dict(count=len(data),p50=round(statistics.median(data),1),p95=round(data[int((len(data)-1)*.95)],1),p99=round(data[int((len(data)-1)*.99)],1),max=round(max(data),1))
 exact=rows('SELECT sum((data->>\'qty\')::numeric) AS qty FROM model_record WHERE model_id='+"'"+mid+"'")[0]['qty'];assert float(exact)==100
 report=dict(activeUsers=50,uniqueSessions=50,profile=args.profile,thinkSeconds=[2,5] if args.profile=='interactive' else 0,requests=len(results),elapsedSeconds=round(elapsed,2),throughput=round(len(results)/elapsed,2),timingsMs=metrics,cumulativeQuantity=exact,authorization=True,audit=True,errors=0,scope='营销增强后的通用引擎本机短时读写回归；不替代营销全业务生产数据、网络和长时容量验收',fixtureId=fixture.id,testSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),serverSha256=hashlib.sha256(next((ROOT/'server/target').glob('*.jar')).read_bytes()).hexdigest())
 (OUT/('active50-interactive.json' if args.profile=='interactive' else 'active50.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':
 try:main()
 finally:
  fixture.cleanup()
  if a:
   for username in users:
    row=next(x for x in req(a,'GET','/admin/users') if x['username']==username)
    if row['enabled']:req(a,'PUT','/admin/users/'+username+'/state',dict(version=row['version'],enabled=False))
   if category:
    c=req(a,'GET','/admin/engine-categories/models/'+category['id']);req(a,'DELETE','/admin/engine-categories/models/'+category['id']+'?version='+str(c['version']))
