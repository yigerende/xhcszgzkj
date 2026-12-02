"""Real HTTP acceptance, exact-ID fixture cleanup; no edits to imported customers."""
import hashlib,json,secrets,sys,time,uuid
from copy import deepcopy
from pathlib import Path
from smoke import ROOT,login,call,client,check,checks
from fixture_cleanup import FixtureCleanup
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows,sql

OUT=ROOT/'docs/verification/unified-browser';OUT.mkdir(parents=True,exist_ok=True)
a=login('admin');fixtures=FixtureCleanup();tag=uuid.uuid4().hex[:8]
user='ub_'+tag;category=None;created_user=False;crm_fixtures=[];saved={}
checkpoint=ROOT/'.local'/('unified-browser-'+tag+'.json')
def save_checkpoint():checkpoint.write_text(json.dumps(dict(user=user,category=category,crm=crm_fixtures,grants=list(saved),models=sorted(fixtures.models)),ensure_ascii=False,indent=2),'utf-8')
def req(method,path,body=None,session=None,status=200):
 r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:raise AssertionError(f'{method} {path}: {r.status_code}, {r.text[:500]}')
 return r.json()
def f(key,t='text',**kw):return dict(key=key,label=key,type=t,required=key=='title',width=1,options=[],**kw)
def bf(key,multiple=False):return f(key,'browser',config=dict(browserId='sys_crm_customers',version=1,multiple=multiple))
def model(label,schema):
 mid='ub_'+label+'_'+tag
 req('POST','/admin/models',dict(id=mid,name='临时浏览框验收 '+label,description='验证后精确清理',categoryId=category['id'],schema=schema));fixtures.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=1));return mid
def link(name,mode,mappings,filters=None):return dict(id=name,name=name,trigger='person',source=dict(type='BROWSER',browserId='sys_crm_customers',version=1,filters=filters or []),matches=[dict(source='owner',field='person')],conditions=[],match='ALL',empty='CLEAR',multiple=mode,mappings=[dict(source=s,target=t) for s,t in mappings])
def resolve(mid,data,changed=['person'],status=200):return req('POST','/form-links/resolve',dict(modelId=mid,modelVersion=1,data=data,changed=changed),status=status)
def grant(resource):
 if resource in saved:return
 current=req('GET','/admin/access/resources/'+resource);saved[resource]=current;save_checkpoint()
 parent=current['resource'].get('parent_id') or current['resource'].get('parentId')
 if parent:grant(parent)
 req('PUT','/admin/access/resources/'+resource,{**current['resource'],'rules':current['rules']+[dict(subjectType='USER',subjectId=user,minLevel=0,maxLevel=100,includeDescendants=False)]})
def search(q,session=None,size=1000):return req('GET','/crm/records/customers?'+__import__('urllib.parse',fromlist=['urlencode']).urlencode(dict(q=q,pageSize=size)),session=session)
try:
 manifest=json.loads((ROOT/'.local/oa-crm-import-20261110/import-manifest.json').read_text('utf-8'))
 plan=json.loads((ROOT/'.local/oa-crm-import-20261110/import-plan.json').read_text('utf-8'))
 check('562 customers and 231 external contacts complete',manifest.get('complete') and len(manifest['customers'])==562 and len(manifest['contacts'])==231)
 counts=rows("SELECT r.kind,count(*) AS total,count(*) FILTER(WHERE r.owner_pending) AS pending,count(*) FILTER(WHERE r.pool_id IS NOT NULL OR r.archived) AS excluded FROM crm_source_import i JOIN crm_record r ON r.id=i.record_id WHERE i.source_system='weaver_oa' GROUP BY r.kind")
 check('Imported scope and ownership reconcile',next(x for x in counts if x['kind']=='customers')==dict(kind='customers',total=562,pending=240,excluded=0) and next(x for x in counts if x['kind']=='contacts')['total']==231)
 for entry in [plan['customers'][0],plan['customers'][len(plan['customers'])//2],plan['customers'][-1]]:
  body=entry['customer'];rid=manifest['customers'][body['sourceId']]['id'];r=req('GET','/crm/records/customers/'+rid)
  check('Imported snapshot '+body['sourceId'],r['name']==body['name'] and r['owner']==body['owner'] and r['status']==body['status'] and all(r['data'].get(k)==v or v=='' and r['data'].get(k) is None for k,v in body['data'].items()))
 first=plan['customers'][0]['customer'];result=req('POST','/admin/crm/source-import',first)
 check('Source replay keeps one object',result['replayed'] and result['id']==manifest['customers'][first['sourceId']]['id'])
 req('POST','/admin/crm/source-import',{**first,'name':first['name']+' changed'},status=409);check('Changed source cannot overwrite business',True)
 for size in [10,50,100,1000]:
  r=req('GET','/browsers/sys_crm_customers/records?version=1&pageSize='+str(size));check('Browser database pagination '+str(size),r['total']==562 and len(r['items'])==min(size,562) and r['pageSize']==size)
 source=req('GET','/admin/browsers/sys_person');req('POST','/admin/browsers',dict(id='sys_person',name='changed',version=1,enabled=True,definition=source['definition']),status=400);check('System source contract protected',True)
 org=req('GET','/auth/me')['orgId'];pwd=secrets.token_urlsafe(28)
 req('POST','/admin/users',dict(username=user,displayName='临时浏览框权限验收 '+tag,orgId=org,securityLevel=100,password=pwd,roles=[],positions=[]));created_user=True
 e=client();csrf=call(e,'GET','/api/auth/csrf').json();r=call(e,'POST','/api/auth/login',data=dict(username=user,password=pwd),headers={csrf['headerName']:csrf['token']});assert r.status_code==200
 csrf=call(e,'GET','/api/auth/csrf').json();e.headers[csrf['headerName']]=csrf['token']
 req('GET','/browsers/sys_crm_customers/records?version=1',session=e,status=403);req('GET','/browsers/sys_person/records?version=1',session=e,status=403);check('No role cannot read directory or CRM browser',True)
 grant('crm:customers:read');grant('crm:scope:all:read')
 grant('directory:select');people=req('GET','/browsers/sys_person/records?version=1',session=e)
 person=next(x for x in req('GET','/browsers/sys_person/records?version=1&pageSize=1000')['items'] if x['id'] not in ['admin',user])
 req('GET','/browsers/sys_person/details/'+person['id'],session=e,status=403);check('Directory selection does not grant work-contact details',True)
 grant('directory:read');detail=req('GET','/browsers/sys_person/details/'+person['id'],session=e)
 check('Person details exclude private HR and credentials',not any(x in json.dumps(detail).lower() for x in ['password','salary','bankaccount']) and any(f['key']=='branch_name' for f in detail['fields']))
 # Search probes live in one temporary customer and its external contact.
 secret_phone='178'+str(int(tag,16)).zfill(8)[-8:];secret_mail=tag+'@example.invalid';contact_word='外联'+tag;address='测试园区'+tag
 customer=req('POST','/crm/records/customers',dict(requestId=str(uuid.uuid4()),name='临时搜索验收 '+tag,customerId=None,securityLevel=0,data=dict(level='未评级',phone=secret_phone,email=secret_mail,address=address,internal_contact=dict(id=person['id'],label='forged'))));crm_fixtures.append(('customers',customer['id']));save_checkpoint()
 contact=req('POST','/crm/records/contacts',dict(requestId=str(uuid.uuid4()),name=contact_word,customerId=customer['id'],securityLevel=0,data=dict(phone='166'+str(int(tag,16)).zfill(8)[-8:])));crm_fixtures.append(('contacts',contact['id']));save_checkpoint()
 check('CRM person selector canonicalizes name',customer['data']['internal_contact']['label']==person['label'])
 for label,q in [('address',address),('phone',secret_phone),('email',secret_mail.upper()),('internal contact',person['label']),('related external contact',contact_word),('formatted code',customer['code']),('number',str(customer['number']))]:
  r=search(q);check('Search '+label,customer['id'] in [x['id'] for x in r['items']])
 for q in [secret_phone,secret_mail,contact_word]:check('Search hides unauthorized sensitive or related field',search(q,e)['total']==0)
 grant('crm:contact:read');check('Contact permission immediately enables search',search(secret_phone,e)['total']==1)
 grant('crm:contacts:read');check('Related contact domain permission enables search',search(contact_word,e)['total']==1)
 check('SQL and wildcard characters are literal',search("' OR 1=1 --")['total']==0 and search('%_')['total']==0)
 r=req('GET','/browsers/sys_crm_customers/records?version=1&q='+secret_phone);check('Browser reuses enhanced CRM search',r['total']==1 and r['items'][0]['id']==customer['id'])
 category=req('POST','/admin/engine-categories/models',dict(name='临时统一浏览框验收 '+tag,description='完成即清理',sortOrder=9999))
 owner=next(x for x in rows("SELECT owner,count(*) AS n FROM crm_record WHERE kind='customers' AND NOT archived AND owner IS NOT NULL GROUP BY owner HAVING count(*) BETWEEN 2 AND 100") if x['owner']!='admin');expected=owner['n'];data=dict(title='临时联动验收',person=dict(id=owner['owner'],label='forged'))
 schema=dict(titleField='title',fields=[f('title'),f('person','person'),f('total','number'),f('rows','subtable',config=dict(fields=[bf('customer'),f('name')]))],presentation=dict(dataLinks=[link('count','COUNT',[('$count','total')]),link('all','ALL',[('$record','rows.customer'),('name','rows.name')])]))
 mid=model('main',schema);patch=resolve(mid,data)['patch'];check('Owner ID to all authorized customers and count',patch['total']==expected and len(patch['rows'])==expected and all(x['customer'][0]['id'] for x in patch['rows']))
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={**data,'total':99999}));fixtures.register('records',r['id']);check('Server save recalculates untrusted count and details',r['data']['total']==expected and len(r['data']['rows'])==expected)
 zero=resolve(mid,{**data,'person':None})['patch'];check('Clearing trigger clears rows and count',zero['rows']==[] and zero['total']==0)
 auto='sys_m_'+hashlib.md5(mid.encode()).hexdigest()[:20];check('New published model registers system browser',req('GET','/admin/browsers/'+auto)['source_kind']=='SYSTEM')
 modelinfo=req('GET','/admin/models/'+mid);req('POST','/admin/models/'+mid+'/publish',dict(version=modelinfo['version']));check('Model republish preserves old browser binding',req('GET','/admin/browsers/'+auto)['version']==2 and req('GET','/admin/browsers/'+auto+'/versions/1')['definition']['modelVersion']==1)
 one=deepcopy(schema);one['fields']=[f('title'),f('person','person'),bf('customer')];one['presentation']['dataLinks']=[link('one','ERROR',[('$record','customer')])];single=model('single',one);resolve(single,data,status=400);check('Ambiguous results do not silently choose one',True)
 invalid=deepcopy(one);invalid['fields'][-1]['config']['browserId']='sys_person';req('POST','/admin/models',dict(id='ub_invalid_'+tag,name='invalid',description='',categoryId=category['id'],schema=invalid),status=400);check('Wrong browser mapping rejected',True)
 # Imported rows are read only throughout this test; protection checked with a fixture.
 refmodel=model('reference',dict(titleField='title',fields=[f('title'),bf('customer')]))
 rr=req('POST','/models/'+refmodel+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='引用保护验收',customer=[dict(id=customer['id'],label='forged')])));fixtures.register('records',rr['id'])
 check('Saved browser name comes from source',rr['data']['customer'][0]['label']==customer['name'])
 req('POST','/crm/records/contacts/'+contact['id']+'/archive',dict(version=contact['version'],requestId=str(uuid.uuid4())));crm_fixtures.remove(('contacts',contact['id']))
 req('POST','/crm/records/customers/'+customer['id']+'/archive',dict(version=customer['version'],requestId=str(uuid.uuid4())),status=409);check('Browser references protect source from archive',True)
 check('Flyway V49 and V50 applied',sql("SELECT count(*) FROM flyway_schema_history WHERE version IN ('49','50') AND success")=='2')
except Exception:
 raise
finally:
 try:
  fixtures.cleanup()
  if category:
   c=req('GET','/admin/engine-categories/models/'+category['id']);req('DELETE','/admin/engine-categories/models/'+category['id']+'?version='+str(c['version']))
  for kind,rid in reversed(crm_fixtures):
   r=req('GET','/crm/records/'+kind+'/'+rid)
   if not r['archived']:req('POST','/crm/records/'+kind+'/'+rid+'/archive',dict(version=r['version'],requestId=str(uuid.uuid4())))
 finally:
  for resource,old in reversed(list(saved.items())):
   current=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**current['resource'],'rules':[x for x in current['rules'] if not (x['subjectType']=='USER' and x['subjectId']==user)]})
  if created_user:
   v=int(sql("SELECT access_version FROM app_user WHERE username='"+user+"'"));req('PUT','/admin/users/'+user+'/state',dict(enabled=False,version=v))
  (OUT/'acceptance.json').write_text(json.dumps(dict(checks=checks,fixtureManifest=str(fixtures.path),testedAt=time.strftime('%Y-%m-%d %H:%M:%S')),ensure_ascii=False,indent=2),'utf-8')
