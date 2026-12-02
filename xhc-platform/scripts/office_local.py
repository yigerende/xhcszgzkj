"""Project-owned ONLYOFFICE development runtime. No production or pre-existing services."""
from pathlib import Path
import hashlib,json,subprocess,sys,os,re,secrets
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.local'
INSTALL=ROOT/'.tools/onlyoffice'
MARKER=LOCAL/'office-runtime.json'

def install():
    import psutil
    if MARKER.exists():print('ONLYOFFICE installation already registered');return
    existing=[s.name() for s in psutil.win_service_iter() if 'onlyoffice' in s.binpath().lower() or s.name().lower().startswith('dsdoc')]
    if existing:raise RuntimeError('Existing ONLYOFFICE services found; refusing to replace them')
    source=ROOT/'.tools/downloads/onlyoffice-documentserver-10.0.0.exe'
    with source.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if actual!='5106656fe128828f17d636bd784c2a24ae1be5d95563635df7fcce1e531d1cc5':raise RuntimeError('Installer checksum mismatch')
    print('Installing official ONLYOFFICE 10.0.0 in project tools; no reboot requested',flush=True)
    args=[str(source),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NOICONS','/TYPE=compact','/COMPONENTS=Program,Prerequisites\\OpenSSL',
          '/DIR='+str(INSTALL),'/LOG='+str(LOCAL/'office-install.log'),'/DS_PORT=18180','/DOCSERVICE_PORT=18182','/EXAMPLE_PORT=18183','/JWT_ENABLED=true','/UseLocalStorage=Yes','/PLUGINS_ENABLED=false']
    result=subprocess.run(args,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode!=0:raise RuntimeError('Office installer failed: '+str(result.returncode)+'; inspect the private installation log')
    owned=[]
    for service in psutil.win_service_iter():
        if str(INSTALL).lower() in service.binpath().lower():owned.append(service.name())
    if not owned:raise RuntimeError('Installer returned without project-owned services')
    MARKER.write_text(json.dumps({'path':str(INSTALL),'services':owned,'version':'10.0.0'},indent=2),'utf8')
    control('stop')
    configure()
    print('ONLYOFFICE installed; registered services use manual startup',flush=True)

def configure():
    """Apply the verified loopback-only layout without exposing generated credentials."""
    if not MARKER.exists():raise RuntimeError('Office ownership record missing')
    control('stop')
    alias=Path(ROOT.anchor)/'xhc-office-dev'
    if alias.exists():
        if alias.resolve()!=INSTALL.resolve():raise RuntimeError('Office ASCII alias belongs to another directory')
    else:
        escaped=str(INSTALL).replace("'","''")
        result=subprocess.run(['powershell','-NoProfile','-NonInteractive','-WindowStyle','Hidden','-Command',"New-Item -ItemType Junction -Path '"+str(alias)+"' -Target '"+escaped+"' | Out-Null"],capture_output=True)
        if result.returncode:raise RuntimeError('Unable to create verified Office ASCII path')
    config=INSTALL/'config/local.json';c=json.loads(config.read_text('utf8'))
    co=c['services']['CoAuthoring'];co.setdefault('server',{})['host']='127.0.0.1'
    co.setdefault('request-filtering-agent',{}).update(allowPrivateIPAddress=True,allowMetaIPAddress=False)
    secret=c.setdefault('storage',{}).setdefault('fs',{}).get('secretString') or secrets.token_urlsafe(36)
    c['storage']['fs']['secretString']=secret
    config.write_text(json.dumps(c,indent=2),'utf8')
    for path in (INSTALL/'nginx/conf').rglob('*.conf'):
        text=path.read_text('utf8')
        text=re.sub(r'listen\s+(?:127\.0\.0\.1:)?18180;', 'listen 127.0.0.1:18180;',text)
        text=re.sub(r'listen\s+\[::\]:18180;', '',text)
        text=re.sub(r'(?m)^\s*access_log\s+[^;]*;', 'access_log off;',text)
        text=re.sub(r'set \$secure_link_secret [^;]+;', 'set $secure_link_secret "'+secret+'";',text)
        if path.name=='http-common.conf':text=text.replace('127.0.0.1:8000','127.0.0.1:18182').replace('localhost:8000','127.0.0.1:18182')
        if path.name=='ds-example.conf':text='# Example application disabled in this project.\n'
        path.write_text(text,'utf8')
    for path in (INSTALL/'winsw').glob('*.xml'):
        tree=ET.parse(path);root=tree.getroot()
        if root.find('priority') is not None:root.find('priority').text='Normal'
        if root.find('startmode') is not None:root.find('startmode').text='Manual'
        if path.name=='Proxy.xml':
            nginx=alias.as_posix()+'/nginx'
            for name,value in dict(workingdirectory=nginx,executable='"'+nginx+'/nginx.exe"',stopexecutable='"'+nginx+'/nginx.exe"',startarguments='-p "'+nginx+'"',stoparguments='-p "'+nginx+'" -s stop').items():root.find(name).text=value
        tree.write(path,encoding='utf-8')
    for name in json.loads(MARKER.read_text('utf8'))['services']:subprocess.run(['sc.exe','config',name,'start=','demand'],capture_output=True,check=True)
    print('ONLYOFFICE loopback configuration applied; example disabled; secrets kept private',flush=True)

def control(action):
    import psutil,time
    if not MARKER.exists():return
    record=json.loads(MARKER.read_text('utf8'))
    for name in record['services']:
        if action=='start' and 'example' in name.lower():continue
        service=psutil.win_service_get(name)
        if str(INSTALL).lower() not in service.binpath().lower():raise RuntimeError('Office service ownership mismatch')
        target='running' if action=='start' else 'stopped'
        if service.status()==target:continue
        subprocess.run(['sc.exe',action,name],capture_output=True)
        deadline=time.monotonic()+30
        while time.monotonic()<deadline and service.status()!=target:time.sleep(.5)
        if service.status()!=target:raise RuntimeError('Office service did not reach '+target+': '+name)
    print('ONLYOFFICE: '+action,flush=True)

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    if sys.argv[1]=='install':install()
    elif sys.argv[1]=='configure':configure()
    else:control(sys.argv[1])
