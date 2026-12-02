"""Real three-client CRM UI acceptance, with fresh screenshots and JS error capture."""
import asyncio,json,sys,uuid
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/crm';OUT.mkdir(parents=True,exist_ok=True)
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf-8'))
async def main():
 errors=[];checks=[];prefix='CRM-UI-TEST-'+uuid.uuid4().hex[:7]
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  context=await browser.new_context(viewport={'width':1366,'height':768})
  page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto('http://127.0.0.1:5173/crm/customers')
  await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录工作空间',exact=True).click()
  await page.get_by_role('button',name='新建客户',exact=True).wait_for(timeout=20000)
  nav=page.locator('#portal-module-navigation')
  assert round((await nav.bounding_box())['width'])==190
  await page.get_by_role('button',name='收起左侧菜单',exact=True).click();assert not await nav.is_visible()
  await page.get_by_role('button',name='展开左侧菜单',exact=True).click();assert await nav.is_visible()
  checks.append('Employee sidebar exactly 190px; collapse and expand work')
  await page.get_by_role('button',name='新建客户',exact=True).click()
  await page.get_by_label('CRM 记录名称',exact=True).fill(prefix+' 浏览器客户')
  await page.locator('#crm-field-industry').select_option('电子制造');await page.locator('#crm-field-region').fill('深圳')
  await page.locator('#crm-field-contact').fill('测试联系人');await page.locator('#crm-field-phone').fill('13800000002')
  await page.get_by_role('button',name='保存记录',exact=True).click()
  await page.get_by_text('已保存',exact=True).wait_for();checks.append('PC customer creation saved to backend')
  await page.screenshot(path=str(OUT/'portal-customer-detail-1366.png'),full_page=False)
  await page.locator('.el-drawer').get_by_role('button',name='关闭',exact=True).click()
  sections=['overview','customers','contacts','leads','pool','opportunities','activities','products','quotes','samples','contracts','orders','receivables','payments','invoices','service','campaigns','partners','registrations','analytics']
  for key in sections:
   await page.goto('http://127.0.0.1:5173/crm/'+key)
   await page.locator('.crm-page-head h1').wait_for();await page.wait_for_load_state('networkidle')
   assert not await page.locator('.el-alert--error').count(),(key,await page.locator('.el-alert--error').all_text_contents())
   assert await page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'),key+' whole-page overflow'
   checks.append('PC route '+key)
   if key in ['overview','customers','opportunities']:await page.screenshot(path=str(OUT/f'portal-{key}-1366.png'))
  await page.goto('http://127.0.0.1:5173/crm/opportunities');await page.get_by_text('看板',exact=True).click();await page.locator('.crm-board').wait_for();await page.screenshot(path=str(OUT/'portal-board-1366.png'));checks.append('Opportunity board')
  await page.set_viewport_size({'width':1920,'height':1080});await page.goto('http://127.0.0.1:5173/crm/customers');await page.wait_for_load_state('networkidle');await page.screenshot(path=str(OUT/'portal-customers-1920.png'))
  await page.goto('http://127.0.0.1:5173/requests');await page.wait_for_load_state('networkidle')
  assert round((await page.locator('#portal-module-navigation').bounding_box())['width'])==190
  checks.append('Workflow sidebar shares 190px width')
  await page.goto('http://127.0.0.1:5173/');await page.wait_for_load_state('networkidle')
  assert not await page.locator('#portal-module-navigation').is_visible()
  checks.append('Work-home menu remains hidden by default')
  await page.goto('http://127.0.0.1:15174/crm');await page.get_by_text('配置工作区',exact=True).wait_for();await page.wait_for_load_state('networkidle');await page.screenshot(path=str(OUT/'admin-overview-1920.png'))
  await page.set_viewport_size({'width':1366,'height':768});await page.screenshot(path=str(OUT/'admin-overview-1366.png'))
  for title in ['配置总览','客户与公海','销售与交易','服务与营销','自动化','数据治理']:
   await page.get_by_role('navigation',name='CRM 配置分类').get_by_role('button',name=title,exact=True).click();await page.wait_for_load_state('networkidle')
   assert not await page.locator('.el-alert--error').count(),(title,await page.locator('.el-alert--error').all_text_contents())
   assert await page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2')
   checks.append('Admin category '+title)
   if title in ['客户与公海','销售与交易','数据治理']:await page.screenshot(path=str(OUT/f'admin-{title}-1366.png'))
  await page.get_by_role('navigation',name='CRM 配置分类').get_by_role('button',name='客户与公海',exact=True).click();await page.get_by_role('button',name='保存规则',exact=True).click();await page.get_by_text('配置已保存',exact=False).wait_for();checks.append('Admin versioned save')
  mobile=await browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
  await mobile.add_cookies(await context.cookies());mp=await mobile.new_page();mp.on('pageerror',lambda e:errors.append(str(e)))
  for key in ['overview','customers','opportunities','quotes','receivables','service']:
   await mp.goto('http://127.0.0.1:15175/m/crm/'+key);await mp.locator('.m-crm-title').wait_for();await mp.wait_for_load_state('networkidle')
   assert not await mp.locator('.m-crm-error').count(),(key,await mp.locator('.m-crm-error').all_text_contents())
   assert await mp.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'),key+' mobile overflow'
   checks.append('H5 route '+key)
   if key in ['overview','customers','quotes']:await mp.screenshot(path=str(OUT/f'mobile-{key}-390.png'))
  await mp.goto('http://127.0.0.1:15175/m/crm/customers');await mp.get_by_role('button',name='＋ 新建',exact=True).click();await mp.get_by_label('CRM 记录名称',exact=True).fill(prefix+' 手机客户');await mp.get_by_role('button',name='保存记录',exact=True).click();await mp.get_by_text('已保存',exact=True).wait_for();checks.append('H5 customer writes same API');await mp.screenshot(path=str(OUT/'mobile-detail-390.png'))
  assert not errors,errors
  (OUT/'browser.json').write_text(json.dumps({'checks':checks,'javascriptErrors':errors,'fixturePrefix':prefix,'devices':['PC 1366x768','PC 1920x1080','H5 emulated 390x844']},ensure_ascii=False,indent=2),encoding='utf-8')
  print('PASS browser checks:',len(checks));await browser.close()
if __name__=='__main__':asyncio.run(main())
