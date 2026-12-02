"""Real menu click, default tree paging and category tree browser verification."""
import asyncio,json,uuid,os
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/os.environ.get('XHC_NAV_REPORT','docs/verification/navigation-tree');OUT.mkdir(parents=True,exist_ok=True)
TAG=uuid.uuid4().hex[:6];CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf8'))
async def main():
 checks=[];errors=[];timings=[]
 async with async_playwright() as p:
  b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':1366,'height':768});page=await ctx.new_page();page.set_default_timeout(20000);page.on('pageerror',lambda e:(errors.append(str(e)),print('JS ERROR',str(e),flush=True)))
  await page.goto('http://127.0.0.1:15174/navigation');await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click()
  await page.locator('[data-menu-id="menu:crm"]').wait_for();await page.locator('.menu-management .el-loading-mask').wait_for(state='hidden')
  pager=page.locator('.branch-pager').filter(has_text='客户管理 · 7 个直属子菜单');await pager.wait_for()
  for name in ['客户资源','销售协作','交易管理','服务营销','渠道管理']:
   await page.get_by_role('button',name='展开'+name,exact=True).click()
  await page.locator('[data-menu-id="menu:crm:registrations"]').wait_for()
  assert len(await page.locator('[data-menu-id]').evaluate_all("els=>els.map(e=>e.dataset.menuId).filter(id=>id.startsWith('menu:crm:'))"))==20
  checks.append('Default CRM tree has 5 directories, 2 direct entries and all 20 pages across three levels')
  await page.locator('[data-menu-id="menu:crm"]').scroll_into_view_if_needed();await page.screenshot(path=str(OUT/'menus-expanded-1366.png'))
  await page.get_by_role('button',name='收起客户管理',exact=True).click();assert await page.locator('[data-menu-id]').evaluate_all("els=>els.every(e=>!e.dataset.menuId.startsWith('menu:crm:'))")
  await page.get_by_role('button',name='展开客户管理',exact=True).click();await page.get_by_text('销售分析',exact=True).first.wait_for();checks.append('Expand/collapse preserves loaded nested branches')
  assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
  print('Menus checked',flush=True)
  for route,kind in [('models','建模'),('workflows','流程')]:
   print('Category stage',route,flush=True)
   await page.locator('a[href="/'+route+'"]').first.click();await page.wait_for_url('**/'+route);await page.locator('.engine-category-tree').wait_for();await page.locator('[data-list-endpoint][aria-busy="false"]').wait_for()
   await page.get_by_role('button',name='新增根分类').click();editor=page.get_by_role('dialog',name='新建分类',exact=True);name='树形界面 '+kind+' '+TAG
   await editor.get_by_label('分类名称',exact=True).fill(name);await editor.get_by_role('button',name='保存分类').click();await editor.wait_for(state='hidden');await page.get_by_label('搜索分类',exact=True).fill(TAG)
   root=page.locator('.category-node').filter(has_text=name);await root.wait_for();await root.get_by_role('button',name=name+'分类操作').click();await page.get_by_role('menuitem',name='新增下级分类').click();await editor.get_by_label('分类名称',exact=True).fill(name+' 子级');await editor.get_by_role('button',name='保存分类').click();await editor.wait_for(state='hidden')
   await page.get_by_label('搜索分类',exact=True).clear();await page.locator('.category-branch[aria-busy="false"]').first.wait_for();await page.locator('.category-node').filter(has_text=name+' 子级').wait_for()
   child=page.locator('.category-node').filter(has_text=name+' 子级');await child.locator('.category-choice').click();await page.locator('[data-list-endpoint][aria-busy="false"]').wait_for();assert await child.evaluate("e=>e.classList.contains('selected')")
   await page.screenshot(path=str(OUT/(route+'-tree-1366.png')));assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
   await page.set_viewport_size({'width':1920,'height':1080});await page.screenshot(path=str(OUT/(route+'-tree-1920.png')));await page.set_viewport_size({'width':1366,'height':768})
   await child.get_by_role('button',name=name+' 子级分类操作').click();await page.get_by_role('menuitem',name='编辑 / 调整上级').click();edit=page.get_by_role('dialog',name='编辑分类',exact=True);await edit.get_by_label('分类说明').fill('浏览器验证修改说明');await edit.get_by_role('button',name='保存分类').click();await edit.wait_for(state='hidden')
   await child.get_by_role('button',name=name+' 子级分类操作').click();await page.get_by_role('menuitem',name='删除空分类',exact=True).click();await page.locator('.el-message-box').get_by_role('button',name='删除',exact=True).click();await child.wait_for(state='hidden')
   root=page.locator('.category-node').filter(has_text=name);await root.get_by_role('button',name=name+'分类操作').click();await page.get_by_role('menuitem',name='删除空分类',exact=True).click();await page.locator('.el-message-box').get_by_role('button',name='删除',exact=True).click();await root.wait_for(state='hidden')
   checks.append(kind+' category root/child creation, expansion, selection, editing, deletion and responsive layout')
  async def instrument():
   await page.evaluate("""()=>{window.__fetches=[];const f=window.fetch;window.fetch=async function(...args){const start=performance.now();const response=await f.apply(this,args);window.__fetches.push({url:String(args[0]),start,end:performance.now()});return response};document.addEventListener('click',e=>{if(e.target.closest('a')){window.__click=performance.now();window.__feedback=null;requestAnimationFrame(function tick(){if(document.querySelector('.navigation-pending'))window.__feedback=performance.now()-window.__click;else if(performance.now()-window.__click<1000)requestAnimationFrame(tick)})}},{capture:true})}""")
  print('Categories checked; measuring navigation',flush=True)
  await instrument()
  for path,title,endpoint in [('/models','建模管理','models'),('/workflows','流程引擎','flows'),('/models','建模管理','models')]:
   await page.evaluate('window.__fetches=[]')
   async with page.expect_response(lambda r:'/api/admin/lists/'+endpoint+'?' in r.url) as response:
    await page.locator('a[href="'+path+'"]').first.click();await page.wait_for_url('**'+path);route_ms=await page.evaluate('performance.now()-window.__click')
   await (await response.value).json();await page.locator('[data-list-endpoint="/admin/lists/'+endpoint+'"][aria-busy="false"]').wait_for();await page.get_by_role('heading',name=title,exact=True).wait_for();ready=await page.evaluate('performance.now()-window.__click');info=await page.evaluate('({feedbackMs:window.__feedback,fetches:window.__fetches})');timings.append(dict(surface='admin',path=path,routeMs=round(route_ms,1),readyMs=round(ready,1),**info))
  await page.goto('http://127.0.0.1:5173/crm/overview');await page.locator('.crm-page-head h1').wait_for();await instrument()
  for path,title in [('/crm/customers','客户管理'),('/crm/contacts','联系人'),('/crm/opportunities','商机管理'),('/crm/customers','客户管理'),('/crm/contacts','联系人'),('/crm/customers','客户管理')]:
   kind=path.split('/')[-1]
   group='销售协作' if kind=='opportunities' else '客户资源'
   if not await page.locator('a[href="'+path+'"]').first.is_visible():await page.get_by_role('button',name=group,exact=True).click()
   await page.evaluate('window.__fetches=[]')
   async with page.expect_response(lambda r:'/api/crm/records/'+kind+'?' in r.url) as response:
    await page.locator('a[href="'+path+'"]').first.click();await page.wait_for_url('**'+path);route_ms=await page.evaluate('performance.now()-window.__click')
   assert (await response.value).status==200;await (await response.value).json();await page.locator('.crm-table-wrap[aria-busy="false"]').wait_for();await page.get_by_role('heading',name=title,exact=True).wait_for();ready=await page.evaluate('performance.now()-window.__click');info=await page.evaluate('({feedbackMs:window.__feedback,fetches:window.__fetches})');timings.append(dict(surface='portal',path=path,routeMs=round(route_ms,1),readyMs=round(ready,1),**info))
   checks.append('Actual menu click and loaded list '+path)
  await page.screenshot(path=str(OUT/'crm-switch-1366.png'))
  # With an intentionally delayed permission response, feedback still appears immediately.
  async def delay(route):await asyncio.sleep(.8);await route.continue_()
  await page.route('**/api/auth/navigation?**',delay);await page.locator('a[href="/crm/contacts"]').first.click();await page.locator('.navigation-pending').wait_for();await page.wait_for_url('**/crm/contacts');await page.unroute('**/api/auth/navigation?**',delay);checks.append('Immediate feedback during delayed fresh authorization')
  # A later click must win even if an older authorization request returns last.
  await page.route('**/api/auth/navigation?**',delay);await page.locator('a[href="/crm/customers"]').first.click();await page.get_by_role('button',name='销售协作',exact=True).click();await page.locator('a[href="/crm/opportunities"]').first.click();await page.wait_for_url('**/crm/opportunities');await page.locator('.crm-table-wrap[aria-busy="false"]').wait_for();await page.unroute('**/api/auth/navigation?**',delay);assert not await page.locator('.navigation-pending').count();checks.append('Rapid menu clicks discard obsolete authorization and data requests')
  await page.goto('http://127.0.0.1:15175/m/crm/customers');await page.set_viewport_size({'width':390,'height':844});await page.locator('.m-crm-record-main').first.wait_for();assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await page.screenshot(path=str(OUT/'mobile-390.png'));checks.append('Shared navigation and CRM work in mobile H5')
  await page.goto('http://127.0.0.1:15175/m/applications');group=page.locator('.m-menu-group').filter(has=page.get_by_role('heading',name='客户管理',exact=True));await group.wait_for();assert await group.locator('details.m-menu-directory').count()==5;await group.locator('summary').filter(has_text='客户资源').click();await group.get_by_role('link',name='客户管理',exact=True).wait_for();await group.screenshot(path=str(OUT/'mobile-crm-groups.png'));checks.append('Mobile application menu uses five collapsible CRM categories')
  assert not errors,errors;await b.close()
 (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,errors=errors,timings=timings),ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(dict(checks=checks,timings=[{k:v for k,v in x.items() if k!='fetches'} for x in timings]),ensure_ascii=False,indent=2))
if __name__=='__main__':asyncio.run(main())
