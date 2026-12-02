"""Local-only domain actions, durable connector jobs and workflow hook ordering."""
import json,uuid,time,threading
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from concurrent.futures import ThreadPoolExecutor
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
    check('isolated DB',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='actions_'+tag;seen=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            raw=self.rfile.read(int(self.headers.get('Content-Length','0')));seen.append((self.path,self.headers.get('Idempotency-Key'),json.loads(raw)))
            if self.path=='/slow':time.sleep(1.5)
            status=503 if self.path=='/retry' and sum(x[0]=='/retry' for x in seen)<2 else 200
            try:self.send_response(status);self.end_headers();self.wfile.write(b'{}')
            except (ConnectionError,BrokenPipeError):pass
    fixture=ThreadingHTTPServer(('127.0.0.1',18190),Handler);thread=threading.Thread(target=fixture.serve_forever,daemon=True);thread.start()
    def req(method,path,body=None,session=a,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}));
        if r.status_code!=status:print(r.status_code,r.text[:400],flush=True)
        check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
    def grant(id,enabled=True):
        p='/api/admin/access/resources/'+id;v=req('GET',p);rules=[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False}]
        if enabled:rules.append({'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False})
        req('PUT',p,{**v['resource'],'rules':rules})
    def action(name,definition):
        r=req('POST','/api/admin/business-actions',{'id':name+'_'+tag,'name':name+' 动作验收','modelId':mid,'modelVersion':1,'definition':definition});r=req('POST','/api/admin/business-actions/'+r['id']+'/publish',{'version':r['version']});grant('action:'+r['id']+':execute');return r
    def connector(name,path,idempotent=False):
        r=req('POST','/api/admin/connectors',{'id':name+'_'+tag,'name':name+' 接口验收','definition':{'url':'http://127.0.0.1:18190'+path,'method':'POST','timeoutMs':500,'headers':{},'idempotent':idempotent},'secret':'FIXTURE-ONLY-'+tag});check('credential never returned','secret_cipher' not in r and r['hasSecret']);r=req('POST','/api/admin/connectors/'+r['id']+'/publish',{'version':r['version']});grant('connector:'+r['id']+':use');return r
    def record():return req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'动作验收 '+tag,'memo':'initial','amount':10}},e)
    def execute(action,rec,request=None,status=200,session=e):return req('POST','/api/models/'+mid+'/records/'+rec['id']+'/actions/'+action['id'],{'actionVersion':action['published_version'],'recordVersion':rec['version'],'requestId':request or str(uuid.uuid4())},session,status)
    def wait_job(id,expected):
        end=time.monotonic()+25
        while time.monotonic()<end:
            current=sql('SELECT status FROM integration_job WHERE id='+literal(id))
            if current==expected:return
            time.sleep(.2)
        raise AssertionError((expected,current))
    try:
        field=lambda key,t='text':dict(key=key,label=key,type=t,required=key=='title',width=1,options=[])
        schema={'titleField':'title','fields':[field('title'),field('memo'),field('amount','money')]}
        req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'业务动作验收 '+tag,'description':'隔离本机验收','schema':schema});req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
        for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op)
        setting=action('set',{'type':'SET_FIELDS','placement':'BOTH','fields':{'memo':{'value':'updated'}}});rec=record();key=str(uuid.uuid4());one=execute(setting,rec,key);two=execute(setting,rec,key);check('duplicate command same execution',one==two);check('record increments once',sql('SELECT version FROM model_record WHERE id='+literal(rec['id']))==str(rec['version']+1));execute(setting,rec,status=409)
        fresh=req('GET','/api/models/'+mid+'/records/'+rec['id'],session=e);grant('action:'+setting['id']+':execute',False);execute(setting,fresh,status=403);grant('action:'+setting['id']+':execute')
        execute(setting,fresh,session=a,status=404)
        make=action('create',{'type':'CREATE_RECORD','placement':'DETAIL','targetModel':mid,'targetVersion':1,'fields':{'title':{'value':'关联创建 '+tag},'memo':{'source':'memo'}}});created=execute(make,fresh);check('related record created once',sql('SELECT owner FROM model_record WHERE id='+literal(created['createdRecordId']))=='employee')
        notification=action('notify',{'type':'NOTIFY','placement':'BOTH','recipient':'OWNER','message':'动作验收提醒'});execute(notification,fresh)
        # Concurrent repeats and competing writes share transaction/audit semantics.
        from concurrent.futures import ThreadPoolExecutor
        c1=login('employee');c2=login('employee');race=record();duplicate=str(uuid.uuid4())
        def issue(session,key):return call(session,'POST','/api/models/'+mid+'/records/'+race['id']+'/actions/'+setting['id'],json={'actionVersion':1,'recordVersion':race['version'],'requestId':key})
        with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda session:issue(session,duplicate),[c1,c2]))
        check('concurrent duplicate command commits once',all(r.status_code==200 for r in responses) and responses[0].json()==responses[1].json() and sql('SELECT version FROM model_record WHERE id='+literal(race['id']))==str(race['version']+1))
        race=record()
        with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda session:issue(session,str(uuid.uuid4())),[c1,c2]))
        check('competing action versions one succeeds',sorted(r.status_code for r in responses)==[200,409])
        conditioned=action('conditioned',{'type':'SET_FIELDS','placement':'BOTH','fields':{'memo':{'value':'condition passed'}},'conditions':[{'field':'amount','op':'GE','value':20}],'match':'ALL'})
        limited=record();check('condition hides ineligible button',all(b['id']!=conditioned['id'] for b in req('GET','/api/models/'+mid+'/records/'+limited['id']+'/actions',session=e)));execute(conditioned,limited,status=409)
        limited=req('PUT','/api/models/'+mid+'/records/'+limited['id'],{'version':limited['version'],'data':{**limited['data'],'amount':30}},e);check('condition exposes eligible button',any(b['id']==conditioned['id'] for b in req('GET','/api/models/'+mid+'/records/'+limited['id']+'/actions',session=e)))
        function='engine_action_fail_'+tag
        sql("CREATE FUNCTION "+function+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='action:execute' AND NEW.stage='BUSINESS' AND NEW.details->>'actionId'="+literal(conditioned['id'])+" THEN RAISE EXCEPTION 'isolated action audit failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER "+function+" BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION "+function+"();")
        try:
            execute(conditioned,limited,status=503);check('action audit failure rolls back record',sql('SELECT version FROM model_record WHERE id='+literal(limited['id']))==str(limited['version']));check('action audit failure rolls back execution',sql('SELECT count(*) FROM business_action_execution WHERE action_id='+literal(conditioned['id']))=='0')
        finally:sql('DROP TRIGGER '+function+' ON audit_event; DROP FUNCTION '+function+'();')
        execute(conditioned,limited)
        ok=connector('accept','/accept');retry=connector('retry','/retry',True);slow=connector('slow','/slow')
        def remote(c):return action(c['id'].split('_')[0]+'call',{'type':'CONNECTOR','placement':'BOTH','connectorId':c['id'],'connectorVersion':1,'fields':{'title':{'source':'title'}}})
        ok_action=remote(ok);key=str(uuid.uuid4());job=execute(ok_action,fresh,key);execute(ok_action,fresh,key);wait_job(job['jobId'],'SUCCESS');check('one dispatch for duplicate command',sum(x[1]==job['jobId'] for x in seen)==1)
        retry_action=remote(retry);job2=execute(retry_action,fresh);wait_job(job2['jobId'],'SUCCESS');check('retry preserves idempotency key',len([x for x in seen if x[0]=='/retry'])==2 and len({x[1] for x in seen if x[0]=='/retry'})==1)
        slow_action=remote(slow);job3=execute(slow_action,fresh);wait_job(job3['jobId'],'UNKNOWN');time.sleep(2);check('non-idempotent timeout never blindly retried',sum(x[0]=='/slow' for x in seen)==1)
        jobs=req('GET','/api/admin/connectors/jobs?status=UNKNOWN')['items'];j=next(j for j in jobs if j['id']==job3['jobId']);req('POST','/api/admin/connectors/jobs/'+j['id']+'/resolve',{'version':j['version'],'decision':'CONFIRM_SUCCESS','reason':'本机 fixture 已收到一次请求，核对成功'});check('manual reconciliation updates execution outcome',sql('SELECT outcome FROM business_action_execution WHERE id='+literal(job3['executionId']))=='SUCCESS')
        # Queue a stable snapshot in the future, then revoke. Worker must not call the fixture.
        sql('BEGIN; SELECT pg_advisory_xact_lock(82745109); COMMIT;')
        blocked=execute(ok_action,fresh);sql("UPDATE integration_job SET available_at=now()+interval '3 seconds' WHERE id="+literal(blocked['jobId']));grant('connector:'+ok['id']+':use',False);wait_job(blocked['jobId'],'BLOCKED');check('revoked pending job not dispatched',not any(x[1]==blocked['jobId'] for x in seen));grant('connector:'+ok['id']+':use')
        # Hook after node 1 must run before node 2 participant preparation / before hook.
        before=action('before',{'type':'SET_FIELDS','placement':'HOOK','fields':{'memo':{'value':'entered'}}});after=action('after',{'type':'SET_FIELDS','placement':'HOOK','fields':{'amount':{'value':20}}});next_before=action('nextbefore',{'type':'SET_FIELDS','placement':'HOOK','fields':{'amount':{'value':30}}})
        def node(id):return {'id':id,'name':id,'approver':{'type':'USER','id':'admin','includeDescendants':False},'fields':{f['key']:'EDIT' for f in schema['fields']},'condition':None,'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}
        n1=node('nfirst');n1['hooks']={'before':[{'id':before['id'],'version':1}],'after':[{'id':after['id'],'version':1}]};n2=node('nsecond');n2['hooks']={'before':[{'id':next_before['id'],'version':1}]};d={'modelId':mid,'modelVersion':1,'nodes':[n1,n2],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
        flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':'actionflow_'+tag,'name':'节点动作顺序 '+tag,'definition':d});flow=req('POST','/api/admin/flow-designs/'+flow['id']+'/publish',{'version':flow['version']});grant('flow:'+flow['id']+':start');rec2=record();run=req('POST','/api/flows/runs',{'workflowId':flow['id'],'workflowVersion':1,'recordId':rec2['id'],'recordVersion':rec2['version'],'requestId':str(uuid.uuid4())},e)
        for i in range(2):
            view=req('GET','/api/flows/runs/'+run['id']);check('before hook reflected in view',view['data']['memo']=='entered');req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':view['version'],'recordVersion':view['recordVersion'],'taskId':view['taskId'],'decision':'APPROVE','comment':'顺序验收','patch':{}})
            if i==0:check('after then next-before ordering',sql("SELECT data->>'amount' FROM model_record WHERE id="+literal(rec2['id'])) in ['30','30.0','30.00'])
        check('hooks once each',sql("SELECT count(*) FROM business_action_execution WHERE record_id="+literal(rec2['id'])+" AND request_key LIKE 'hook:%'")=='3')
        check('client gets own job status',any(j['id']==job3['jobId'] for j in req('GET','/api/models/'+mid+'/records/'+fresh['id']+'/action-jobs',session=e)))
        check('secrets absent from audit',sql("SELECT count(*) FROM audit_event WHERE details::text LIKE "+literal('%FIXTURE-ONLY-'+tag+'%'))=='0')
        check('every domain execution audited',sql("SELECT count(*) FROM business_action_execution e WHERE action_id LIKE "+literal('%'+tag)+" AND NOT EXISTS (SELECT 1 FROM audit_event a WHERE a.action='action:execute' AND a.stage='BUSINESS' AND a.resource_id=e.id::text)")=='0')
        (ROOT/'.local/engine-action-fixture.json').write_text(json.dumps({'model':mid,'tag':tag,'action':setting['id'],'record':fresh['id'],'connector':ok['id'],'flow':flow['id']}),encoding='utf-8')
    finally:
        fixture.shutdown();fixture.server_close();thread.join(timeout=3)
        (ROOT/'docs/verification/engine-enhancement/actions.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
