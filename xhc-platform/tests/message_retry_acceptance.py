"""Exercise persisted failed-delivery recovery with explicitly labelled local fixture injection."""
import json,secrets,uuid
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    a=login('admin');tag=uuid.uuid4().hex[:8];username='msg_retry_'+tag;job=str(uuid.uuid4())
    def req(method,path,body=None):return call(a,method,path,**({'json':body} if body is not None else {}))
    def state(enabled):
        u=next(x for x in req('GET','/api/admin/users').json() if x['username']==username)
        return req('PUT','/api/admin/users/'+username+'/state',{'version':u['version'],'enabled':enabled})
    try:
        r=req('POST','/api/admin/users',{'username':username,'displayName':'MESSAGE RETRY TEST '+tag,'orgId':'example','securityLevel':10,'password':secrets.token_urlsafe(20),'roles':['EMPLOYEE'],'positions':[]});assert r.status_code==200
        assert state(False).status_code==200
        # Simulates a durable pending item whose receiver was disabled before delivery.
        sql("BEGIN; INSERT INTO notification_job(id,event,recipient,title,body,dedup_key,status) VALUES ("+literal(job)+"::uuid,'ANNOUNCEMENT',"+literal(username)+",'ISOLATED RETRY FIXTURE','Not a company notification',"+literal('retry-fixture:'+tag)+",'PENDING'); INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source) VALUES ('system:retry-fixture','test:prepare',"+literal(job)+",'config','Message testing','Injected pending notification for isolated disabled-recipient recovery test','test-fixture','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system'); COMMIT;")
        assert req('POST','/api/admin/messages/'+job+'/retry').status_code==200
        row=json.loads(sql('SELECT row_to_json(j) FROM (SELECT status,attempts,error_code FROM notification_job WHERE id='+literal(job)+'::uuid) j'))
        check('Disabled receiver produces durable failed attempt',row=={'status':'FAILED','attempts':1,'error_code':'RECIPIENT_DISABLED'})
        check('Failed delivery has no inbox row',sql('SELECT count(*) FROM inbox_message WHERE id='+literal(job)+'::uuid')=='0')
        assert state(True).status_code==200
        assert req('POST','/api/admin/messages/'+job+'/retry').status_code==200
        assert req('POST','/api/admin/messages/'+job+'/retry').status_code==200
        row=json.loads(sql('SELECT row_to_json(j) FROM (SELECT status,attempts,error_code FROM notification_job WHERE id='+literal(job)+'::uuid) j'))
        check('Re-enabled receiver retry succeeds once',row=={'status':'SENT','attempts':2,'error_code':None})
        check('Repeated delivered retry is idempotent',sql('SELECT count(*) FROM inbox_message WHERE id='+literal(job)+'::uuid')=='1')
        check('Each retry has authoritative business audit',sql("SELECT count(*) FROM audit_event WHERE stage='BUSINESS' AND action='message:retry' AND resource_id="+literal(job))=='3')
    finally:
        assert state(False).status_code==200
        (ROOT/'docs/verification/business-enhancement/message-retry-results.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
    print(str(len(checks))+' checks passed')

if __name__=='__main__':main()
