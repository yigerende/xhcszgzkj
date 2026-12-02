from pathlib import Path
from datetime import datetime,timedelta,timezone
import json,sys
sys.path.insert(0,'tests')
from smoke import login,BASE
sys.path.insert(0,'scripts')
import dev
import os,subprocess
out=Path('docs/verification/page-latency-after-20261125')
results={}
def check(name,yes):
 results[name]=bool(yes)
 assert yes,name
def sql(q):
 p=subprocess.run([str(Path(dev.tools()['postgres'])/'psql.exe'),'-XAt','-h','127.0.0.1','-p','15432','-U','xhc_app','-d','xhc_enterprise','-v','ON_ERROR_STOP=1','-f','-'],input=q,encoding='utf8',env=dict(os.environ,PGPASSWORD=dev.credentials()['databaseApp'],PGCLIENTENCODING='UTF8'),capture_output=True,check=True)
 return p.stdout.strip()
s=login('admin')
def get(path,**kw):r=s.get(BASE+'/api'+path,**kw);r.raise_for_status();return r.json()
r=get('/auth/navigation?path=/requests',headers={'X-Menu-Revision':'full'})
r2=get('/auth/navigation?path=/requests',headers={'X-Menu-Revision':r['revision']})
check('unchanged authorized snapshot omitted',r2['allowed'] and 'user' not in r2)
check('current snapshot returned to older clients','user' in get('/auth/navigation?path=/requests'))
# Compare against the original all-resource, inherited-grant computation.
source=Path('server/src/main/java/com/xinhuachao/platform/identity/AccessPolicy.java').read_text('utf8')
cte='WITH RECURSIVE ancestors AS ('+source.split('WITH RECURSIVE ancestors AS (',1)[1].split('SELECT r.id,CASE',1)[0]
old="""SELECT r.id,CASE WHEN r.kind='FUNCTION' AND r.page_key IS NOT NULL THEN m.id ELSE r.parent_id END,
 (r.enabled AND r.deleted_at IS NULL AND u.security_level>=r.min_level AND (r.kind<>'FUNCTION' OR r.page_key IS NULL OR m.id IS NOT NULL) AND granted.resource_id IS NOT NULL)
 FROM access_resource r LEFT JOIN access_resource m ON r.kind='FUNCTION' AND r.page_key=m.page_key
 AND m.kind IN ('TOP_MENU','SIDE_MENU') AND m.deleted_at IS NULL LEFT JOIN eligible_rules granted ON granted.resource_id=r.id
 CROSS JOIN app_user u WHERE u.username=:u AND u.enabled AND NOT EXISTS(SELECT 1 FROM ancestors a JOIN org_unit o ON o.id=a.id WHERE NOT o.enabled)"""
active=sql("SELECT username FROM app_user WHERE enabled ORDER BY username").splitlines()
new='WITH RECURSIVE ancestors AS ('+source.split('WITH RECURSIVE ancestors AS (',1)[1].split(chr(34)*3,1)[0]
for actor in active:
 literal="'"+actor.replace("'","''")+"'"
 def resolved(query,filtered):
  nodes={};memo={}
  for line in sql(query.replace(':u',literal)).splitlines():
   fields=line.split('|');nodes[fields[0]]=(fields[1],filtered or fields[2]=='t')
  def granted(i,seen):
   if i in memo:return memo[i]
   if i not in nodes or i in seen:return False
   parent,flag=nodes[i];memo[i]=flag and (not parent or granted(parent,seen|{i}));return memo[i]
  return {i for i in nodes if granted(i,set())}
 before=resolved(cte+old,False)
 assert before==resolved(new,True)
 if actor=='admin':check('admin HTTP permissions match before',before=={i for i in r['user']['permissions'] if not i.startswith('ROLE_')})
check(str(len(active))+' enabled accounts inherited permissions match',True)
denied=s.get(BASE+'/api/auth/navigation?path=/unregistered-path&admin=true',headers={'X-Menu-Revision':r['revision']})
check('denied navigation includes latest snapshot',denied.status_code==403 and denied.json()['user']['username']=='admin')
for path in ['/modules/crm','/modules/supply']:
 app=next(a for a in r['user']['applications'] if a['path']==path)
 portal=str(app['portalId'])
 w=get('/portal/layout',params={'portalId':portal})['configuration']['widgets']
 entries=[x for x in w if x.get('recordView') or x['type']=='crmRecords'][:16]
 batch=get('/portal/'+portal+'/record-pages',params={'widgets':','.join(x['id'] for x in entries),'month':'2026-11','desktop':'true'})
 for x in entries:
  if x['type']=='crmRecords':
   appearance=x.get('appearance',{})
   single=get('/crm/records/'+x['sourceId'],params={'q':x.get('query',''),'tab':x.get('mode','all'),'status':appearance.get('desktopStatus','') if appearance.get('desktopPanel')=='table' else ''})
  else:single=get('/portal/'+portal+'/records/'+x['id'],params={'month':'2026-11'})
  check(path+' '+x['id']+' first page parity',batch[x['id']].get('page')==single)
 check(path+' unknown widget excluded',get('/portal/'+portal+'/record-pages',params={'widgets':'unknown-widget-xhc'})=={})
dept=get('/admin/audit/options')['departments']
orig=sql("SELECT coalesce(json_agg(t),'[]') FROM (SELECT DISTINCT org_id AS id,org_name AS name FROM audit_event WHERE org_id IS NOT NULL ORDER BY org_name,org_id LIMIT 500)t")
check('historical organization id/name pairs',dept==json.loads(orig))
snap=int(sql('SELECT max(id) FROM audit_event'))
end=datetime.now(timezone.utc);start=end-timedelta(days=7)
for offset in [0,47123]:
 bound=snap-offset
 params={'snapshot':bound,'from':start.isoformat(),'to':end.isoformat()}
 body=get('/admin/audit/events',params=params)
 rows=sql(f"""SELECT e.outcome,count(*) FROM audit_event e WHERE e.id<={bound} AND e.created_at BETWEEN '{start.isoformat()}' AND '{end.isoformat()}'
 AND (e.stage IN ('BUSINESS','RESULT','CLIENT','LEGACY','SYSTEM') OR (e.stage='RESPONSE' AND e.outcome<>'SUCCESS') OR
 (e.stage='ATTEMPT' AND NOT EXISTS (SELECT 1 FROM audit_event r WHERE r.request_id=e.request_id AND r.stage<>'ATTEMPT' AND r.id<={bound}))) GROUP BY e.outcome""")
 expected={k:int(n) for k,n in (line.split('|') for line in rows.splitlines())}
 check('audit counts and total at snapshot '+str(bound),expected=={x['outcome']:x['count'] for x in body['counts']} and sum(expected.values())==body['total'])
(out/'parity.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf8')
print('passed',len(results))