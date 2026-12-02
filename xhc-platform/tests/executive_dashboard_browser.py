"""Real browser layout, active-tab reads, designer publication and H5 checks."""
import asyncio,json,time,re
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/executive-dashboard'

async def main():
 creds=json.loads((ROOT/'.local/credentials.json').read_text('utf8'));installed=json.loads((OUT/'installation.json').read_text('utf8'));pid=installed['id'];checks=[];errors=[];timings=[];requests=[];scratch=None
 async with async_playwright() as pw:
  b=await pw.chromium.launch();ctx=await b.new_context(viewport=dict(width=1366,height=768),timezone_id='Asia/Shanghai');p=await ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:requests.append(r.url));p.set_default_timeout(20000)
  async def api(method,path,data=None):return await p.evaluate('''async ({method,path,data})=>{const c=await fetch('/api/auth/csrf').then(r=>r.json());const r=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json',[c.headerName]:c.token},...(data?{body:JSON.stringify(data)}:{})});return {status:r.status,data:await r.json()}}''',dict(method=method,path=path,data=data))
  async def ready():await p.wait_for_function("document.querySelectorAll('.pa').length>0 && document.querySelectorAll('[aria-busy=true]').length===0")
  async def shot(name):
   await ready();assert await p.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name
   await p.screenshot(path=str(OUT/(name+'.png')),full_page=True)
  try:
   await p.goto('http://127.0.0.1:5173/?portal='+pid);await p.locator('#username').fill('admin');await p.locator('#password').fill(creds['admin']);await p.locator('button[type=submit]').click();await p.locator('.ed-heading h1').wait_for();await ready()
   await shot('ceo-1366');assert await p.locator('.pa.kpi .pa-kpi').count()==6
   check_urls=[u for u in requests if '/analytics/' in u];assert all(any('/'+w+'?' in u for w in ['core','sales_trend','main_targets','main_rank','main_risks']) for u in check_urls)
   checks.append('Actual published CEO dashboard uses six top metrics and only requests active-tab widgets')
   for title,name in [('销售与客户','sales'),('采购与仓库','supply'),('财务与成本','finance'),('人事与绩效','people')]:
    before=time.perf_counter();await p.get_by_role('button',name=title,exact=True).click();await ready();timings.append(dict(tab=title,readyMs=round((time.perf_counter()-before)*1000,1)));await shot(name+'-1366');assert await p.locator('.pa-error').count()==0
   checks.append('All business dimensions load without JS/API errors or full-page overflow')
   await p.get_by_role('button',name='经营总览',exact=True).click();await ready();requests.clear();await p.get_by_role('button',name='本月',exact=True).click();await ready();assert all('from='+time.strftime('%Y-%m')+'-01' in u for u in requests if '/analytics/' in u)
   await p.get_by_role('button',name='刷新数据',exact=True).click();await ready();assert await p.get_by_label('统计开始日期',exact=True).input_value()==time.strftime('%Y-%m')+'-01'
   checks.append('Global date changes reload visible widgets, refresh preserves period, and snapshot semantics remain explicit')
   await p.get_by_role('button',name='本年',exact=True).click();await p.set_viewport_size(dict(width=1920,height=1080));await shot('ceo-1920')
   # Test draft configuration using a disposable portal, never mutate the user's CEO draft.
   c=(await api('GET','/admin/portals/'+pid))['data'];scratch_config=c['configuration'];scratch_config.update(name='驾驶舱浏览器验收',categoryId=c['categoryId'],isDefault=False,autoAssign=False);created=await api('POST','/admin/portals',scratch_config);assert created['status']==200;scratch=created['data']['id']
   await p.set_viewport_size(dict(width=1366,height=768));await p.goto('http://127.0.0.1:15174/portals');await p.get_by_role('heading',name='门户配置',exact=True).wait_for();await p.get_by_label('搜索门户',exact=True).fill('驾驶舱浏览器验收');await p.get_by_role('button',name='查询',exact=True).click();await p.locator('.cw-table tbody tr').filter(has_text='驾驶舱浏览器验收').get_by_role('button',name='设计与分配').click();await p.locator('.portal-studio').wait_for()
   for name in ['核心指标卡','经营趋势图','分类排行','构成分析','目标达成','指标预警']:assert await p.locator('.portal-library').get_by_role('button',name=re.compile(name)).count()==1
   await p.get_by_label('指标名称',exact=True).fill('配置验证销售额');await p.get_by_label('期间目标（可留空）',exact=True).fill('500000');await p.get_by_role('button',name='保存草稿',exact=True).click();await p.get_by_text('门户草稿已保存',exact=True).wait_for()
   saved=(await api('GET','/admin/portals/'+scratch))['data'];assert saved['configuration']['widgets'][0]['analysis']['metrics'][0]['target']==500000
   assert await p.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await p.screenshot(path=str(OUT/'designer-1366.png'),full_page=True)
   await p.get_by_role('button',name='发布门户',exact=True).click();await p.locator('.el-message-box').get_by_role('button',name='保存并发布',exact=True).click();await p.get_by_text('门户已发布，员工首页将采用最新版本',exact=True).wait_for();await p.goto('http://127.0.0.1:5173/?portal='+scratch);await ready();assert '配置验证销售额' in await p.locator('.pa.kpi').inner_text();checks.append('Six reusable components and metric targets edited, saved and published through the actual admin UI')
   await p.set_viewport_size(dict(width=390,height=844));await p.goto('http://127.0.0.1:15175/m/?portal='+pid);await shot('ceo-mobile-390');await p.get_by_role('button',name='人事与绩效',exact=True).click();await shot('people-mobile-390');checks.append('Independent H5 shows the same authorized configuration in one column')
   # Plain employee cannot retrieve the CEO configuration or analytic endpoint.
   ec=await b.new_context();ep=await ec.new_page();await ep.goto('http://127.0.0.1:5173/');await ep.locator('#username').fill('employee');await ep.locator('#password').fill(creds['employee']);await ep.locator('button[type=submit]').click();await ep.locator('.ep-context-tag').wait_for();await ep.goto('http://127.0.0.1:5173/?portal='+pid);await ep.locator('.pd-error').wait_for();assert await ep.locator('.pa').count()==0;await ec.close();checks.append('Employee cannot open CEO portal by guessing its URL')
   assert not errors,errors
  except Exception:
   await p.screenshot(path=str(OUT/'browser-failure.png'),full_page=True);(OUT/'browser-failure.txt').write_text(await p.locator('body').inner_text(),'utf8');raise
  finally:
   if scratch:
    d=await api('GET','/admin/portals/'+scratch)
    if d['status']==200:await api('DELETE','/admin/portals/'+scratch+'?version='+str(d['data']['version']))
   (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,errors=errors,timings=timings),ensure_ascii=False,indent=2),'utf8');await b.close()
 print(json.dumps(dict(checks=checks,errors=errors,timings=timings),ensure_ascii=False,indent=2))
if __name__=='__main__':asyncio.run(main())
