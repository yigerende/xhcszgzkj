"""Local lifecycle: python scripts/dev.py build|start|stop|status|test|npm-install."""
import json
import hashlib
import os
from pathlib import Path
import secrets
import base64
import socket
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.local'
sys.stdout.reconfigure(encoding='utf-8')

def tools():
    return json.loads((LOCAL/'tools.json').read_text(encoding='utf-8'))

def credentials():
    path=LOCAL/'credentials.json'
    if not path.exists():
        path.write_text(json.dumps({'databaseOwner':secrets.token_urlsafe(30),'databaseApp':secrets.token_urlsafe(30),'admin':secrets.token_urlsafe(18),'employee':secrets.token_urlsafe(18)},indent=2),encoding='utf-8')
    values=json.loads(path.read_text(encoding='utf-8'))
    if 'redis' not in values:
        values['redis']=secrets.token_urlsafe(36)
        path.write_text(json.dumps(values,indent=2),encoding='utf-8')
    if 'connectorKey' not in values:
        values['connectorKey']=base64.b64encode(secrets.token_bytes(32)).decode()
        path.write_text(json.dumps(values,indent=2),encoding='utf-8')
    if 'documentTransform' not in values:
        values['documentTransform']=secrets.token_urlsafe(36)
        path.write_text(json.dumps(values,indent=2),encoding='utf-8')
    return values

def env():
    t=tools();c=credentials();e=os.environ.copy()
    e.update({'JAVA_HOME':t['java'],'PATH':str(Path(t['java'])/'bin')+os.pathsep+t['node']+os.pathsep+e.get('PATH',''),
      'XHC_DB_URL':'jdbc:postgresql://127.0.0.1:15432/xhc_enterprise','XHC_DB_USER':'xhc_app','XHC_DB_PASSWORD':c['databaseApp'],
      'XHC_ADMIN_PASSWORD':c['admin'],'XHC_EMPLOYEE_PASSWORD':c['employee'],'XHC_BOOTSTRAP_ENABLED':'true',
      'XHC_FLOWABLE_SCHEMA_UPDATE':'true','XHC_BIND_ADDRESS':'127.0.0.1','XHC_API_PORT':'18080','XHC_COOKIE_SECURE':'false',
      'XHC_DOCUMENT_TRANSFORM_SECRET':c['documentTransform'],'XHC_DOCUMENT_TRANSFORM_URL':'http://127.0.0.1:18181','XHC_CONNECTOR_KEY':c['connectorKey'],'XHC_CONNECTOR_ALLOWED_ORIGINS':'http://127.0.0.1:18190','XHC_REDIS_HOST':'127.0.0.1','XHC_REDIS_PORT':'16379','XHC_REDIS_PASSWORD':c['redis'],'XHC_REDIS_PREFIX':'xhc:dev'})
    return e

def run(args,cwd=ROOT,extra=None):
    e=env()
    if extra:e.update(extra)
    subprocess.run([str(a) for a in args],cwd=cwd,env=e,check=True)

def port_open(port,host='127.0.0.1'):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex((host,port))==0

def start_database():
    t=tools();c=credentials();pg=Path(t['postgres']);data=LOCAL/'postgres-data'
    if not (data/'PG_VERSION').exists():
        if port_open(15432): raise RuntimeError('Port 15432 is occupied; refusing to initialize against another service')
        pw=LOCAL/'initdb-password.txt';pw.write_text(c['databaseOwner'],encoding='utf-8')
        try:run([pg/'initdb.exe','-D',data,'-U','xhc_owner','--encoding=UTF8','--locale=C','--auth=scram-sha-256','--pwfile='+str(pw)])
        finally:pw.unlink(missing_ok=True)
        with (data/'postgresql.conf').open('a',encoding='utf-8') as f:
            f.write("\nlisten_addresses = '127.0.0.1'\nport = 15432\nmax_connections = 50\nshared_buffers = '128MB'\ntimezone = 'Asia/Shanghai'\n")
    state=subprocess.run([str(pg/'pg_ctl.exe'),'-D',str(data),'status'],capture_output=True)
    if state.returncode!=0:
        if port_open(15432):raise RuntimeError('Port 15432 belongs to another process')
        run([pg/'pg_ctl.exe','-D',data,'-l',LOCAL/'postgres.log','-w','start'])
    marker=LOCAL/'database-ready'
    if not marker.exists():
        sql="SELECT 'CREATE ROLE xhc_app LOGIN PASSWORD ''"+c['databaseApp']+"''' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='xhc_app')\\gexec\nSELECT 'CREATE DATABASE xhc_enterprise OWNER xhc_app' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname='xhc_enterprise')\\gexec\n"
        script=LOCAL/'init-database.sql';script.write_text(sql,encoding='utf-8')
        try:run([pg/'psql.exe','-h','127.0.0.1','-p','15432','-U','xhc_owner','-d','postgres','-v','ON_ERROR_STOP=1','-f',script],extra={'PGPASSWORD':c['databaseOwner']})
        finally:script.unlink(missing_ok=True)
        marker.write_text('Initialized project-owned cluster; never reset automatically.',encoding='utf-8')

def state():
    p=LOCAL/'processes.json'
    return json.loads(p.read_text()) if p.exists() else {}

def save_state(s): (LOCAL/'processes.json').write_text(json.dumps(s,indent=2),encoding='utf-8')

def alive(info):
    if not info:return False
    import psutil
    try:
        p=psutil.Process(info['pid'])
        return abs(p.create_time()-info['created'])<1 and str(ROOT).lower() in ' '.join(p.cmdline()).lower()
    except (psutil.Error,KeyError):return False

def launch(name,args,port,host='127.0.0.1'):
    import psutil
    states=state()
    if alive(states.get(name)):print(name+': already running',flush=True);return
    if port_open(port,host):raise RuntimeError(f'Port {port} occupied by another process; refusing to terminate it')
    log=LOCAL/(name+'.log')
    with log.open('ab') as out:
        process=subprocess.Popen([str(a) for a in args],cwd=ROOT,env=env(),stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
    states[name]={'pid':process.pid,'created':psutil.Process(process.pid).create_time(),'port':port,'log':str(log)}
    save_state(states)
    print(f'{name}: starting, log={log}',flush=True)

def mobile_lan():
    import ipaddress
    # Use the adapter selected by the default route. UDP connect only selects a local interface.
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
        probe.connect(('192.0.2.1',9))
        host=probe.getsockname()[0]
    addr=ipaddress.ip_address(host)
    if not addr.is_private or addr.is_link_local or addr.is_loopback:
        raise RuntimeError('A private LAN adapter is required')
    if not (ROOT/'dist/mobile/index.html').exists():raise RuntimeError('Build the mobile site first')
    name='mobile-lan';port=15175
    info=state().get(name)
    if alive(info) and not port_open(port,host):
        import psutil
        proc=psutil.Process(info['pid']);proc.terminate();proc.wait(timeout=10)
    launch(name,[Path(tools()['node'])/'node.exe',ROOT/'scripts/preview-server.mjs','mobile',str(port),host],port,host)
    return host

def health(url):
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url,timeout=2) as r:return r.status==200
    except Exception:return False

def start():
    start_database();start_redis();t=tools()
    launch('document-transform',[Path(t['node'])/'node.exe',ROOT/'scripts/document-transform.mjs'],18181)
    jar=ROOT/'server/target/xhc-server.jar'
    if not jar.exists():raise RuntimeError('Build first: python scripts/dev.py build')
    runtime=ROOT/'server/target/runtime'/hashlib.sha256(jar.read_bytes()).hexdigest()[:12]
    if not (runtime/'ready').exists():
        runtime.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(jar) as archive:
            for item in archive.infolist():
                if not item.is_dir() and (item.filename.startswith('BOOT-INF/lib/') or item.filename.startswith('BOOT-INF/classes/')):
                    destination=runtime/item.filename.removeprefix('BOOT-INF/')
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    destination.write_bytes(archive.read(item))
        (runtime/'ready').write_text('extracted',encoding='utf-8')
    classpath=str(runtime/'classes')+os.pathsep+str(runtime/'lib'/'*')
    launch('server',[Path(t['java'])/'bin/java.exe','-Xms128m','-Xmx768m','-cp',classpath,'com.xinhuachao.platform.PlatformApplication','--server.address=127.0.0.1','--server.port=18080'],18080)
    for app,port in [('portal',5173),('admin',15174),('mobile',15175),('assistant',15179),('assistant-mobile',15180)]:
        launch(app,[Path(t['node'])/'node.exe',ROOT/'node_modules/vite/bin/vite.js','--config',ROOT/f'apps/{app}/vite.config.ts'],port)
    if (LOCAL/'mobile-lan-enabled').exists():
        try:mobile_lan()
        except (OSError,RuntimeError) as error:print('Mobile LAN:',error,flush=True)
    import office_local
    office_local.control('start')
    print('Startup dispatched. Run status to check readiness.',flush=True)

def stop():
    import psutil,office_local
    office_local.control('stop')
    s=state()
    for name,info in s.items():
        if name=='redis':continue
        if alive(info):
            p=psutil.Process(info['pid']);p.terminate()
            try:p.wait(timeout=12)
            except psutil.TimeoutExpired:raise RuntimeError(f'{name} did not stop; inspect the process before continuing')
            print(name+': stopped')
    stop_redis()
    save_state({})
    data=LOCAL/'postgres-data'
    if (data/'PG_VERSION').exists():
        pg=Path(tools()['postgres'])/'pg_ctl.exe'
        r=subprocess.run([str(pg),'-D',str(data),'status'],capture_output=True)
        if r.returncode==0:run([pg,'-D',data,'-m','fast','-w','stop'])

def restart_server():
    """Refresh only the owned Java process; keep PostgreSQL/Redis/doc editors and data intact."""
    import psutil
    states=state();info=states.get('server')
    if info and alive(info):
        process=psutil.Process(info['pid']);process.terminate()
        try:process.wait(timeout=12)
        except psutil.TimeoutExpired:raise RuntimeError('Owned server did not stop; inspect before retrying')
        states.pop('server',None);save_state(states)
    elif port_open(18080):
        raise RuntimeError('Backend ownership could not be verified; refusing to terminate port occupant')
    start()

def start_redis():
    import redis_local
    redis_local.start(ROOT,credentials()['redis'],launch,alive,state,port_open)

def restart_frontends():
    """Restart only verified project Vite processes after new shared module files are added."""
    import psutil
    states=state()
    for name,port in [('portal',5173),('admin',15174),('mobile',15175),('assistant',15179),('assistant-mobile',15180)]:
        info=states.get(name)
        if info and alive(info):
            process=psutil.Process(info['pid']);process.terminate();process.wait(timeout=12)
            states.pop(name,None);save_state(states)
        elif port_open(port):
            raise RuntimeError('Frontend ownership could not be verified: '+name)
    start()

def stop_redis():
    import psutil,redis_local
    s=state();info=s.get('redis')
    if alive(info):
        process=psutil.Process(info['pid'])
        redis_local.stop(credentials()['redis'])
        process.wait(timeout=12)
        print('redis: stopped gracefully')
    s.pop('redis',None);save_state(s)

def main():
    action=sys.argv[1] if len(sys.argv)>1 else 'status'
    if action in ['office-install','office-configure','office-start','office-stop']:
        import office_local
        if action=='office-install':office_local.install()
        elif action=='office-configure':office_local.configure()
        else:office_local.control(action.split('-')[1])
        return
    if action=='mobile-lan':
        host=mobile_lan();(LOCAL/'mobile-lan-enabled').touch();print(f'http://{host}:15175/m/')
    elif action=='start':start()
    elif action=='restart-server':restart_server()
    elif action=='restart-frontends':restart_frontends()
    elif action=='preview':
        t=tools()
        for app,port in [('portal',15176),('admin',15177),('mobile',15178),('assistant',15181),('assistant-mobile',15182)]:
            if not (ROOT/'dist'/app/'index.html').exists():raise RuntimeError('Run frontend-build before preview')
            launch('preview-'+app,[Path(t['node'])/'node.exe',ROOT/'scripts/preview-server.mjs',app,str(port)],port)
    elif action=='database':start_database()
    elif action=='redis-start':start_redis()
    elif action=='redis-stop':stop_redis()
    elif action=='stop':stop()
    elif action=='status':
        for n,url in [('portal','http://127.0.0.1:5173'),('admin','http://127.0.0.1:15174'),('mobile','http://127.0.0.1:15175/m/'),('assistant','http://127.0.0.1:15179/assistant'),('assistant-mobile','http://127.0.0.1:15180/m/assistant'),('server','http://127.0.0.1:18080/actuator/health')]:print(f'{n}: {"UP" if health(url) else "NOT READY"} {url}')
        print('ONLYOFFICE:', 'UP' if health('http://127.0.0.1:18180/healthcheck') else 'NOT READY')
        print('Document transform:', 'UP' if health('http://127.0.0.1:18181/health') else 'NOT READY')
        print('PostgreSQL:', 'LISTENING' if port_open(15432) else 'STOPPED')
        import redis_local
        print('Redis:', 'UP (authenticated, port 16379)' if alive(state().get('redis')) and redis_local.healthy(credentials()['redis']) else 'NOT READY')
    elif action=='npm-install':run([Path(tools()['node'])/'node.exe',Path(tools()['node'])/'node_modules/npm/bin/npm-cli.js','install','--no-audit','--no-fund'])
    elif action=='build':
        run([Path(tools()['maven'])/'bin/mvn.cmd','-B','-ntp','package'],cwd=ROOT/'server')
        run([Path(tools()['node'])/'node.exe',Path(tools()['node'])/'node_modules/npm/bin/npm-cli.js','run','build'])
    elif action=='backend-build':run([Path(tools()['maven'])/'bin/mvn.cmd','-B','-ntp','package'],cwd=ROOT/'server')
    elif action=='frontend-build':run([Path(tools()['node'])/'node.exe',Path(tools()['node'])/'node_modules/npm/bin/npm-cli.js','run','build'])
    elif action=='test':run([sys.executable,ROOT/'tests/smoke.py'])
    else:raise SystemExit('Unknown action: '+action)

if __name__=='__main__':main()
