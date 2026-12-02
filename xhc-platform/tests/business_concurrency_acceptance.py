"""Policy lock and idempotency boundaries. Run separately from capacity load, isolated DB only."""
import json,time,uuid
from concurrent.futures import ThreadPoolExecutor
import psycopg2
from category_fixtures import category_id
from smoke import ROOT,credentials,login,call,check,checks
from audit import sql,literal

def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='concurrency_'+tag
    def req(s,method,path,body=None):return call(s,method,path,**({'json':body} if body is not None else {}))
    field={'key':'title','label':'测试标题','type':'text','required':True,'width':1,'options':[]}
    r=req(a,'POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'CONCURRENCY TEST '+tag,'description':'Local policy-lock acceptance only','schema':{'titleField':'title','fields':[field]}});assert r.status_code==200
    assert req(a,'POST','/api/admin/models/'+mid+'/publish',{'version':1}).status_code==200
    resources=[]
    def grant(action,employee):
        path='/api/admin/access/resources/model:'+mid+':'+action;x=req(a,'GET',path).json()
        rules=[{'subjectType':'USER','subjectId':u,'includeDescendants':False,'minLevel':0,'maxLevel':100} for u in (['admin','employee'] if employee else ['admin'])]
        return req(a,'PUT',path,{**x['resource'],'rules':rules})
    for action in ['read','create','edit','delete']:assert grant(action,True).status_code==200
    def payload():return {'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'CONCURRENCY TEST '+tag}}
    path='/api/models/'+mid+'/records'
    connection=psycopg2.connect(host='127.0.0.1',port=15432,dbname='xhc_enterprise',user='xhc_app',password=credentials['databaseApp'],application_name='xhc-lock-acceptance')
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            # A held shared policy lock permits unrelated audited record writes.
            with connection.cursor() as cur:cur.execute('SELECT pg_advisory_xact_lock_shared(82745109)')
            write=pool.submit(req,e,'POST',path,payload())
            response=write.result(timeout=5)
            check('Shared policy lock permits independent business write',response.status_code==200)
            # Revocation queues exclusively; a subsequent write must recheck after it commits.
            revoke=pool.submit(grant,'create',False)
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                with connection.cursor() as cur:
                    cur.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND wait_event='advisory' AND pid<>pg_backend_pid()");waiting=cur.fetchone()[0]
                if waiting:break
                time.sleep(.03)
            check('Policy revocation waits for active shared transaction',waiting>0 and not revoke.done())
            blocked_payload=payload();blocked=pool.submit(req,e,'POST',path,blocked_payload)
            time.sleep(.15);check('New write queues behind exclusive revocation',not blocked.done())
            connection.commit()
            check('Revocation commits after shared transaction finishes',revoke.result(timeout=10).status_code==200)
            denied=blocked.result(timeout=10);check('Waiting business command rechecks current authorization',denied.status_code==403)
            check('Denied race creates no business record',sql('SELECT count(*) FROM model_record WHERE request_key='+literal(blocked_payload['requestId'])+'::uuid')=='0')
            assert grant('create',True).status_code==200
            p=payload();replies=list(pool.map(lambda _:req(e,'POST',path,p),range(4)))
            check('Concurrent same-key creates replay one record',all(r.status_code==200 for r in replies) and len({r.json()['id'] for r in replies})==1)
            record=replies[0].json()
            check('Idempotency records exactly one create business audit',sql("SELECT count(*) FROM audit_event WHERE action='record:create' AND stage='BUSINESS' AND resource_id="+literal(record['id']))=='1')
            versions=list(pool.map(lambda n:req(e,'PUT',path+'/'+record['id'],{'version':record['version'],'data':{'title':'Concurrent change '+str(n)}}),range(2)))
            check('Same-record race cannot lose updates',sorted(r.status_code for r in versions)==[200,409])
            assert grant('edit',False).status_code==200
            row=next(r for r in req(e,'GET',path).json()['items'] if r['id']==record['id'])
            check('Capabilities distinguish edit from archive grants',not row['can_edit'] and row['can_archive'])
            check('Archive needs delete grant, not edit grant',req(e,'POST',path+'/'+record['id']+'/archive',{'version':row['version']}).status_code==200)
    finally:
        connection.rollback();connection.close()
        for action in ['read','create','edit','delete']:assert grant(action,False).status_code==200
        (ROOT/'docs/verification/business-enhancement/concurrency-results.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
    print(str(len(checks))+' checks passed')

if __name__=='__main__':main()
