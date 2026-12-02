"""Short read-only 50-identity regression; restores original account states through audited APIs."""
import json,time,threading,random,sys
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client
from audit import sql
OUT=ROOT/'docs/verification/portal-navigation-motion';OUT.mkdir(parents=True,exist_ok=True)
STATE=ROOT/'.local/portal-motion-load-state.json'
def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 retained=json.loads((ROOT/'.local/performance-state.json').read_text('utf-8'));assert retained.get('cleaned') and len(retained['users'])==50
 a=login('admin');profiles={u['username']:u for u in call(a,'GET','/api/admin/users').json()};changed=[];sessions=[];events=[];errors=[];lock=threading.Lock();inflight=0;peak=0
 assert all(not profiles[u]['enabled'] for u in retained['users'])
 def persist(done=False):STATE.write_text(json.dumps(dict(users=changed,restored=done),indent=2),'utf-8')
 def timed(s,kind,path,epoch):
  nonlocal inflight,peak
  t=time.monotonic();status=0
  with lock:inflight+=1;peak=max(peak,inflight)
  try:
   r=call(s,'GET','/api'+path);status=r.status_code
   if status!=200:
    with lock:errors.append(dict(kind=kind,status=status))
  except Exception as e:
   with lock:errors.append(dict(kind=kind,error=type(e).__name__))
  finally:
   with lock:events.append(dict(kind=kind,status=status,ms=round((time.monotonic()-t)*1000,2),at=round(t-epoch,2)));inflight-=1
 try:
  for user in retained['users']:
   changed.append(user);persist()
   call(a,'PUT','/api/admin/users/'+user+'/state',json=dict(version=profiles[user]['version'],enabled=True)).raise_for_status()
  def authenticate(user):
   s=client();s.headers['X-XHC-Surface']='portal';csrf=call(s,'GET','/api/auth/csrf').json()
   call(s,'POST','/api/auth/login',data=dict(username=user,password=retained['password']),headers={csrf['headerName']:csrf['token']}).raise_for_status();return s
  with ThreadPoolExecutor(max_workers=10) as pool:sessions=list(pool.map(authenticate,retained['users']))
  before=int(sql('SELECT count(*) FROM audit_event'));epoch=time.monotonic();barrier=threading.Barrier(50)
  (OUT/'load-running.json').write_text(json.dumps(dict(started=True)),'utf-8')
  print('50 identities authenticated; 10s warmup + 60s measured reads starting.',flush=True)
  routes=[('portal','/portal/layout'),('portal-options','/portal/options?pageSize=10'),('navigation','/auth/navigation?path=/'),('messages','/messages?pageSize=10'),('notices','/notices?pageSize=10'),('calendar','/calendar?pageSize=10')]
  def worker(i):
   rng=random.Random(i);s=sessions[i];barrier.wait(timeout=20);cycle=0
   while time.monotonic()-epoch<70:
    kind,path=routes[cycle%len(routes)];timed(s,kind,path,epoch);cycle+=1
    time.sleep(rng.uniform(1,2))
  with ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(worker,range(50)))
  measured=[e for e in events if e['at']>=10];groups={}
  for kind in sorted({e['kind'] for e in measured}):
   es=[e for e in measured if e['kind']==kind];v=sorted(e['ms'] for e in es)
   groups[kind]=dict(count=len(v),p50ms=v[len(v)//2],p95ms=v[min(len(v)-1,int(len(v)*.95))],maxMs=max(v),failures=sum(e['status']!=200 for e in es))
  result=dict(identities=50,peakInFlight=peak,warmupSeconds=10,measuredSeconds=60,thinkTimeSeconds=[1,2],requests=len(events),measuredRequests=len(measured),groups=groups,errors=errors,auditRowsAdded=int(sql('SELECT count(*) FROM audit_event'))-before,authorization=True,audit=True,scope='Local short read-only backend regression with actual current grants, not production capacity or 50 simultaneous browsers',events=events)
  (OUT/'load-50.json').write_text(json.dumps(result,indent=2),'utf-8');print(json.dumps({k:v for k,v in result.items() if k!='events'},ensure_ascii=False),flush=True)
  assert not errors
 finally:
  current={u['username']:u for u in call(a,'GET','/api/admin/users').json()}
  for user in changed:
   if current[user]['enabled']:call(a,'PUT','/api/admin/users/'+user+'/state',json=dict(version=current[user]['version'],enabled=False)).raise_for_status()
  persist(True);(OUT/'load-running.json').unlink(missing_ok=True)
  final={u['username']:u for u in call(a,'GET','/api/admin/users').json()}
  assert all(not final[u]['enabled'] and final[u]['roleIds']==profiles[u]['roleIds'] for u in changed)
  print('All 50 fixture accounts restored to disabled; roles unchanged; no business records created.',flush=True)
if __name__=='__main__':main()
