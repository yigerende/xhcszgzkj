"""Actual browser checks for categorized portal management and five configurable workspaces."""
import asyncio,json,uuid
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/portal-presets';OUT.mkdir(parents=True,exist_ok=True)
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf8'));TAG='门户验证 '+uuid.uuid4().hex[:6]
async def main():
 checks=[];errors=[];timings=[];pid=None;cid=None
 async with async_playwright() as p:
  b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':1366,'height':900},timezone_id='Asia/Shanghai');page=await ctx.new_page();page.set_default_timeout(20000);page.on('pageerror',lambda e:errors.append(str(e)))
  async def api(m,path,data=None):return await page.evaluate('''async ({m,path,data})=>{const c=await fetch('/api/auth/csrf').then(r=>r.json());const r=await fetch('/api'+path,{method:m,headers:{'Content-Type':'application/json',[c.headerName]:c.token,'X-XHC-Surface':'admin'},...(data?{body:JSON.stringify(data)}:{})});return {status:r.status,body:await r.json()}}''',{'m':m,'path':path,'data':data})
  async def shot(name):
   await page.wait_for_function("document.querySelectorAll('[aria-busy=true]').length===0")
   await page.locator('.navigation-pending').wait_for(state='hidden');assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name
   await page.screenshot(path=str(OUT/(name+'.png')),full_page=True)
  async def ready():await page.wait_for_function("document.querySelectorAll('.pd-grid>section,.pd-grid>div').length>0 && document.querySelectorAll('[aria-busy=true]').length===0")
  try:
   await page.goto('http://127.0.0.1:15174/portals');await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click()
   await page.get_by_role('heading',name='门户配置',exact=True).wait_for();await page.locator('.cw-table tbody tr').filter(has_text='CEO 全公司驾驶舱').wait_for();assert await page.locator('.cw-table tbody tr').count()==5
   await shot('admin-categories-1366');checks.append('Five published portals appear in management with real categories')
   await page.locator('.category-choice').filter(has_text='业务协同').click();await page.wait_for_function("document.querySelectorAll('.cw-table tbody tr').length===3");checks.append('Category filters three business portals immediately')
   await page.get_by_role('button',name='新增根分类').click();dialog=page.get_by_role('dialog',name='新建分类',exact=True);await dialog.get_by_label('分类名称',exact=True).fill(TAG);await dialog.get_by_role('button',name='保存分类').click();await dialog.wait_for(state='hidden')
   r=await api('GET','/admin/engine-categories/portals?q='+TAG);cid=r['body']['items'][0]['id'];await page.locator('[data-category-id="'+cid+'"] .category-choice').click();await page.get_by_role('button',name='新建门户').click();await page.get_by_role('dialog',name='新建门户',exact=True).get_by_role('button',name='进入设计').click()
   await page.get_by_label('门户名称',exact=True).fill(TAG);await page.get_by_role('button',name='保存草稿',exact=True).click();await page.get_by_text('门户草稿已保存',exact=True).wait_for();r=await api('GET','/admin/portals?q='+TAG);pid=r['body']['items'][0]['id'];assert r['body']['items'][0]['category_id']==cid
   # Publication via the actual editor must affect an employee request, not only the draft.
   await page.get_by_label('优先级（数值越大越优先）').fill('999');await page.locator('.portal-properties').get_by_role('button',name='页面',exact=True).click();await page.get_by_label('横幅标题',exact=True).fill(TAG+' 欢迎');await page.get_by_role('button',name='发布门户',exact=True).click();await page.locator('.el-message-box').get_by_role('button',name='保存并发布',exact=True).click();await page.get_by_text('门户已发布，员工首页将采用最新版本',exact=True).wait_for()
   await shot('designer-1366');await page.goto('http://127.0.0.1:5173/');await page.locator('.ep-welcome-banner h1').filter(has_text=TAG+' 欢迎').wait_for();await ready();checks.append('New category, portal design, save and publish visibly change runtime')
   # Remove only our fixture before observing the approved presets.
   r=await api('GET','/admin/portals/'+pid);await api('DELETE','/admin/portals/'+pid+'?version='+str(r['body']['version']));pid=None
   await page.reload();await ready();await shot('employee-1366')
   for name in ['营销门户','研发门户','运营门户','CEO 全公司驾驶舱','员工门户']:
    start=await page.evaluate('performance.now()');await page.get_by_label('切换门户',exact=True).select_option(label=name);await page.get_by_label('切换门户',exact=True).locator('option:checked').filter(has_text=name).wait_for(state='attached');await ready();end=await page.evaluate('performance.now()');timings.append({'portal':name,'readyMs':round(end-start,1)})
    assert await page.get_by_label('切换门户',exact=True).locator('option:checked').inner_text()==name
    await shot({'营销门户':'marketing','研发门户':'research','运营门户':'operations','CEO 全公司驾驶舱':'ceo','员工门户':'employee'}[name]+'-1366')
   checks.append('All five actual published configurations switch without JavaScript errors or page overflow')
   await page.get_by_label('切换门户',exact=True).select_option(label='CEO 全公司驾驶舱');await page.locator('.ed-heading h1').filter(has_text='全公司经营驾驶舱').wait_for();await ready();await page.set_viewport_size({'width':1920,'height':1080});await shot('ceo-1920');assert await page.locator('.pa.kpi').get_by_text('待接入权威数据',exact=True).count()==3
   link=page.locator('.pa.kpi .pa-kpi').filter(has_text='销售订单额').get_by_role('link');await link.click();await page.wait_for_url('**/crm/orders');await page.locator('.crm-page-head h1').wait_for();checks.append('CEO indicates disconnected financial/research/supply metrics and drills into authorized CRM')
   await page.set_viewport_size({'width':390,'height':844});await page.goto('http://127.0.0.1:15175/m/');await ready();await shot('employee-mobile-390');await page.get_by_label('切换门户',exact=True).select_option(label='CEO 全公司驾驶舱');await page.locator('.ed-heading h1').filter(has_text='全公司经营驾驶舱').wait_for();await ready();assert await page.locator('.pa').count()==5;await shot('ceo-mobile-390');await page.get_by_role('button',name='销售与客户',exact=True).click();await page.get_by_role('heading',name='回款业务明细',exact=True).wait_for();await shot('ceo-business-mobile-390');checks.append('Independent H5 switches portals and loads active business tab in one column')
   # Ordinary employee cannot use the CEO URL nor see it in the selector.
   other=await b.new_context(viewport={'width':1366,'height':900});ep=await other.new_page();await ep.goto('http://127.0.0.1:5173/');await ep.locator('#username').fill('employee');await ep.locator('#password').fill(CREDS['employee']);await ep.locator('button[type=submit]').click();await ep.locator('.ep-context-tag').filter(has_text='员工门户').wait_for();assert await ep.get_by_label('切换门户',exact=True).count()==0;await other.close();checks.append('Employee receives persisted default and no privileged portal selector')
   assert not errors,errors
  except Exception:
   await page.screenshot(path=str(OUT/'browser-failure.png'),full_page=True);(OUT/'browser-failure.txt').write_text(await page.locator('body').inner_text(),encoding='utf8');raise
  finally:
   await page.goto('http://127.0.0.1:15174/portals')
   if pid:
    r=await api('GET','/admin/portals/'+pid);await api('DELETE','/admin/portals/'+pid+'?version='+str(r['body']['version']))
   if cid:
    r=await api('GET','/admin/engine-categories/portals/'+cid);await api('DELETE','/admin/engine-categories/portals/'+cid+'?version='+str(r['body']['version']))
   (OUT/'browser.json').write_text(json.dumps({'checks':checks,'timings':timings,'errors':errors},ensure_ascii=False,indent=2),encoding='utf8');await b.close()
 print(str(len(checks))+' browser groups passed')
asyncio.run(main())
