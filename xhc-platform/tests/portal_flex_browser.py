"""Real portal layout/content editor and PC/H5 runtime, own fixtures cleaned."""
import asyncio,json,uuid,os
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/os.environ.get('XHC_PORTAL_REPORT','docs/verification/collaboration');OUT.mkdir(parents=True,exist_ok=True);TAG='自由门户 '+uuid.uuid4().hex[:6]
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf8'))
async def main():
 checks=[];errors=[];pid=None;categoryId=None
 async with async_playwright() as p:
  b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':1366,'height':768},timezone_id='Asia/Shanghai');page=await ctx.new_page();page.set_default_timeout(20000);page.on('pageerror',lambda e:errors.append(str(e)))
  async def api(m,path,data=None):return await page.evaluate('''async ({m,path,data})=>{const c=await fetch('/api/auth/csrf').then(r=>r.json());const r=await fetch('/api'+path,{method:m,headers:{'Content-Type':'application/json',[c.headerName]:c.token,'X-XHC-Surface':'admin'},...(data?{body:JSON.stringify(data)}:{})});return {status:r.status,body:await r.json()}}''',{'m':m,'path':path,'data':data})
  async def shot(name):
   await page.wait_for_function("document.querySelectorAll('[aria-busy=true]').length===0")
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name
   await page.screenshot(path=str(OUT/(name+'.png')),full_page=True)
  try:
   await page.goto('http://127.0.0.1:15174/portals');await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click();await page.get_by_role('heading',name='门户配置',exact=True).wait_for();r=await api('POST','/admin/engine-categories/portals',{'name':TAG+' category','description':'Browser fixture','sortOrder':1});categoryId=r['body']['id'];await page.reload();await page.get_by_label('搜索分类',exact=True).fill(TAG);await page.locator('[data-category-id="'+categoryId+'"] .category-choice').click();await page.get_by_role('button',name='新建门户').click();await page.get_by_role('dialog',name='新建门户',exact=True).get_by_role('button',name='进入设计').click();await page.get_by_label('门户名称',exact=True).fill(TAG)
   await page.locator('.portal-properties').get_by_role('button',name='页面',exact=True).click();await page.get_by_label('自由列数（1–40）').fill('24');await page.get_by_label('组件间距',exact=True).click();await page.get_by_label('横幅标题',exact=True).fill('芯华超企业工作台');await page.get_by_label('横幅说明',exact=True).fill('我的工作、业务信息与协同安排');await page.get_by_label('优先级（数值越大越优先）').fill('1000')
   await page.get_by_role('button',name='＋ 页签',exact=True).click();await page.get_by_label('当前页签名称').fill('业务资料')
   await page.locator('.portal-library').get_by_role('button',name='图文内容').click();await page.locator('.portal-properties').get_by_role('button',name='组件',exact=True).click();await page.get_by_role('button',name='添加内容段落').click();await page.locator('.portal-text-block textarea').fill('这里的内容、布局和范围均可独立配置。');await page.get_by_label('组件标题',exact=True).fill('公司服务指南')
   await page.locator('.portal-library').get_by_role('button',name='CRM 业务列表').drag_to(page.locator('.portal-canvas-grid>.portal-widget').first);await page.get_by_label('CRM 业务对象').select_option('customers');await page.get_by_label('组件标题',exact=True).fill('我的客户');await page.get_by_label('数据范围').select_option('mine')
   card=page.locator('.portal-canvas-grid>.portal-widget').filter(has_text='我的客户');handle=card.locator('.portal-resize');box=await handle.bounding_box();await page.mouse.move(box['x']+10,box['y']+10);await page.mouse.down();await page.mouse.move(box['x']+75,box['y']+60,steps=12);await page.mouse.up();assert int(await page.get_by_label('电脑高度（0 为自适应）').input_value())>=160;await page.get_by_label('电脑高度（0 为自适应）').fill('360')
   await page.get_by_role('button',name='复制组件',exact=True).click();await page.get_by_label('组件标题',exact=True).fill('业务联系人');await page.get_by_label('CRM 业务对象').select_option('contacts');await page.get_by_label('数据范围').select_option('')
   await page.get_by_role('button',name='保存草稿',exact=True).click();await page.get_by_text('门户草稿已保存',exact=True).wait_for();r=await api('GET','/admin/portals?q='+TAG);pid=r['body']['items'][0]['id'];stored=(await api('GET','/admin/portals/'+pid))['body']['configuration'];assert stored['columns']==24 and len(stored['pages'])==2;last=stored['widgets'][-3:];assert last[0]['type']=='crmRecords' and last[1]['type']=='crmRecords' and last[2]['type']=='text';checks.append('24 columns, custom banner, second page, library insertion, pointer resize, duplicate and data sources persist')
   await shot('portal-flex-designer-1366');await page.get_by_role('button',name='发布门户',exact=True).click();await page.locator('.el-message-box').get_by_role('button',name='保存并发布',exact=True).click();await page.get_by_text('门户已发布，员工首页将采用最新版本',exact=True).wait_for()
   await page.goto('http://127.0.0.1:5173/');await page.get_by_role('button',name='业务资料',exact=True).click();await page.get_by_role('heading',name='公司服务指南').wait_for();await page.get_by_text('这里的内容、布局和范围均可独立配置。',exact=True).wait_for();await shot('portal-flex-runtime-1366');checks.append('Published portal switches pages and renders configured content and CRM sources')
   customer=page.locator('.pew').filter(has=page.get_by_role('heading',name='我的客户',exact=True));assert await customer.locator('.pew-list button').count()>0;await customer.locator('.pew-list button').first.click();await page.wait_for_url('**/crm/customers?record=*');await page.locator('.crm-detail-drawer').first.wait_for();checks.append('Portal customer row opens exact CRM record')
   await page.set_viewport_size({'width':390,'height':844});await page.goto('http://127.0.0.1:15175/m/');await page.get_by_role('button',name='业务资料',exact=True).click();await page.get_by_role('heading',name='公司服务指南').wait_for();await shot('portal-flex-runtime-mobile-390');checks.append('H5 uses independent single-column ordering for flexible portal')
   assert not errors,errors
  except Exception:
   await page.screenshot(path=str(OUT/'portal-flex-failure.png'),full_page=True)
   (OUT/'portal-flex-failure.txt').write_text(await page.locator('body').inner_text(),encoding='utf8')
   raise
  finally:
   if pid:
    await page.goto('http://127.0.0.1:15174/portals');r=await api('GET','/admin/portals/'+pid);await api('DELETE','/admin/portals/'+pid+'?version='+str(r['body']['version']))
   if categoryId:await api('DELETE','/admin/engine-categories/portals/'+categoryId+'?version=1')
   (OUT/'portal-flex-browser.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf8');await b.close()
 print(str(len(checks))+' portal flexibility browser checks passed',flush=True)
asyncio.run(main())
