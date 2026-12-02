"""Short CRM load with 50 retained independent identities, real authorization and audit.
Not a 30-minute capacity signoff. Uses no production accounts or shared policy changes.
"""
import json,time,uuid,threading,statistics,hashlib,platform
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from smoke import ROOT,login,call,client,credentials
from audit import sql,literal

def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    state=json.loads((ROOT/'.local/performance-state.json').read_text(encoding='utf-8'))
    assert state['cleaned'] and len(state['users'])==50
    users=state['users'];prefix='CRM-CAP-'+uuid.uuid4().hex[:8]
    a=login('admin');enabled=[];samples=[];lock=threading.Lock();active=0;maximum=0;records=[]
    def admin(method,path,body=None):
        r=call(a,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
    def timed(s,label,method,path,body=None):
        nonlocal active,maximum
        with lock:active+=1;maximum=max(maximum,active)
        started=time.perf_counter();code=0;result=None
        try:
            r=call(s,method,path,**({'json':body} if body is not None else {}));code=r.status_code
            if code==200:result=r.json()
        except Exception:code=0
        finally:
            duration=(time.perf_counter()-started)*1000
            with lock:active-=1;samples.append({'operation':label,'status':code,'ms':round(duration,2)})
        if code!=200:raise AssertionError((label,code))
        return result
    barrier=threading.Barrier(50)
    def work(index):
        s=client();token=call(s,'GET','/api/auth/csrf').json()
        r=call(s,'POST','/api/auth/login',data={'username':users[index],'password':state['password']},headers={token['headerName']:token['token']});assert r.status_code==200
        token=call(s,'GET','/api/auth/csrf').json();s.headers[token['headerName']]=token['token']
        r=call(s,'POST','/api/crm/records/customers',json={'requestId':str(uuid.uuid4()),'name':prefix+' '+str(index),'data':{'level':'B 重点客户'},'securityLevel':0});assert r.status_code==200,r.status_code
        own=r.json();records.append(own['id']);barrier.wait(timeout=90)
        for roundno in range(4):
            timed(s,'list','GET','/api/crm/records/customers?page=1&pageSize=10&tab=mine')
            timed(s,'detail','GET','/api/crm/records/customers/'+own['id'])
            timed(s,'catalog','GET','/api/crm/catalog')
            timed(s,'stats','GET','/api/crm/records/customers/stats')
            own=timed(s,'save','PUT','/api/crm/records/customers/'+own['id'],{'version':own['version'],'name':own['name'],'data':{**own['data'],'region':'验收-'+str(roundno)},'customerId':None,'securityLevel':0})
            time.sleep(.15)
        s.close()
    started=time.perf_counter();failures=[]
    try:
        all_users={u['username']:u for u in admin('GET','/api/admin/users')}
        for user in users:
            u=all_users[user];assert not u['enabled']
            admin('PUT','/api/admin/users/'+user+'/state',{'version':u['version'],'enabled':True});enabled.append(user)
        print('50 independent fixture identities enabled; starting CRM mixed load.',flush=True)
        started=time.perf_counter()
        with ThreadPoolExecutor(max_workers=50) as pool:
            futures=[pool.submit(work,i) for i in range(50)]
            for f in futures:
                try:f.result()
                except Exception as exc:failures.append(str(exc))
        elapsed=time.perf_counter()-started
        grouped={}
        for op in ['list','detail','catalog','stats','save']:
            rows=[s for s in samples if s['operation']==op];values=sorted(s['ms'] for s in rows)
            if not values:continue
            pct=lambda n:values[min(len(values)-1,int((len(values)-1)*n))]
            grouped[op]={'requests':len(rows),'p50':pct(.5),'p95':pct(.95),'p99':pct(.99),'max':values[-1],'errors':sum(s['status']!=200 for s in rows)}
        ids=','.join(literal(i) for i in records)
        audit_count=int(sql("SELECT count(*) FROM audit_event WHERE stage='BUSINESS' AND action='crm:edit' AND resource_id IN ("+ids+")")) if records else 0
        report={'prefix':prefix,'identities':50,'host':platform.platform(),'test':'Short synchronized CRM burst, 4 rounds of list/detail/catalog/stats/save per identity; no think-time realism or production/browser claims','elapsedSeconds':round(elapsed,2),'throughput':round(len(samples)/elapsed,2),'maxInFlight':maximum,'requests':len(samples),'unexpectedErrors':sum(s['status']!=200 for s in samples),'failures':failures,'successfulSaveAudits':audit_count,'expectedSaveAudits':200,'metricsMs':grouped,'samples':samples,'backendSha256':hashlib.sha256((ROOT/'server/target/xhc-server.jar').read_bytes()).hexdigest()}
        (ROOT/'docs/verification/crm/capacity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k not in ['samples']},ensure_ascii=False),flush=True)
        assert not failures and audit_count==200
    finally:
        all_users={u['username']:u for u in admin('GET','/api/admin/users')}
        for user in enabled:
            u=all_users[user]
            if u['enabled']:admin('PUT','/api/admin/users/'+user+'/state',{'version':u['version'],'enabled':False})
        print('Restored test identities to disabled; no shared policies changed, data/audits retained.',flush=True)

if __name__=='__main__':main()
