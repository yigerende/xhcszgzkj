"""Short active-50 API probe; distinct employees, live scopes and audits, cleaned fixtures.
This is a local bounded sample, not browser/production capacity acceptance.
"""
import sys,json,uuid,secrets,time,statistics,threading
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,client,call,check
from fixture_cleanup import FixtureCleanup
from cleanup_test_data import rows
OUT=ROOT/'docs/verification/people-finance-continuity';OUT.mkdir(parents=True,exist_ok=True)
a=login('admin');fixture=FixtureCleanup();users=[];sessions=[];metrics=[];tag='hp50_'+uuid.uuid4().hex[:6]
def req(method,path,body=None):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise RuntimeError(method+' '+path+' '+str(r.status_code))
 return r.json()
def main():
 for i in range(50):
  name=tag+'_'+str(i);password=secrets.token_urlsafe(20)
  req('POST','/admin/users',dict(username=name,displayName='并发验收 '+name,orgId='example',securityLevel=30,roles=['EMPLOYEE'],positions=[],password=password));users.append(name)
  r=req('POST','/models/hr_profile/records',dict(schemaVersion=req('GET','/models/hr_profile')['version'],requestId=str(uuid.uuid4()),data=dict(title='并发验收 '+name,person={'id':name,'label':name},employee_no=name,department={'id':'example','label':'example'},employment='正式',status='在职',join_date='2026-01-01')));fixture.register('records',r['id'])
  s=client();t=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data=dict(username=name,password=password),headers={t['headerName']:t['token']});assert r.status_code==200;sessions.append(s)
  if (i+1)%10==0:print('Prepared',i+1,'isolated employees',flush=True)
 gate=threading.Barrier(50)
 paths=['/auth/navigation?path=%2Fledger%2Fhr_profile&admin=false','/portal/layout','/models/hr_profile/workspaces/main/records','/models/hr_training_record/workspaces/main/records','/models/pay_slip/workspaces/main/records']
 def worker(i):
  s=sessions[i];local=[];gate.wait()
  for cycle in range(3):
   for offset in range(5):
    path=paths[(offset+i)%5];begin=time.perf_counter();r=call(s,'GET','/api'+path);elapsed=(time.perf_counter()-begin)*1000
    valid=r.status_code==200
    if valid and path.endswith('/hr_profile/workspaces/main/records'):
     data=r.json();valid=data['total']==1 and all(x['data']['person']['id']==users[i] for x in data['items'])
    local.append(dict(path=path,ms=round(elapsed,2),status=r.status_code,scopeOk=valid))
  return local
 begin=time.perf_counter()
 with ThreadPoolExecutor(max_workers=50) as pool:
  for result in pool.map(worker,range(50)):metrics.extend(result)
 elapsed=time.perf_counter()-begin
 result=dict(actorCount=50,requests=len(metrics),seconds=round(elapsed,2),requestsPerSecond=round(len(metrics)/elapsed,2),errors=sum(not x['scopeOk'] for x in metrics),scope='local API / 50 own profiles / empty salary and training / live auth and audit',endpoints={})
 for path in paths:
  times=sorted(x['ms'] for x in metrics if x['path']==path);result['endpoints'][path]=dict(statusCounts={str(status):sum(x['path']==path and x['status']==status for x in metrics) for status in {x['status'] for x in metrics if x['path']==path}},count=len(times),p50=times[len(times)//2],p95=times[int(len(times)*.95)-1],max=max(times))
 (OUT/(tag+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
 check('50 distinct active employee reads preserve scope and succeed',result['errors']==0)
if __name__=='__main__':
 try:main()
 finally:
  try:fixture.cleanup()
  finally:
   all_users={x['username']:x for x in req('GET','/admin/users')}
   for name in users:req('PUT','/admin/users/'+name+'/state',dict(version=all_users[name]['version'],enabled=False))
   (OUT/(tag+'-cleanup.json')).write_text(json.dumps(dict(fixtureId=fixture.id,usersDisabled=len(users),recordsRemaining=len(rows("SELECT id FROM model_record WHERE NOT archived AND id IN ("+','.join("'"+x+"'" for x in fixture.records)+")")) if fixture.records else 0),indent=2),'utf-8')
