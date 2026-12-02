"""Ten independent employee sessions, real permission/audit, exact cleanup."""
import os,json,time,uuid,threading,random,math,platform
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,call
from engine_regression_support import EngineCase,field
OUT=ROOT/os.environ.get('XHC_VERIFICATION_DIR','docs/verification/engines-full-regression-20261117')/'system_concurrency'
def quantile(v,p):return round(sorted(v)[max(0,math.ceil(len(v)*p)-1)],2) if v else None

def main():
 with EngineCase(OUT) as t:
  fs=[field('title'),field('amount','money'),field('state','select')]
  schema=dict(titleField='title',columns=2,fields=fs,view=dict(columns=[dict(field='title',width=220),dict(field='amount',width=140)],filters=['state'],sort='number',direction='DESC',detailLinks=['title']),workspace=dict(views=[dict(id='main',name='TEMP 并发台账',type='LIST',columns=['title','amount','state'])],metrics=[dict(id='count',label='数量',source='SELF',op='COUNT')],relations=[]))
  m=t.model('load',schema);mid=m['id'];menu=t.menu(mid)
  def node(id):return dict(id=id,name=id,approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields={f['key']:'EDIT' for f in fs},before=[],after=[])
  f=t.flow('loadflow',dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=[node('nreview')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS']))
  users=[t.employee() for _ in range(10)]
  for who,s in users:
   for resource in [menu,'records:read','records:write','workflow:read','workflow:start','workflow:approve','workflow:tasks','model:'+mid+':read','model:'+mid+':create','model:'+mid+':edit','flow:'+f['id']+':start']:t.grant(resource,who)
  lock=threading.Lock();events=[];peak=0;active=0
  def register(kind,id):
   with lock:t.fx.register(kind,id)
  def seed(pair):
   who,s=pair;items=[]
   for i in range(100):
    r=t.req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP '+who+' '+str(i),amount=i+1,state='A')),s);register('records',r['id']);items.append(r)
   return items
  with ThreadPoolExecutor(max_workers=10) as pool:records=list(pool.map(seed,users))
  t.check('1000 API-created rows owned by ten independent employees',len({u for u,s in users})==10 and sum(len(r) for r in records)==1000)
  for who,s in users:assert t.req('GET','/models/'+mid+'/records',session=s)['total']==100
  t.check('All ten sessions retain row ownership isolation',True)
  started=time.perf_counter();warmup=20;duration=180;end=started+warmup+duration
  (OUT/'ready.json').write_text(json.dumps(dict(started=time.time(),duration=duration,warmup=warmup)),'utf8')
  def timed(s,operation,method,path,body=None):
   nonlocal active,peak
   at=time.perf_counter()
   with lock:active+=1;peak=max(peak,active)
   status=0;error='';payload=None
   try:
    r=call(s,method,'/api'+path,**({'json':body} if body is not None else {}));status=r.status_code
    if r.ok:payload=r.json()
    else:error=r.text[:200]
   except Exception as e:error=type(e).__name__
   finally:
    elapsed=(time.perf_counter()-at)*1000
    with lock:active-=1;events.append(dict(operation=operation,ms=round(elapsed,2),status=status,error=error,phase='warmup' if at-started<warmup else 'steady'))
   if status!=200:raise RuntimeError(operation+' '+str(status)+' '+error)
   return payload
  def worker(i):
   who,s=users[i];rng=random.Random(i);n=0;row=records[i][0];base='/models/'+mid+'/records';flows=0
   while time.perf_counter()<end:
    op=n%12;n+=1
    if op in [0,1,2,3]:timed(s,'list','GET',base+'?page='+str(rng.randint(1,10))+'&pageSize=10')
    elif op==4:timed(s,'search','GET',base+'?q=TEMP&pageSize=10')
    elif op==5:timed(s,'metrics','GET','/models/'+mid+'/workspaces/main/metrics')
    elif op in [6,7]:timed(s,'detail','GET',base+'/'+row['id'])
    elif op==8:row=timed(s,'save','PUT',base+'/'+row['id'],dict(version=row['version'],data={**row['data'],'amount':n}))
    elif op==9:timed(s,'tasks','GET','/flows/tasks?pageSize=10')
    elif op==10:timed(s,'navigation','GET','/auth/navigation?path=/ledger/'+mid+'&admin=false')
    else:
     r=timed(s,'create','POST',base,dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP concurrent approval',amount=n,state='A'),workflow=dict(id=f['id'],version=1,revision=0)));register('records',r['id'])
     run=timed(s,'start','POST','/flows/runs',dict(workflowId=f['id'],workflowVersion=1,recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())));register('runs',run['id'])
     run=timed(s,'approve','POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='TEMP concurrency',patch={}))
     assert run['status']=='APPROVED',run['status'];flows+=1
    time.sleep(rng.uniform(.5,1.2))
   return dict(identity=who,iterations=n,approved=flows)
  print('RUNNING ten independent identities: 20s warmup + 180s steady workload',flush=True)
  with ThreadPoolExecutor(max_workers=10) as pool:
   futures=[pool.submit(worker,i) for i in range(10)];results=[];failures=[]
   for future in futures:
    try:results.append(future.result())
    except Exception as e:failures.append(str(e))
  stats={}
  thresholds={'list':500,'search':500,'detail':500,'save':800,'create':800,'start':1500,'approve':1500}
  steady=[e for e in events if e['phase']=='steady']
  for op in sorted({e['operation'] for e in events}):
   subset=[e for e in steady if e['operation']==op];ms=[e['ms'] for e in subset]
   stats[op]=dict(count=len(ms),p50=quantile(ms,.5),p95=quantile(ms,.95),p99=quantile(ms,.99),max=max(ms,default=0),errors=sum(e['status']!=200 for e in subset),budget=thresholds.get(op))
  report=dict(conditions='Local loopback Java/PostgreSQL/Redis, real permissions and audit, 10 independent employees, 1000 initial records, .5–1.2s think time. Not 50-user production capacity acceptance.',steadySeconds=duration,warmupSeconds=warmup,elapsedSeconds=round(time.perf_counter()-started,2),peakRequests=peak,identities=10,completed=results,failures=failures,requests=len(events),steadyRequests=len(steady),stats=stats,events=events)
  (OUT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
  t.check('All ten independently authenticated workers complete sustained mixed traffic',len(results)==10 and not failures)
  t.check('Sustained requests have zero HTTP errors',all(e['status']==200 for e in events))
  t.check('Each employee completes actual start/approve/archive cycles',all(r['approved']>0 for r in results))
  t.check('Existing latency budgets hold at ten-user workload',all(stats[k]['p95'] is not None and stats[k]['p95']<=v for k,v in thresholds.items()))
if __name__=='__main__':main()
