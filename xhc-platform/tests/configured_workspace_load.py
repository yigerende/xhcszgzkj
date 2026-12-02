"""50 real identities, live scope/audit, mixed workspace operations. Local instance only."""
import json,time,uuid,threading,random,statistics,sys
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client
from audit import sql
OUT=ROOT/'docs/verification/configured-workspaces';STATE=ROOT/'.local/rd-load-state.json'
def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 retained=json.loads((ROOT/'.local/performance-state.json').read_text('utf-8'));assert len(retained['users'])==50 and retained.get('cleaned')
 a=login('admin');saved=[];events=[];fixture=[];lock=threading.Lock();realistic='--realistic' in sys.argv;tag='研发容量验收-'+uuid.uuid4().hex[:8]
 def req(method,path,data=None,s=a):
  r=call(s,method,'/api'+path,**({'json':data} if data is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:100]);return r.json()
 def persist():STATE.write_text(json.dumps(dict(saved=saved,fixtures=fixture,tag=tag),ensure_ascii=False,indent=2),'utf-8')
 try:
  accounts={u['username']:u for u in req('GET','/admin/users')}
  for user in retained['users']:
   u=accounts[user];assert not u['enabled'];saved.append(u);persist()
   req('PUT','/admin/users/'+user+'/state',dict(version=u['version'],enabled=True))
   fresh=next(x for x in req('GET','/admin/users') if x['username']==user)
   req('PUT','/admin/access/users/'+user,dict(version=fresh['version'],orgId=u['orgId'],securityLevel=u['securityLevel'],roles=list(dict.fromkeys(u['roleIds']+['RD_MEMBER'])),positions=u['positionIds']))
  project=req('GET','/models/rd_project/workspaces/main/records?q=研发验收')['items'][0];pref={'id':project['id'],'label':project['title']}
  for i,user in enumerate(retained['users']):
   t=req('POST','/models/rd_task/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title=tag+' 任务'+str(i),project=pref,task_type='原理图',assignee={'id':user,'label':user},status='待分配',priority='正常项目',acceptance='仅用于容量验收',plan_start='2026-10-27',plan_end='2026-11-01',estimated_hours=8)))
   fixture.append(t['id']);persist()
  print('Prepared 50 scoped task fixtures and enabled 50 isolated identities.',flush=True)
  barrier=threading.Barrier(50)
  def auth(i):
   s=client();s.headers['X-XHC-Surface']='portal';c=call(s,'GET','/api/auth/csrf').json();barrier.wait(timeout=90);r=call(s,'POST','/api/auth/login',data={'username':retained['users'][i],'password':retained['password']},headers={c['headerName']:c['token']});assert r.status_code==200
   c=call(s,'GET','/api/auth/csrf').json();s.headers[c['headerName']]=c['token'];return s
  with ThreadPoolExecutor(max_workers=50) as pool:sessions=list(pool.map(auth,range(50)))
  epoch=time.monotonic();duration=120 if realistic else 60;warmup=20 if realistic else 15;barrier=threading.Barrier(50)
  def timed(s,kind,method,path,data=None):
   begin=time.monotonic()
   try:r=call(s,method,'/api'+path,**({'json':data} if data is not None else {}));status=r.status_code;body=r.json()
   except Exception:status=0;body={}
   with lock:events.append(dict(kind=kind,status=status,ms=round((time.monotonic()-begin)*1000,2),at=round(begin-epoch,2)))
   return body
  def worker(i):
   s=sessions[i];rng=random.Random(i);barrier.wait(timeout=60);n=0
   while time.monotonic()-epoch<duration+warmup:
    if i<25:
     timed(s,'scoped-list','GET','/models/rd_task/workspaces/mine/records?pageSize=10')
     if n%3==0:timed(s,'scoped-summary','GET','/models/rd_task/workspaces/mine/metrics')
    elif i<40:
     path='/models/rd_task/records/'+fixture[i];r=timed(s,'detail','GET',path)
     if 'data' in r:timed(s,'audited-write','PUT',path,dict(version=r['version'],data={**r['data'],'risk':'容量验收轮次 '+str(n)}))
    else:
     timed(s,'navigation','GET','/auth/navigation?path=/model-view/rd_task/mine')
     if n%2==0:timed(s,'project-summary','GET','/models/rd_project/workspaces/main/metrics')
    n+=1;time.sleep(rng.uniform(2,5) if realistic else rng.uniform(.15,.35))
   return i
  with ThreadPoolExecutor(max_workers=50) as pool:finished=list(pool.map(worker,range(50)))
  measured=[x for x in events if x['at']>=warmup];report={}
  for kind in sorted({x['kind'] for x in measured}):
   xs=[x for x in measured if x['kind']==kind];v=sorted(x['ms'] for x in xs);report[kind]=dict(count=len(v),p50=v[len(v)//2],p95=v[min(len(v)-1,int(len(v)*.95))],p99=v[min(len(v)-1,int(len(v)*.99))],maximum=max(v),failures=sum(x['status']!=200 for x in xs))
  result=dict(tag=tag,identities=len(finished),warmupSeconds=warmup,measuredSeconds=duration,authorization=True,audit=True,profile='50 active with 2–5s think time' if realistic else '50 tight-loop stress 0.15–0.35s',source='loopback real HTTP, not real device or production capacity',groups=report,events=events)
  (OUT/('capacity-'+tag+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8');print(json.dumps({k:v for k,v in result.items() if k!='events'},ensure_ascii=False),flush=True)
  assert all(x['status']==200 for x in measured),'Unexpected status in measured traffic'
 finally:
  # Archive only our labelled task IDs; restore exactly the original memberships and disabled state.
  for id in fixture:
   r=req('GET','/models/rd_task/records/'+id)
   if not r['archived']:req('POST','/models/rd_task/records/'+id+'/archive',dict(version=r['version']))
  for old in saved:
   u=next(x for x in req('GET','/admin/users') if x['username']==old['username'])
   req('PUT','/admin/access/users/'+old['username'],dict(version=u['version'],orgId=old['orgId'],securityLevel=old['securityLevel'],roles=old['roleIds'],positions=old['positionIds']))
   u=next(x for x in req('GET','/admin/users') if x['username']==old['username']);req('PUT','/admin/users/'+old['username']+'/state',dict(version=u['version'],enabled=False))
  persist();print('Restored memberships, disabled all 50 test identities, archived own 50 tasks.',flush=True)
if __name__=='__main__':main()
