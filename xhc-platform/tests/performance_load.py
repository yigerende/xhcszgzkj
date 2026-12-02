"""50 independent active sessions, authenticated audited HTTP through production-build proxy.
Default: 5 min warmup + 30 min measured mixed workload. Local isolated fixture state required.
"""
import argparse,json,time,threading,random,uuid,statistics,hashlib,platform,subprocess,socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests,psutil,redis
from smoke import ROOT,credentials
from audit import sql,tools

def main():
    p=argparse.ArgumentParser();p.add_argument('--warmup',type=int,default=300);p.add_argument('--duration',type=int,default=1800);args=p.parse_args()
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    state=json.loads((ROOT/'.local/performance-state.json').read_text(encoding='utf-8'));assert state['prepared'] and len(state['users'])==50 and not state.get('cleaned'), 'Capacity fixtures already deactivated; prepare a fresh isolated fixture set'
    stamp=time.strftime('%Y%m%d-%H%M%S');out=ROOT/'docs/verification/performance'/stamp;out.mkdir(parents=True,exist_ok=True)
    lock=threading.Lock();events=[];failures=[];samples=[];inflight=0;peak=0;cycles=[0]*50;stop=threading.Event();barrier=threading.Barrier(50);epoch=time.monotonic();sessions=[]
    mid=state['model'];fid=state['flow'];base='http://127.0.0.1:15176';finished=[];created=[]
    def call(s,kind,method,path,body=None,expected=(200,),raw=None):
        nonlocal inflight,peak
        started=time.monotonic()
        with lock:inflight+=1;peak=max(peak,inflight)
        code=0
        try:
            r=s.request(method,base+path,json=body,data=raw,timeout=30);code=r.status_code
            if code not in expected:
                with lock:failures.append({'kind':kind,'status':code,'path':path.split('?')[0],'at':round(started-epoch,3)})
            return r
        except requests.RequestException as ex:
            # Keep protocol diagnostics, never request headers, cookies or body.
            cause=ex;chain=[]
            for _ in range(6):
                chain.append({'type':type(cause).__name__,'errno':getattr(cause,'errno',None)})
                nested=cause.__cause__ or cause.__context__
                if nested is None:break
                cause=nested
            with lock:failures.append({'kind':kind,'status':0,'error':type(ex).__name__,'causes':chain,'at':round(started-epoch,3)})
            return None
        finally:
            elapsed=(time.monotonic()-started)*1000
            with lock:events.append({'user':s.user,'kind':kind,'status':code,'ms':round(elapsed,3),'at':round(started-epoch,3),'phase':'burst' if started-epoch<0 else 'warmup' if started-epoch<args.warmup else 'measured'});inflight-=1
    def authenticate(i):
        s=requests.Session();s.trust_env=False;s.user=i;s.headers['X-XHC-Surface']='admin' if i>=45 else 'portal'
        token=s.get(base+'/api/auth/csrf',timeout=20).json();s.headers[token['headerName']]=token['token'];barrier.wait(timeout=60)
        r=call(s,'login','POST','/api/auth/login',raw={'username':state['users'][i],'password':state['password']})
        if r is None or r.status_code!=200:raise RuntimeError('Login burst failed for test user '+str(i))
        token=s.get(base+'/api/auth/csrf',timeout=20).json();s.headers[token['headerName']]=token['token']
        call(s,'portal-burst','GET','/api/auth/me');call(s,'portal-burst','GET','/api/messages');return s
    before=json.loads(sql("SELECT json_build_object('records',(SELECT count(*) FROM model_record),'decisions',(SELECT count(*) FROM workflow_decision),'audit',(SELECT count(*) FROM audit_event),'jobs',(SELECT count(*) FROM notification_job))"))
    with ThreadPoolExecutor(max_workers=50) as pool:sessions=list(pool.map(authenticate,range(50)))
    native_docs={}
    for i in range(30,35):
        session=sessions[i]
        categories=call(session,'fixture','GET','/api/documents/categories').json()['items']
        response=call(session,'fixture','POST','/api/documents/native',{'categoryId':categories[0]['id'],'title':'CAPACITY CLOUD '+stamp+' '+str(i),'requestId':str(uuid.uuid4())})
        assert response.status_code==200,'Native fixture creation denied'
        doc=response.json();client='capacity-'+stamp+'-'+str(i)
        assert call(session,'fixture','PUT','/api/documents/'+doc['id']+'/presence',{'clientId':client}).status_code==200
        native_docs[i]={'id':doc['id'],'client':client,**call(session,'fixture','GET','/api/documents/'+doc['id']+'/native').json()}
    native_path=ROOT/'.local/performance-native-documents.json'
    previous=json.loads(native_path.read_text('utf8')) if native_path.exists() else []
    previous.extend({'user':state['users'][i],'id':d['id']} for i,d in native_docs.items())
    native_path.write_text(json.dumps(previous),'utf8')
    burst=[dict(e,phase='burst') for e in events];events.clear();epoch=time.monotonic();end=epoch+args.warmup+args.duration
    def worker(i):
        s=sessions[i];rng=random.Random(i+42);n=0
        while time.monotonic()<end and not stop.is_set():
            try:
                if i<20:
                    if n%4==0:call(s,'page-read','GET','/api/auth/me')
                    call(s,'list','GET',f'/api/models/{mid}/records?page={rng.randint(1,60)}')
                    if n%3==0:call(s,'messages','GET','/api/messages?unread=true')
                    if n%4==0:call(s,'documents','GET','/api/documents?pageSize=10')
                    if n%5==0:call(s,'portal-config','GET','/api/portal/layout')
                elif i<30:
                    r=call(s,'search','GET',f'/api/models/{mid}/records?q={rng.randrange(1000)}&page=1')
                    if r is not None and r.status_code==200 and r.json()['items']:
                        row=rng.choice(r.json()['items']);call(s,'detail','GET',f'/api/models/{mid}/records/'+row['id'])
                elif i<40:
                    data={'title':f'CAPACITY LIVE {state["tag"]} U{i} N{n}','customer':'C'+str(n%100),'delivery':'2026-12-31','notes':'Live audited capacity fixture','items':[{'product':'CAP-MAT-'+str(k),'quantity':2+k,'price':12.35} for k in range(5)]}
                    r=call(s,'save','POST',f'/api/models/{mid}/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':data})
                    if r is not None and r.status_code==200:
                        record=r.json();created.append(record['id'])
                        if n%3==0:
                            r=call(s,'submit','POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'workflowRevision':0,'recordId':record['id'],'recordVersion':record['version'],'requestId':str(uuid.uuid4())})
                        else:call(s,'save','PUT',f'/api/models/{mid}/records/'+record['id'],{'version':record['version'],'data':{**record['data'],'notes':'Updated during concurrent run'}})
                elif i<45:
                    r=call(s,'tasks','GET','/api/flows/inbox?mode=tasks&pageSize=10')
                    if r is not None and r.status_code==200:
                        tasks=[t for t in r.json()['items'] if t['workflow_id']==fid];rng.shuffle(tasks)
                        for task in tasks[:5]:
                            detail=call(s,'task-detail','GET','/api/flows/runs/'+task['id'],expected=(200,404))
                            if detail is None or detail.status_code!=200:continue
                            t=detail.json()
                            done=call(s,'approve','POST','/api/flows/runs/'+t['id']+'/decision',{'version':t['version'],'recordVersion':t['recordVersion'],'taskId':t['taskId'],'decision':'APPROVE','comment':'CAPACITY LIVE approval','patch':{}},expected=(200,404,409))
                            if done is not None and done.status_code==200:finished.append(t['id'])
                else:
                    path=['/api/admin/org','/api/admin/lists/resources?pageSize=10','/api/admin/messages','/api/admin/audit/events?page=1&pageSize=10'][n%4]
                    call(s,['admin-org','admin-access','admin-messages','admin-audit'][n%4],'GET',path)
                    if n%3==0:call(s,'sync-plans','GET','/api/admin/sync-plans?pageSize=10')
                    if n%4==0:call(s,'crm-list','GET','/api/crm/records/customers?pageSize=10')
                if i in native_docs and n%4==0:
                    doc=native_docs[i]
                    response=call(s,'native-save','POST','/api/documents/'+doc['id']+'/native/steps',{'epoch':doc['epoch'],'stepVersion':doc['stepVersion'],'clientId':doc['client'],'requestId':str(uuid.uuid4()),'steps':[{'stepType':'replace','from':1,'to':1,'slice':{'content':[{'type':'text','text':'N'+str(n)+' '}]}}]})
                    if response is not None and response.status_code==200:doc['stepVersion']=response.json()['stepVersion']
                    call(s,'native-read','GET','/api/documents/'+doc['id']+'/native')
                cycles[i]+=1;n+=1
            except Exception as ex:
                with lock:failures.append({'kind':'worker','user':i,'error':type(ex).__name__})
            stop.wait(rng.uniform(2,8))
    proc=psutil.Process(json.loads((ROOT/'.local/processes.json').read_text())['server']['pid']);proc.cpu_percent()
    redis_client=redis.Redis(host="127.0.0.1",port=16379,password=credentials["redis"],socket_timeout=2)
    jstat=Path(tools["java"])/"bin/jstat.exe"
    def monitor():
        while not stop.wait(10):
            try:
                db=json.loads(sql("SELECT json_build_object('active',count(*) FILTER(WHERE state='active'),'lock_waiters',count(*) FILTER(WHERE wait_event_type='Lock'),'max_lock_wait_seconds',coalesce(max(extract(epoch FROM now()-query_start)) FILTER(WHERE wait_event_type='Lock'),0),'connections',count(*)) FROM pg_stat_activity WHERE datname='xhc_enterprise'"))
                ping_start=time.monotonic();redis_client.ping();redis_ms=round((time.monotonic()-ping_start)*1000,3)
                gc_run=subprocess.run([str(jstat),'-gcutil',str(proc.pid)],capture_output=True,text=True,timeout=5)
                gc_lines=gc_run.stdout.strip().splitlines();gc=dict(zip(gc_lines[0].split(),gc_lines[1].split())) if len(gc_lines)>1 else {}
                samples.append({'at':round(time.monotonic()-epoch,2),'cpu_percent':proc.cpu_percent(),'rss_mb':round(proc.memory_info().rss/1048576,2),'redis_ping_ms':redis_ms,'gc':gc,**db})
            except Exception as ex:samples.append({'monitorError':type(ex).__name__})
    monitor_thread=threading.Thread(target=monitor,daemon=True);monitor_thread.start()
    print('50 independent active users running; warmup='+str(args.warmup)+'s measured='+str(args.duration)+'s',flush=True)
    try:
        with ThreadPoolExecutor(max_workers=50) as pool:
            futures=[pool.submit(worker,i) for i in range(50)]
            while time.monotonic()<end:
                stop.wait(min(30,max(0,end-time.monotonic())))
                with lock:print(json.dumps({'elapsed_s':round(time.monotonic()-epoch),'requests':len(events),'inflight':inflight,'unexpected_errors':len(failures),'min_user_cycles':min(cycles)}),flush=True)
            for f in futures:f.result()
    finally:stop.set();monitor_thread.join(timeout=12)
    def quantile(xs,p):return round(sorted(xs)[min(len(xs)-1,int((len(xs)-1)*p))],2) if xs else None
    measured=[e for e in events if e['phase']=='measured'];metrics={}
    for kind in sorted({e['kind'] for e in measured}):
        rows=[e for e in measured if e['kind']==kind];xs=[e['ms'] for e in rows if e['status']==200];metrics[kind]={'count':len(rows),'p50_ms':quantile(xs,.5),'p95_ms':quantile(xs,.95),'p99_ms':quantile(xs,.99),'max_ms':max(xs) if xs else None,'codes':{str(code):sum(e['status']==code for e in rows) for code in sorted({e['status'] for e in rows})}}
    after=json.loads(sql("SELECT json_build_object('records',(SELECT count(*) FROM model_record),'decisions',(SELECT count(*) FROM workflow_decision),'audit',(SELECT count(*) FROM audit_event),'jobs',(SELECT count(*) FROM notification_job))"))
    report={'stamp':stamp,'warmupSeconds':args.warmup,'measurementSeconds':args.duration,'users':50,'nativeEditorUsers':5,'officeLoad':'Not 50 simultaneous ONLYOFFICE editors; Office formats verified in separate real browser tests.','cyclesPerUser':cycles,'peakInFlight':peak,'hikariConfiguredMax':12,'monitoringLimit':'DB active connections are sampled; not exact Hikari borrowed/pending occupancy. Redis ping is a probe, not end-to-end session-operation latency.','throughputMeasured':round(len(measured)/args.duration,3),'metrics':metrics,'unexpectedErrors':failures,'before':before,'after':after,'machine':{'platform':platform.platform(),'cpuLogical':psutil.cpu_count(),'ramGiB':round(psutil.virtual_memory().total/2**30,2)},'serverJarSha256':hashlib.sha256((ROOT/'server/target/xhc-server.jar').read_bytes()).hexdigest(),'network':'Loopback HTTP; production static build served with gzip by local verification proxy','syntheticPreload':{'records':10000,'decisions':50000,'auditRows':100000},'measuredWrites':'Real authenticated HTTP, PostgreSQL, Redis, Flowable and audit enabled','createdRecords':len(created),'approvalCommits':len(finished)}
    (out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(out/'requests.jsonl').write_text('\n'.join(json.dumps(e) for e in burst+events),encoding='utf-8');(out/'resources.json').write_text(json.dumps(samples,indent=2),encoding='utf-8')
    print('Report: '+str(out),flush=True)
    if failures:raise SystemExit(1)

if __name__=='__main__':main()
