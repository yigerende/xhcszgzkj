"""Focused 50-person collaboration burst/mixed test, not a 30-minute capacity signoff.
Reuses existing isolated capacity identities; restores their enabled state through audited APIs.
"""
import json,time,threading,uuid,statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import requests
from smoke import ROOT,login,call
from audit import sql
OUT=ROOT/'docs/verification/collaboration';OUT.mkdir(parents=True,exist_ok=True)
def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 state=json.loads((ROOT/'.local/performance-state.json').read_text(encoding='utf8'));assert state.get('cleaned') and len(state['users'])==50
 admin=login('admin');profiles={u['username']:u for u in call(admin,'GET','/api/admin/users').json()};changed=[];sessions=[];created=[];samples=[];errors=[];lock=threading.Lock();inflight=0;peak=0;tag='CW-LOAD-'+uuid.uuid4().hex[:6];base='http://127.0.0.1:15176'
 def read(s,kind,method,path,body=None):
  nonlocal inflight,peak
  started=time.perf_counter()
  with lock:inflight+=1;peak=max(peak,inflight)
  status=0
  try:
   r=s.request(method,base+path,json=body,timeout=30);status=r.status_code
   if status!=200:
    with lock:errors.append({'kind':kind,'status':status})
    return None
   return r.json()
  except requests.RequestException as e:
   with lock:errors.append({'kind':kind,'error':type(e).__name__})
   return None
  finally:
   with lock:samples.append({'kind':kind,'status':status,'ms':round((time.perf_counter()-started)*1000,2)});inflight-=1
 try:
  for user in state['users']:
   if not profiles[user]['enabled']:
    r=call(admin,'PUT','/api/admin/users/'+user+'/state',json={'version':profiles[user]['version'],'enabled':True});r.raise_for_status();changed.append(user)
  print('50 fixture identities enabled through audited commands',flush=True)
  def authenticate(user):
   s=requests.Session();s.trust_env=False;s.headers['X-XHC-Surface']='portal';c=s.get(base+'/api/auth/csrf',timeout=30).json();r=s.post(base+'/api/auth/login',data={'username':user,'password':state['password']},headers={c['headerName']:c['token']},timeout=30);r.raise_for_status();c=s.get(base+'/api/auth/csrf',timeout=30).json();s.headers[c['headerName']]=c['token'];return s
  # Separate login setup from measured concurrent work; no shared sessions.
  with ThreadPoolExecutor(max_workers=10) as pool:sessions=list(pool.map(authenticate,state['users']))
  barrier=threading.Barrier(50)
  def employee(i):
   s=sessions[i];barrier.wait(timeout=30)
   for route,kind in [('/api/portal/layout','portal'),('/api/notices','notices'),('/api/calendar','calendar'),('/api/messages/summary','unread'),('/api/messages','messages')]:read(s,kind,'GET',route)
   start=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat();end=(datetime.now(timezone.utc)+timedelta(days=1,hours=1)).isoformat()
   e=read(s,'calendar-create','POST','/api/calendar',{'title':tag+' '+str(i),'startsAt':start,'endsAt':end,'participants':[],'targetType':None,'requestId':str(uuid.uuid4())})
   if e:
    with lock:created.append((i,e['id']))
    read(s,'calendar-detail','GET','/api/calendar/'+e['id'])
    read(s,'calendar-complete','POST','/api/calendar/'+e['id']+'/status',{'version':e['version'],'status':'COMPLETED'})
   for repeat in range(2):
    time.sleep(2+(i%4)*.25)
    read(s,'calendar-list','GET','/api/calendar?q='+tag);read(s,'notices','GET','/api/notices');read(s,'unread','GET','/api/messages/summary')
  before=int(sql('SELECT count(*) FROM audit_event'));began=time.perf_counter()
  with ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(employee,range(50)))
  elapsed=time.perf_counter()-began;after=int(sql('SELECT count(*) FROM audit_event'))
  def percentile(a,p):return sorted(a)[min(len(a)-1,int((len(a)-1)*p))]
  metrics={}
  for kind in sorted(set(x['kind'] for x in samples)):
   values=[x['ms'] for x in samples if x['kind']==kind and x['status']==200];metrics[kind]={'n':len(values),'p50':percentile(values,.5),'p95':percentile(values,.95),'p99':percentile(values,.99),'max':max(values)} if values else {'n':0}
  result={'identities':50,'peakInFlight':peak,'elapsedSeconds':round(elapsed,2),'requests':len(samples),'throughput':round(len(samples)/elapsed,2),'errors':errors,'auditRowsAdded':after-before,'metrics':metrics,'samples':samples,'environment':'Local loopback production-build preview on 15176, PostgreSQL 15432, Redis 16379, current authorization and audit enabled','scope':'Short burst + calendar writes + 2 mixed cycles; not the 5-minute warmup/30-minute mixed capacity acceptance'}
  (OUT/'load-50.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8');print(json.dumps({k:v for k,v in result.items() if k!='samples'},ensure_ascii=False),flush=True)
  assert not errors,errors
 finally:
  for i,eid in created:
   r=read(sessions[i],'cleanup-read','GET','/api/calendar/'+eid)
   if r and r['status']=='ACTIVE':read(sessions[i],'cleanup-cancel','POST','/api/calendar/'+eid+'/status',{'version':r['version'],'status':'CANCELLED'})
  current={u['username']:u for u in call(admin,'GET','/api/admin/users').json()}
  for user in changed:call(admin,'PUT','/api/admin/users/'+user+'/state',json={'version':current[user]['version'],'enabled':False}).raise_for_status()
  print('Original state of 50 fixture identities restored; history retained',flush=True)
if __name__=='__main__':main()
