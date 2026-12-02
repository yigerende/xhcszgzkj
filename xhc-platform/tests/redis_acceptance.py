"""Only the project-owned loopback Redis/PostgreSQL. Disrupts Redis briefly and restores in finally."""
import base64,hashlib,json,os,secrets,subprocess,sys,time,uuid
from pathlib import Path
import redis
import psutil
from smoke import ROOT,BASE,credentials,check,checks,call,client,login
from audit import sql,literal,events
from access_fixtures import revoked_role_permission
sys.path.insert(0,str(ROOT/'scripts'))
import dev

def redis_client():
    return redis.Redis(host='127.0.0.1',port=16379,password=dev.credentials()['redis'],socket_timeout=3,socket_connect_timeout=2)
def request_at(session,port,method,path,**kwargs):
    return session.request(method,f'http://127.0.0.1:{port}'+path,timeout=20,**kwargs)
def session_key(session):
    cookie=session.cookies.get('XHC_SESSION')
    return 'xhc:dev:sessions:sessions:'+base64.b64decode(cookie).decode()
def start_replica():
    jar=ROOT/'server/target/xhc-server.jar'
    runtime=ROOT/'server/target/runtime'/hashlib.sha256(jar.read_bytes()).hexdigest()[:12]
    args=[Path(dev.tools()['java'])/'bin/java.exe','-Xms128m','-Xmx512m','-cp',str(runtime/'classes')+os.pathsep+str(runtime/'lib'/'*'),'com.xinhuachao.platform.PlatformApplication','--server.address=127.0.0.1','--server.port=18081']
    dev.launch('redis-test-replica',args,18081)
    for _ in range(60):
        if dev.health('http://127.0.0.1:18081/actuator/health'):return
        time.sleep(.5)
    raise AssertionError('Replica readiness timeout')
def stop_replica():
    states=dev.state();info=states.get('redis-test-replica')
    if dev.alive(info):
        process=psutil.Process(info['pid']);process.terminate();process.wait(timeout=12)
    states.pop('redis-test-replica',None);dev.save_state(states)

def main():
    r=redis_client();check('Project Redis authenticated ping',r.ping())
    check('Project process ownership recorded',dev.alive(dev.state().get('redis')))
    try:redis.Redis(host='127.0.0.1',port=16379,socket_timeout=2).ping();unauthorized=False
    except redis.AuthenticationError:unauthorized=True
    check('Unauthenticated Redis access denied',unauthorized)
    check('Redis AOF enabled',r.info('persistence')['aof_enabled']==1)
    check('Session keys not evicted for memory pressure',r.config_get('maxmemory-policy')['maxmemory-policy']=='noeviction')
    jdbc_count=sql('SELECT count(*) FROM spring_session')
    admin=login('admin');employee=login('employee')
    key=session_key(employee)
    check('Session stored in namespaced Redis hash',r.type(key)==b'hash' and r.ttl(key)>0)
    check('Session has eight-hour expiry',28700<=r.ttl(key)<=28800)
    check('JDBC session table no longer written',sql('SELECT count(*) FROM spring_session')==jdbc_count)
    data=b''.join(r.hgetall(key).values())
    encoded=sql("SELECT password_hash FROM app_user WHERE username='employee'")
    check('Session does not retain password or password hash',credentials['employee'].encode() not in data and encoded.encode() not in data)
    try:
        start_replica()
        check('Second backend accepts first backend login',request_at(employee,18081,'GET','/api/auth/me').json()['username']=='employee')
        token=request_at(employee,18081,'GET','/api/auth/csrf').json()
        logged_out=request_at(employee,18081,'POST','/api/auth/logout',headers={token['headerName']:token['token']})
        check('Logout on second backend revokes first backend session',logged_out.status_code==204 and call(employee,'GET','/api/auth/me').status_code==401 and not r.exists(key))
        employee=login('employee');key=session_key(employee)
        r.expire(key,1);time.sleep(1.2)
        check('Expired Redis session rejected',call(employee,'GET','/api/auth/me').status_code==401)
        employee=login('employee');key=session_key(employee)
        original_hash=sql("SELECT password_hash FROM app_user WHERE username='employee'")
        before_version=int(sql("SELECT auth_version FROM app_user WHERE username='employee'"))
        try:
            sql("UPDATE app_user SET password_hash=password_hash||'x' WHERE username='employee'")
            check('Password change advances durable auth revision',int(sql("SELECT auth_version FROM app_user WHERE username='employee'"))==before_version+1)
            changed=request_at(employee,18081,'GET','/api/workflow/requests')
            check('Password change revokes already authenticated session',changed.status_code==401)
            check('Password-change revocation audited',events(changed)[-1]['reason_code']=='ACCOUNT_REVOKED')
        finally:sql('UPDATE app_user SET password_hash='+literal(original_hash)+" WHERE username='employee'")
        employee=login('employee')
        try:
            sql("UPDATE app_user SET enabled=false WHERE username='employee'")
            sql("UPDATE app_user SET enabled=true WHERE username='employee'")
            check('Disable then re-enable cannot revive old session',call(employee,'GET','/api/auth/me').status_code==401)
        finally:sql("UPDATE app_user SET enabled=true WHERE username='employee'")
        with revoked_role_permission(sql,'ADMIN','org:write'):
            token=request_at(admin,18081,'GET','/api/auth/csrf').json()
            check('Permission revocation applies across backend instances',request_at(admin,18081,'POST','/api/admin/org',json={'name':'REDIS-must-not-create','parentId':'company'},headers={token['headerName']:token['token']}).status_code==403)
        employee=login('employee');key=session_key(employee)
        try:
            dev.stop_redis()
            blocked=call(employee,'GET','/api/workflow/requests')
            check('Redis outage returns sanitized 503',blocked.status_code==503 and 'message' in blocked.json() and 'org.springframework' not in blocked.text)
            outage=events(blocked)
            check('Redis outage still audited in PostgreSQL',outage[-1]['reason_code']=='REDIS_UNAVAILABLE' and outage[-1]['outcome']=='FAILURE')
            before_orgs=sql('SELECT count(*) FROM org_unit')
            blocked_write=call(admin,'POST','/api/admin/org',json={'name':'REDIS-outage-must-not-create','parentId':'company'})
            check('Redis outage cannot bypass identity for business writes',blocked_write.status_code==503 and sql('SELECT count(*) FROM org_unit')==before_orgs)
            check('Health reflects unavailable Redis',call(client(),'GET','/actuator/health').status_code==503)
        finally:dev.start_redis()
        # Reactive health and synchronous session reads have separate native connections.
        for _ in range(20):
            recovered=call(employee,'GET','/api/auth/me')
            if recovered.status_code==200:break
            time.sleep(.5)
        check('Backend recovers after Redis restart',recovered.status_code==200)
        check('Redis persistence retains unexpired session',r.exists(key)==1)
        account='redis-test-'+uuid.uuid4().hex[:12]
        ip_hash=hashlib.sha256(b'127.0.0.1').hexdigest();account_hash=hashlib.sha256(account.encode()).hexdigest()
        limit_key=f'xhc:dev:login:{{{ip_hash}}}:account:{account_hash}'
        try:
            attacker=client()
            for i in range(21):
                port=18080 if i%2==0 else 18081
                csrf=request_at(attacker,port,'GET','/api/auth/csrf').json()
                attempt=request_at(attacker,port,'POST','/api/auth/login',data={'username':account,'password':'invalid-acceptance-fixture'},headers={csrf['headerName']:csrf['token'],'X-Forwarded-For':'203.0.113.'+str(i)})
                if i<20:check('Allowed login attempt fails authentication '+str(i+1),attempt.status_code==401)
            check('Shared login limit blocks twenty-first attempt',attempt.status_code==429 and int(attempt.headers['Retry-After'])>0)
            check('Rate rejection audited',events(attempt)[-1]['reason_code']=='LOGIN_RATE_LIMITED')
            check('Login limiter counters expire',0<r.ttl(limit_key)<=300)
            check('Spoofed forwarding header cannot bypass IP limit',r.exists(limit_key)==1)
        finally:r.delete(limit_key)
        logout=call(employee,'POST','/api/auth/logout');check('Normal logout still works after outage',logout.status_code==204)
    finally:
        if not dev.alive(dev.state().get('redis')):dev.start_redis()
        stop_replica()
    print(str(len(checks))+' Redis checks passed',flush=True)

if __name__=='__main__':
    try:main()
    finally:(ROOT/'docs/verification/redis-acceptance.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False),encoding='utf-8')
