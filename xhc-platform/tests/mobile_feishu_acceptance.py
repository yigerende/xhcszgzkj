"""Local API acceptance. External applications remain disabled; fixtures are precisely recycled."""
import json,uuid,secrets,sys,time,concurrent.futures
from pathlib import Path
from smoke import ROOT,login,client,call,check,checks
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows
OUT=ROOT/'docs/verification/mobile-feishu-20261117';OUT.mkdir(parents=True,exist_ok=True)
tag='mf'+uuid.uuid4().hex[:10];a=None;user=None;app=None;module=None;rule=None
def req(method,path,body=None,s=None,status=200):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 assert r.status_code==status,(method,path,r.status_code,r.text[:250],status)
 return r.json() if r.content else {}
def main():
 global a,user,app,module,rule
 a=login('admin');settings=req('GET','/admin/feishu/settings');addresses=req('GET','/admin/system-addresses')
 check('All published deployment addresses stay empty',all(not v for k,v in addresses.items() if k.endswith('_url')))
 check('No Feishu communication or login enabled',not settings['sync_enabled'] and not settings['login_enabled'])
 for key in ['api_url','pc_url','mobile_url']:
  req('PUT','/admin/system-addresses',dict(addresses,**{key:'http://outside.example.test'}),status=400)
 check('Production HTTP addresses rejected',True)
 req('PUT','/admin/system-addresses',dict(addresses,version=0),status=409);check('Address concurrent edits rejected',True)
 expected={'crm','research','supply','finance','hr'};me=req('GET','/auth/me')
 check('Admin sees five configured module workbenches',expected.issubset({x['id'] for x in me['applications']}))
 for slug in expected:
  m=req('GET','/mobile-applications/'+slug);check(slug+' opens a published portal',bool(m['portalId']) and m['mode']=='WORKBENCH')
  portal=req('GET','/admin/portals/'+m['portalId']);check(slug+' has one configured page',len(portal['configuration']['pages'])==1)
 for size in [10,50,100,1000]:
  page=req('GET','/admin/feishu/directory?pageSize='+str(size));check('Directory uses backend page size '+str(size),len(page['items'])<=size and page['total']>=len(page['items']))
 p1=req('GET','/admin/feishu/directory?page=1');p2=req('GET','/admin/feishu/directory?page=2')
 check('Real pagination returns different rows',len(p1['items'])==10 and not ({r['local_id'] for r in p1['items']}&{r['local_id'] for r in p2['items']}))
 req('GET','/admin/feishu/directory?pageSize=11',status=400);check('Unsupported page size rejected',True)
 # No permissions: a new isolated identity must not inherit administrator access or module visibility.
 user=tag+'_user';pw=secrets.token_urlsafe(24)
 req('POST','/admin/users',dict(username=user,displayName='移动飞书验收（临时）',orgId='c5d383fc-c4fd-45c2-8b91-866cf8749e14',securityLevel=1,roles=[],positions=[],password=pw))
 e=client();csrf=call(e,'GET','/api/auth/csrf').json();assert call(e,'POST','/api/auth/login',data=dict(username=user,password=pw),headers={csrf['headerName']:csrf['token']}).status_code==200;csrf=call(e,'GET','/api/auth/csrf').json();e.headers[csrf['headerName']]=csrf['token']
 em=req('GET','/auth/me',s=e);visible={x['id'] for x in em['applications']};print('Temporary identity modules',sorted(visible));check('Unprivileged app directory is filtered',visible!={x['id'] for x in me['applications']} and all(x['menuId'] in {m['id'] for m in em['menus']} for x in em['applications']))
 for slug in expected-visible:req('GET','/mobile-applications/'+slug,s=e,status=403)
 for path in ['/admin/feishu/settings','/admin/feishu/applications','/admin/mobile-applications']:
  req('GET',path,s=e,status=403);check('Authorization enforced '+path,True)
 base=dict(id=tag,name='临时验收应用',description='Test fixture',icon='grid',menuId='menu:knowledge',portalId=None,mode='WORKBENCH',targetMenuId=None,enabled=True,sortOrder=9999,version=1)
 module=req('POST','/admin/mobile-applications',base);req('PUT','/admin/mobile-applications/'+tag,dict(base,version=0),status=400)
 module=req('PUT','/admin/mobile-applications/'+tag,dict(base,enabled=False));req('GET','/mobile-applications/'+tag,status=403);check('Disabling application immediately blocks deep link',True)
 req('PUT','/admin/mobile-applications/'+tag,base,status=409);check('Stale application save rejected',True)
 req('POST','/admin/mobile-applications',dict(base,id=tag+'x',icon='invalid-icon'),status=400);check('Application icon validated against shared library',True)
 body=dict(name='飞书验收（临时）',appId='',tenantKey='',secret='',mobileApplicationId=tag,description='Local fixture only',enabled=False,ssoEnabled=False)
 app=req('POST','/admin/feishu/applications',body)
 req('PUT','/admin/feishu/applications/'+app['id'],dict(body,version=app['version'],enabled=True),status=400);check('Blank credentials cannot enable application',True)
 marker='fake_fixture_secret_'+tag
 app=req('PUT','/admin/feishu/applications/'+app['id'],dict(body,version=app['version'],appId='cli_'+tag,tenantKey=tag,secret=marker))
 check('Credentials never returned in application projection',app['secretConfigured'] and marker not in json.dumps(app) and 'secret_cipher' not in app)
 check('Credential encrypted at rest',rows("SELECT secret_cipher IS NOT NULL AND secret_cipher NOT LIKE 'fake_fixture_secret_%' AS encrypted FROM feishu_application WHERE id='"+app['id']+"'")[0]['encrypted'])
 req('POST','/admin/feishu/applications/'+app['id']+'/test',status=400);check('Disabled app cannot make credential network test',True)
 check('Empty addresses produce no guessed entry links',not app['mobileLink'] and not app['pcLink'] and not app['callbackUrl'])
 req('DELETE','/admin/mobile-applications/'+tag+'?version='+str(module['version']),status=400);check('Referenced application cannot be deleted',True)
 req('PUT','/admin/feishu/applications/'+app['id'],dict(body,version=app['version'],clearSecret=True,secret=marker),status=400);check('Conflicting credential intent rejected',True)
 req('PUT','/admin/feishu/settings',dict(settings,sync_enabled=True,directory_app_id=app['id']),status=400);check('Directory cannot activate without ready app',True)
 rule=req('POST','/admin/feishu/message-rules',dict(name='临时消息规则',event='TASK',appId=app['id'],enabled=False,version=1))
 check('Message rule persisted with backend pagination',any(x['id']==rule['id'] for x in req('GET','/admin/feishu/message-rules')['items']))
 anonymous=client();req('GET','/auth/feishu/callback?state=bad&code=fixture',s=anonymous,status=401);check('Invalid OAuth callback rejected before exchange',True)
 check('Anonymous login status remains disabled',not req('GET','/auth/feishu/status',s=anonymous)['enabled'])
 req('GET','/auth/feishu/login',s=anonymous,status=409);check('Unconfigured login does not redirect externally',True)
 req('POST','/admin/mobile-applications',base,s=e,status=403);check('Ordinary identity cannot configure applications',True)
 # Ten authenticated clients, read-only local baseline; no production-capacity claim.
 sessions=[]
 for _ in range(10):
  c=client();c.cookies.update(a.cookies);sessions.append(c)
 endpoints=['/auth/me','/admin/feishu/directory','/admin/mobile-applications','/admin/feishu/settings']
 def worker(c):
  timings=[]
  for i in range(20):
   start=time.perf_counter();r=call(c,'GET','/api'+endpoints[i%len(endpoints)]);timings.append(dict(ms=round((time.perf_counter()-start)*1000,2),status=r.status_code))
  return timings
 with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:timings=sum(list(pool.map(worker,sessions)),[])
 times=sorted(x['ms'] for x in timings);check('Ten concurrent clients: 200 read requests succeed',all(x['status']==200 for x in timings))
 (OUT/'local-performance.json').write_text(json.dumps(dict(clients=10,requests=len(times),p50Ms=times[len(times)//2],p95Ms=times[int(len(times)*.95)],maxMs=max(times),scope='Read-only local API check, not production capacity certification'),indent=2),'utf8')
 check('Fixture secret absent from audit payloads',rows("SELECT count(*) AS n FROM audit_event a WHERE strpos(to_jsonb(a)::text,'"+marker+"')>0")[0]['n']==0)
finally_cleanup=[]
if __name__=='__main__':
 try:main()
 finally:
  if a:
   if rule:
    r=next(x for x in req('GET','/admin/feishu/message-rules?pageSize=1000')['items'] if x['id']==rule['id']);req('DELETE','/admin/feishu/message-rules/'+r['id']+'?version='+str(r['version']));finally_cleanup.append('message rule')
   if app:
    r=req('GET','/admin/feishu/applications/'+app['id']);req('DELETE','/admin/feishu/applications/'+r['id']+'?version='+str(r['version']));finally_cleanup.append('feishu application')
   if module:
    r=req('GET','/admin/mobile-applications/'+tag);req('DELETE','/admin/mobile-applications/'+tag+'?version='+str(r['version']));finally_cleanup.append('mobile application')
   if user:
    r=next((x for x in req('GET','/admin/lists/users?q='+user)['items'] if x['username']==user),None)
    if r:req('DELETE','/admin/users/'+user+'?version='+str(r['version']));finally_cleanup.append('temporary user')
  (OUT/'api-acceptance.json').write_text(json.dumps(dict(checks=checks,fixturePrefix=tag,recycled=finally_cleanup),ensure_ascii=False,indent=2),'utf8')
