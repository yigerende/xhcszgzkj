"""Visual and interactive category, CRM menu discovery and response feedback checks."""
import asyncio,json,time,uuid
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/engine-categories';OUT.mkdir(parents=True,exist_ok=True)
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf-8'));TAG=uuid.uuid4().hex[:7]
async def main():
 checks=[];errors=[];measure={};print('Browser acceptance starting',flush=True)
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True);ctx=await browser.new_context(viewport={'width':1366,'height':768});page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto('http://127.0.0.1:15174/models');await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click()
  await page.get_by_role('heading',name='建模管理',exact=True).wait_for()
  page.set_default_timeout(15000)
  for route,label in [('models','模型'),('workflows','流程')]:
   print('Testing',route,flush=True)
   await page.goto('http://127.0.0.1:15174/'+route)
   try:await page.get_by_role('button',name='分类管理',exact=True).wait_for()
   except Exception:
    print('DIAGNOSTIC',page.url,errors,(await page.locator('body').inner_text())[:1200],flush=True);await page.screenshot(path=str(OUT/'browser-failure.png'));raise
   await page.wait_for_load_state('networkidle')
   await page.get_by_role('button',name='分类管理',exact=True).click();manager=page.get_by_role('dialog',name=('建模' if route=='models' else '流程')+'分类管理',exact=True)
   await manager.get_by_role('button',name='新建分类',exact=False).click();editor=page.get_by_role('dialog',name='新建分类',exact=True)
   title='界面验收'+label+' '+TAG
   await editor.get_by_label('分类名称',exact=True).fill(title);await editor.get_by_label('分类说明',exact=True).fill('隔离浏览器验收分类')
   await editor.get_by_role('button',name='保存分类',exact=True).click();await editor.wait_for(state='hidden')
   await manager.get_by_label('搜索分类').fill(TAG);row=manager.locator('.el-table__row').filter(has_text=title);await row.wait_for()
   await row.get_by_role('button',name='编辑',exact=True).click();editor=page.get_by_role('dialog',name='编辑分类',exact=True);await editor.get_by_label('分类说明').fill('分类编辑已验证');await editor.get_by_role('button',name='保存分类').click();await editor.wait_for(state='hidden')
   await manager.screenshot(path=str(OUT/(route+'-category-manager.png')))
   await row.get_by_role('button',name='删除',exact=True).click();await page.locator('.el-message-box').get_by_role('button',name='删除',exact=True).click();await row.wait_for(state='hidden')
   await manager.locator('.el-dialog__headerbtn').click();await manager.wait_for(state='hidden')
   checks.append(label+' category create/search/edit/delete real API')
   await page.get_by_role('button',name='新建业务模型' if route=='models' else '＋ 新建审批流程',exact=True).click()
   create=page.get_by_role('dialog',name='新建业务模型' if route=='models' else '新建审批流程',exact=True)
   await create.get_by_role('button',name='创建模型' if route=='models' else '创建并设计',exact=True).click();await page.get_by_text('请先创建并选择分类',exact=True).wait_for();checks.append(label+' creation requires category before request')
   await create.get_by_role('button',name='取消',exact=True).click();await create.wait_for(state='hidden')
   await page.locator('.el-loading-mask').last.wait_for(state='hidden');await page.screenshot(path=str(OUT/(route+'-1366.png')))
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
  await page.goto('http://127.0.0.1:15174/navigation');await page.get_by_role('combobox',name='筛选菜单模块',exact=True).wait_for();await page.get_by_role('combobox',name='筛选菜单模块',exact=True).click();await page.get_by_role('option',name='客户管理 · 下级菜单',exact=True).click()
  await page.get_by_text('销售工作台',exact=True).first.wait_for();await page.locator('.menu-management .el-loading-mask').wait_for(state='hidden');assert not await page.locator('.menu-tree-table').get_by_text('应用中心',exact=True).count()
  rows=await page.locator('.menu-tree-table .el-table__row').count();assert rows>=10
  await page.screenshot(path=str(OUT/'crm-menu-subtree-1366.png'));checks.append('CRM subtree filter shows paginated submenus and parent path')
  assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
  await page.goto('http://127.0.0.1:5173/crm/customers');await page.locator('.crm-page-head h1').wait_for();await page.wait_for_load_state('networkidle')
  # A deliberately delayed response makes immediate UI feedback observable and repeatable.
  async def delay_detail(route):
   await asyncio.sleep(1);await route.continue_()
  await page.route('**/api/crm/records/customers/*',delay_detail)
  button=page.locator('.crm-name-cell').first;await button.wait_for();t=time.perf_counter();await button.click();await page.locator('.crm-detail-drawer .el-skeleton').wait_for();measure['detailFeedbackMs']=round((time.perf_counter()-t)*1000,1)
  await page.screenshot(path=str(OUT/'crm-detail-loading-1366.png'));assert measure['detailFeedbackMs']<650
  await page.locator('.crm-detail-head').wait_for();assert not await page.locator('.el-alert--error').count();checks.append('Detail opens with skeleton before delayed server response')
  await page.locator('.el-drawer').get_by_role('button',name='关闭',exact=True).click();await page.unroute('**/api/crm/records/customers/*',delay_detail)
  calls=[]
  def track(req):
   if '/api/crm/records/customers?' in req.url:calls.append({'url':req.url,'time':time.perf_counter()})
  await page.evaluate("window.__crmFetch=null;const originalFetch=window.fetch;window.fetch=function(...args){if(String(args[0]).includes('/crm/records/customers?'))window.__crmFetch=performance.now();return originalFetch.apply(this,args)};document.addEventListener('click',()=>{window.__crmClick=performance.now()},{capture:true})");page.on('request',track);t=time.perf_counter();await page.get_by_role('button',name='我的客户',exact=False).click();await page.wait_for_load_state('networkidle');assert len(calls)==1;measure['filterClickToRequestMs']=await page.evaluate("()=>Math.round((window.__crmFetch-window.__crmClick)*10)/10");checks.append('One immediate server request on customer scope click')
  await page.get_by_role('button',name='全部客户',exact=False).click();await page.wait_for_load_state('networkidle');await page.screenshot(path=str(OUT/'crm-customers-1366.png'))
  await page.set_viewport_size({'width':1920,'height':1080});await page.screenshot(path=str(OUT/'crm-customers-1920.png'))
  mobile=await browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);await mobile.add_cookies(await ctx.cookies());mp=await mobile.new_page();mp.on('pageerror',lambda e:errors.append(str(e)))
  await mp.goto('http://127.0.0.1:15175/m/crm/customers');await mp.locator('.m-crm-record-main').first.wait_for();await mp.route('**/api/crm/records/customers/*',delay_detail);await mp.locator('.m-crm-record-main').first.click();await mp.get_by_text('正在加载详情',exact=True).wait_for();await mp.locator('.m-crm-detail-title').wait_for();await mp.screenshot(path=str(OUT/'crm-detail-mobile.png'));assert await mp.evaluate('document.documentElement.scrollWidth<=innerWidth+2');checks.append('H5 immediate detail loading and layout')
  assert not errors,errors;checks.append('No JavaScript errors');await browser.close()
 (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,errors=errors,measurements=measure),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(checks=checks,measurements=measure),ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
