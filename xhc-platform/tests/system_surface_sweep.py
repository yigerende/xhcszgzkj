"""Read-only navigation sweep of every current configured employee destination and admin route."""
import os,json,time,re,sys
from urllib.parse import urlsplit
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,login,call
OUT=ROOT/os.environ.get('XHC_VERIFICATION_DIR','docs/verification/engines-full-regression-20261117')/'system_surface_sweep'
def main():
 OUT.mkdir(parents=True,exist_ok=True);expect.set_options(timeout=15000);a=login('admin');inventory=call(a,'GET','/api/auth/me').json()['menus'];(OUT.parent/'current-menu-inventory.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),'utf8');destinations={}
 for m in inventory:
  path=m.get('path')
  if path and path.startswith('/') and not m['name'].startswith('TEMP'):destinations.setdefault(path,m['name'])
 admins=re.findall(r"path:\s*'([^']+)'",(ROOT/'apps/admin/src/main.ts').read_text('utf8'));admins=[x for x in admins if ':' not in x and x!='/no-access']
 previous=json.loads((OUT/'results.json').read_text('utf8')) if '--resume' in sys.argv and (OUT/'results.json').exists() else dict(routes=[])
 results=[r for r in previous['routes'] if not r['issue']];done={(r['surface'],r['path']) for r in results};issues=[];checks=[];module_shots=set()
 def check(name,value):
  checks.append(dict(name=name,passed=bool(value)));print(('PASS ' if value else 'FAIL ')+name,flush=True)
  (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 def persist():(OUT/'results.json').write_text(json.dumps(dict(routes=results,issues=issues),ensure_ascii=False,indent=2),'utf8')
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for surface,base,paths,w,h in [('PC','http://127.0.0.1:15176',destinations,1366,768),('H5','http://127.0.0.1:15178/m',destinations,390,844),('ADMIN','http://127.0.0.1:15177',{x:x for x in admins},1536,960),('AGENT-PC','http://127.0.0.1:15181',{'/assistant':'芯华超助手'},1366,768),('AGENT-H5','http://127.0.0.1:15182/m',{'/assistant':'芯华超助手'},390,844)]:
   c=b.new_context(viewport=dict(width=w,height=h),is_mobile=surface in ['H5','AGENT-H5'],has_touch=surface in ['H5','AGENT-H5'],reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(12000);errors=[];failed=[]
   p.on('pageerror',lambda e:errors.append(str(e)))
   p.on('response',lambda r:failed.append(dict(status=r.status,path=urlsplit(r.url).path)) if '/api/' in r.url and r.status>=400 else None)
   for idx,(path,name) in enumerate(paths.items()):
    if (surface,path) in done:continue
    errors.clear();failed.clear();exception='';started=time.perf_counter()
    try:
     p.goto(base+path);p.wait_for_load_state('networkidle');p.wait_for_timeout(100)
     p.locator('[aria-busy=true]:visible').first.wait_for(state='hidden',timeout=12000) if p.locator('[aria-busy=true]:visible').count() else None
    except Exception as e:exception=str(e).splitlines()[0]
    metrics=p.evaluate('''()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,content:document.body.innerText.trim().length,setupRequired:!!document.querySelector('.assistant-launch')&&document.body.innerText.includes('请管理员配置独立助手访问地址'),alerts:[...document.querySelectorAll('[role=alert],.mw-error,.pd-error')].filter(e=>e.getBoundingClientRect().height>0).map(e=>e.textContent.trim().slice(0,180))})''')
    issue=bool(exception or errors or failed or metrics['scrollWidth']>w+1 or (metrics['content']<30 and not metrics.get('setupRequired')) or '/no-access' in p.url)
    row=dict(surface=surface,path=path,name=name,ms=round((time.perf_counter()-started)*1000),metrics=metrics,errors=errors.copy(),httpErrors=failed.copy(),exception=exception,finalPath=urlsplit(p.url).path,issue=issue);results.append(row)
    if issue:issues.append(row);p.screenshot(path=str(OUT/(surface+'-issue-'+str(idx)+'.png')))
    family=path.split('/')[1] if '/' in path[1:] else path
    key=(surface,family)
    if key not in module_shots or path.startswith('/portals/'):
     p.screenshot(path=str(OUT/(surface+'-'+str(idx)+'.png')));module_shots.add(key)
    persist()
    if idx%30==0:print(surface+' '+str(idx+1)+'/'+str(len(paths))+' issues='+str(len(issues)),flush=True)
   if surface in ['PC','H5']:
    p.goto(base+'/');expect(p.locator('.pd-grid')).to_be_visible();theme=p.get_by_role('button',name='切换深色主题',exact=True)
    if theme.count():theme.click();expect(p.get_by_role('button',name='切换浅色主题',exact=True)).to_be_visible();p.get_by_role('button',name='切换浅色主题',exact=True).click();check(surface+' theme toggle keyboard-labelled and reversible',True)
    if surface=='H5':
     for width in [320,375,430]:
      p.set_viewport_size(dict(width=width,height=844));check('H5 home no document overflow '+str(width),p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
      check('H5 header primary touch actions at least 44px '+str(width),p.locator('.m-header>button,.m-header>.m-message-link').evaluate_all('(els)=>els.every(e=>{const r=e.getBoundingClientRect();return r.width>=43&&r.height>=43})'))
     p.set_viewport_size(dict(width=390,height=844));p.get_by_role('button',name='打开工作应用',exact=True).click();expect(p.get_by_role('button',name='关闭工作应用',exact=True)).to_be_visible();p.get_by_placeholder('搜索业务、流程与服务').fill('不存在的应用');check('H5 directory supports empty search and accessible close',p.get_by_role('button',name='关闭工作应用',exact=True).is_visible());p.get_by_role('button',name='关闭工作应用',exact=True).click()
    # Deliberate read failure must expose retry and recover, without changing business state.
    p.route('**/api/portal/layout**',lambda route:route.abort());p.goto(base+'/');expect(p.locator('.pd-error')).to_be_visible();p.unroute('**/api/portal/layout**');p.locator('.pd-error').get_by_role('button',name='重试',exact=True).click();expect(p.locator('.pd-grid')).to_be_visible();expect(p.locator('.pd-error')).to_have_count(0);check(surface+' failed portal read exposes retry and recovers',True)
   check(surface+' every configured destination inspected',len([r for r in results if r['surface']==surface])==len(paths));c.close()
  b.close()
 persist();check('No unhandled browser errors or broken permitted destinations',not issues)
 assert not issues,[(r['surface'],r['path'],r['exception'],r['httpErrors'],r['metrics']['scrollWidth']) for r in issues]
 assert all(c['passed'] for c in checks),'Interaction checks failed'
if __name__=='__main__':main()
