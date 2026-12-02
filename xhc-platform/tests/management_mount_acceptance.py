"""Mount real administration pages for a non-ADMIN employee; restore all test grants/menus."""
import json,uuid,time,secrets
from concurrent.futures import ThreadPoolExecutor
import psycopg2
from playwright.sync_api import sync_playwright
from smoke import ROOT,call,client,login,check,checks,credentials
from audit import sql,literal
from directory_acceptance import employee_login
OUT=ROOT/'docs/verification/management-mounts';OUT.mkdir(parents=True,exist_ok=True)
registry=json.loads((ROOT/'server/src/main/resources/management/pages.json').read_text('utf8'))
a=None;e=None;who='mount_'+uuid.uuid4().hex[:8];password=secrets.token_urlsafe(20);saved={};menus=[];run=None;timings=[];errors=[]

def req(method,path,body=None,session=None,status=200):
 r=call(session or a,method,path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:print('Unexpected',method,path,r.status_code,r.text[:200],flush=True)
 check(method+' '+path+' '+str(status),r.status_code==status)
 return r.json() if r.content else None

def access(id,grant=True,**changes):
 p='/api/admin/access/resources/'+id;x=req('GET',p)
 if id not in menus:saved.setdefault(id,x)
 rules=[r for r in x['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]
 if grant:rules.append(dict(subjectType='USER',subjectId=who,includeDescendants=False,minLevel=0,maxLevel=100))
 req('PUT',p,{**x['resource'],**changes,'rules':rules})

def menu(name,key=None,parent=None):
 x=req('POST','/api/admin/menus',dict(name=name,kind='SIDE_MENU' if parent else 'TOP_MENU',parentId=parent,pageKey=key,icon='settings',sortOrder=9000,enabled=True,minLevel=0,description='MOUNT 验收专用，非正式配置'))
 menus.append(x['id']);return x['id']

def monitor():return req('GET','/api/admin/flow-operations/monitor/'+run,session=e)
def intervene(action,session=None):
 d=req('GET','/api/admin/flow-operations/monitor/'+run,session=session or e)
 return req('POST','/api/admin/flow-operations/monitor/'+run+'/interventions',dict(action=action,reason='MOUNT 非管理员授权操作验收',version=d['version'],recordVersion=d['recordVersion'],requestId=str(uuid.uuid4())),session=session or e)

def main():
 global a,e,run
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin')
 req('POST','/api/admin/users',dict(username=who,displayName='MOUNT 授权员工验收',orgId='example',securityLevel=50,password=password,roles=['EMPLOYEE'],positions=[]))
 e=employee_login(who,password)
 try:
  check('Non-ADMIN identity', 'ROLE_ADMIN' not in req('GET','/api/auth/me',session=e)['permissions'])
  catalogue=req('GET','/api/admin/menus/pages')['pages'];check('All registered management pages are mountable',len([p for p in catalogue if p['key'].startswith('management:')])==len(registry))
  root=menu('MOUNT 管理工作区');access(root)
  entries={p['key']:menu('MOUNT '+p['name'],'management:'+p['key'],root) for p in registry}
  for mid in entries.values():access(mid)
  access(entries['flow-operations'],False)
  req('GET','/api/auth/navigation?path=/manage/flow-monitor',session=e,status=403)
  req('GET','/api/admin/flow-operations/monitor',session=e,status=403)
  access('flows:monitor');access(entries['flow-monitor'],False)
  req('GET','/api/admin/flow-operations/monitor',session=e,status=403)
  access(entries['flow-monitor']);req('GET','/api/auth/navigation?path=/manage/flow-monitor',session=e)
  check('No per-flow scope gives no rows',req('GET','/api/admin/flow-operations/monitor',session=e)['total']==0)
  fix=json.loads((ROOT/'docs/verification/workflow-monitoring/fixtures.json').read_text('utf8'));flow=fix['workflow'];model=fix['model']
  access('flow:'+flow+':monitor')
  record=req('POST','/api/models/'+model+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='MOUNT 干预验收',memo='',secret='PRIVATE-MOUNT')))
  run=req('POST','/api/flows/runs',dict(workflowId=flow,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())))['id']
  d=monitor();check('No data-scope bypass for mounted monitor',d['formReadable']==False);req('GET','/api/admin/flow-operations/monitor/'+run+'/form',session=e,status=403)
  req('POST','/api/admin/flow-operations/monitor/'+run+'/interventions',dict(action='PAUSE',reason='Denied',version=d['version'],recordVersion=d['recordVersion'],requestId=str(uuid.uuid4())),session=e,status=403)
  access('flows:intervene');access('flow:'+flow+':intervene');intervene('PAUSE');check('Non-admin can perform explicit scoped intervention',monitor()['paused_at'] is not None);intervene('RESUME')
  for props in [dict(enabled=False),dict(minLevel=51)]:
   access(root,**props);req('GET','/api/admin/flow-operations/monitor',session=e,status=403);req('GET','/api/auth/navigation?path=/manage/flow-monitor',session=e,status=403);access(root,enabled=True,minLevel=0)
  access('flows:monitor',False);req('GET','/api/navigation/resolve?path=/manage/flow-monitor',session=e,status=403);access('flows:monitor')
  # A parent can be an authorized directory while its own management page is unavailable.
  m=req('GET','/api/admin/menus/'+entries['flow-monitor']);req('PUT','/api/admin/menus/'+m['id'],{**m,'parentId':entries['overview']})
  nav=req('GET','/api/auth/me',session=e)['menus'];parent=next(x for x in nav if x['id']==entries['overview']);check('Page-denied parent remains a directory for allowed child',parent['path'] is None and any(x['id']==entries['flow-monitor'] for x in nav))
  req('GET','/api/auth/navigation?path=/manage/overview',session=e,status=403);req('GET','/api/auth/navigation?path=/manage/flow-monitor',session=e)
  m=req('GET','/api/admin/menus/'+entries['flow-monitor']);req('PUT','/api/admin/menus/'+m['id'],{**m,'parentId':root})
  req('GET','/api/admin/users',session=e,status=403);req('GET','/api/openapi',session=e,status=403);req('GET','/api/admin/not-registered',session=e,status=403)
  # A request already past the HTTP gate must recheck its menu after waiting for policy changes.
  d=monitor();body=dict(action='PAUSE',reason='LOCK MOUNT revocation',version=d['version'],recordVersion=d['recordVersion'],requestId=str(uuid.uuid4()))
  with psycopg2.connect(host='127.0.0.1',port=15432,dbname='xhc_enterprise',user='xhc_app',password=credentials['databaseApp']) as conn:
   with conn.cursor() as cur:
    cur.execute('SELECT pg_advisory_xact_lock(82745109)')
    with ThreadPoolExecutor(max_workers=1) as pool:
     pending=pool.submit(call,e,'POST','/api/admin/flow-operations/monitor/'+run+'/interventions',json=body)
     waiting=False
     for _ in range(60):
      cur.execute("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE wait_event='advisory' AND pid<>pg_backend_pid())");waiting=cur.fetchone()[0]
      if waiting:break
      time.sleep(.05)
     check('Intervention is waiting at policy barrier',waiting)
     cur.execute('UPDATE access_resource SET enabled=false WHERE id=%s',(root,));conn.commit()
     response=pending.result(timeout=15);check('Menu revocation at lock blocks previously admitted command',response.status_code==403)
  access(root,enabled=True);check('Denied command did not suspend process',monitor()['paused_at'] is None)
  # Grant view capabilities, not ADMIN, to exercise every real management page.
  for permission in sorted(set(p for item in registry for p in item['permissions'])|{'permissions:write','models:write','browsers:read','connectors:read','actions:read','extensions:read','org:read','messages:manage'}):access(permission)
  access(entries['flow-operations'])
  for item in registry:req('GET','/api/auth/navigation?path=/manage/'+item['key'],session=e)
  for path in ['/api/admin/directory/options','/api/admin/engine-categories/models','/api/admin/engine-categories/flows','/api/admin/engine-categories/portals','/api/admin/lists/models','/api/admin/lists/flows','/api/admin/crm/configs','/api/admin/access/options','/api/admin/forms','/api/admin/maps','/api/admin/message-templates']:
   req('GET',path,session=e)
  # Same configuration save path, version checking, and audit for the employee.
  cat=req('POST','/api/admin/engine-categories/models',dict(name='MOUNT '+who,description='验收',sortOrder=9000,parentId=None),session=e)
  req('PUT','/api/admin/engine-categories/models/'+cat['id'],dict(name='MOUNT '+who+' updated',description='验收',sortOrder=9000,parentId=None,version=cat['version']),session=e)
  req('DELETE','/api/admin/engine-categories/models/'+cat['id']+'?version='+str(cat['version']+1),session=e)
  with sync_playwright() as pw:
   b=pw.chromium.launch();ctx=b.new_context(viewport=dict(width=1366,height=768));page=ctx.new_page();page.set_default_timeout(30000)
   page.on('pageerror',lambda error:errors.append(str(error)))
   page.goto('http://127.0.0.1:5173/manage/flow-monitor')
   try:page.locator('#username').fill(who)
   except Exception:
    page.screenshot(path=str(OUT/'login-failure.png'));print('Login page failure',page.url,page.locator('body').inner_text()[:1000],errors);raise
   page.locator('#password').fill(password);page.get_by_role('button',name='登录工作空间',exact=True).click()
   page.locator('.fm-list [aria-busy="false"]').wait_for();check('Mounted monitor uses portal shell',page.locator('.ep-portal-brand').count()==1 and page.locator('.ep-admin-brand').count()==0)
   page.screenshot(path=str(OUT/'monitor-in-portal-1366.png'),full_page=True)
   for key,heading,ready in [('models','建模管理','[data-list-endpoint][aria-busy="false"]'),('workflows','流程引擎','[data-list-endpoint][aria-busy="false"]'),('organization','组织与人员',None),('navigation','应用与菜单','.menu-management'),('crm','CRM 管理',None),('flow-monitor','流程监控','.fm-list [aria-busy="false"]')]:
    before=time.perf_counter();page.locator('a[href="/manage/'+key+'"]').first.click();page.wait_for_url('**/manage/'+key);page.locator('#content h1,#content h2').first.wait_for()
    if ready:page.locator(ready).first.wait_for()
    timings.append(dict(page=key,readyMs=round((time.perf_counter()-before)*1000,1)))
    page.wait_for_load_state('networkidle');page.screenshot(path=str(OUT/(key+'-1366.png')))
    check('Mounted '+key+' no page horizontal overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
   # Verify every remaining registered component resolves and its initial API reads are authorized.
   for key in [p['key'] for p in registry if p['key'] not in ['models','workflows','organization','navigation','crm','flow-monitor']]:
    failed=[]
    def capture(response):
     if '/api/' in response.url and response.status>=400:failed.append((response.status,response.url.split('/api/',1)[1]))
    page.on('response',capture);page.goto('http://127.0.0.1:5173/manage/'+key);page.locator('#content h1,#content h2').first.wait_for();page.wait_for_load_state('networkidle');page.remove_listener('response',capture)
    if failed:print('Page API failures',key,failed)
    check('Mounted '+key+' initial reads succeed',not failed)
   # Shared editor cross-links must stay in /manage, preserving current query.
   page.goto('http://127.0.0.1:5173/manage/models');page.locator('[data-list-endpoint][aria-busy="false"]').wait_for();check('Cross-management link stays in portal',page.locator('.model-list-tools a[href="/manage/forms"]').count()==1)
   page.goto('http://127.0.0.1:5173/manage/navigation');page.get_by_role('button',name='＋ 新增菜单',exact=True).click();page.get_by_role('combobox',name='绑定页面',exact=True).fill('管理 · 流程');page.get_by_text('管理功能（可授权员工使用）',exact=True).wait_for();page.screenshot(path=str(OUT/'page-picker-1366.png'));page.keyboard.press('Escape');page.get_by_role('button',name='取消',exact=True).last.click()
   access(root,False);page.goto('http://127.0.0.1:5173/manage/flow-monitor');page.wait_for_url('**/no-access');check('Same browser session loses mounted page immediately',page.locator('.fm-list').count()==0);access(root)
   page.set_viewport_size(dict(width=390,height=844));page.goto('http://127.0.0.1:15175/m/manage/flow-monitor');page.get_by_role('heading',name='此管理页面采用电脑布局').wait_for();check('H5 keeps authorized entry with honest PC-first support',page.get_by_role('link',name='打开电脑布局 ↗').get_attribute('href').endswith('/manage/flow-monitor'));page.screenshot(path=str(OUT/'mobile-entry-390.png'));check('H5 no overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
   check('No browser JavaScript errors',not errors);b.close()
  check('Actual employee identity in intervention history',sql("SELECT count(*) FROM workflow_intervention WHERE run_id="+literal(run)+" AND actor="+literal(who))=='2')
  check('Read, denied and committed operations all audited',int(sql("SELECT count(DISTINCT outcome) FROM audit_event WHERE actor="+literal(who)+" AND outcome IN ('SUCCESS','DENIED')"))==2 and int(sql("SELECT count(*) FROM audit_event WHERE actor="+literal(who)+" AND stage='BUSINESS'"))>=5)
 finally:
  if run:
   d=req('GET','/api/admin/flow-operations/monitor/'+run)
   if d['status'] in ['PENDING','RETURNED']:intervene('TERMINATE',a)
  for id,x in saved.items():
   now=req('GET','/api/admin/access/resources/'+id);req('PUT','/api/admin/access/resources/'+id,{**x['resource'],'version':now['resource']['version'],'rules':x['rules']})
  for id in reversed(menus):
   x=req('GET','/api/admin/menus/'+id);req('DELETE','/api/admin/menus/'+id+'?version='+str(x['version']))
  u=next(u for u in req('GET','/api/admin/users') if u['username']==who);req('PUT','/api/admin/users/'+who+'/state',dict(enabled=False,version=u['version']))
  (OUT/'acceptance.json').write_text(json.dumps(dict(checks=checks,timings=timings,errors=errors),ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':main()
