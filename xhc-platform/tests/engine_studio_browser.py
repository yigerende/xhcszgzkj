"""Actual enterprise admin/PC/H5 rendering and actions on production builds."""
import asyncio,json,re
from playwright.async_api import async_playwright
from smoke import ROOT,credentials
OUT=ROOT/'docs/verification/engine-enhancement'
checks=[];errors=[]
async def main():
 fixture=json.loads((ROOT/'.local/engine-action-fixture.json').read_text(encoding='utf-8'));mapping=json.loads((ROOT/'.local/engine-mapping-fixture.json').read_text(encoding='utf-8'))
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  async def sign(port,user,mobile=False,width=1366):
   ctx=await browser.new_context(viewport={'width':390 if mobile else width,'height':844 if mobile else 768 if width==1366 else 1080});page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
   page.on('console',lambda m:errors.append(m.text[:500]) if m.type=='error' and re.search(r'TypeError|ReferenceError|SyntaxError',m.text) else None)
   await page.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'));await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user]);await page.locator('button[type=submit]').click();await page.locator('#username').wait_for(state='hidden');return page
  try:
   admin=await sign(15177,'admin');await admin.goto('http://127.0.0.1:15177/models');await admin.get_by_role('row').filter(has_text='业务动作验收 '+fixture['tag']).get_by_role('button',name='进入设计').click();await admin.get_by_role('button',name='业务按钮',exact=True).click();await admin.get_by_role('row').filter(has_text='set 动作验收').get_by_role('button',name='配置',exact=True).click();await admin.get_by_label('动作名称',exact=True).wait_for();assert await admin.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await admin.screenshot(path=str(OUT/'action-studio-1366.png'),animations='disabled');checks.append('admin action configuration rendered at 1366')
   await admin.get_by_role('button',name='关闭',exact=True).click();await admin.goto('http://127.0.0.1:15177/integrations');await admin.get_by_role('tab',name='可靠执行任务',exact=True).click();await admin.get_by_text('发起员工',exact=True).wait_for();await admin.screenshot(path=str(OUT/'connector-jobs-1366.png'),animations='disabled');checks.append('connector jobs and reconciliation visible')
   await admin.goto('http://127.0.0.1:15177/workflows');await admin.get_by_role('row').filter(has_text='节点动作顺序 '+fixture['tag']).get_by_role('button',name='设计',exact=False).click();await admin.get_by_role('button',name='节点动作',exact=True).click();await admin.get_by_text('进入节点之前',exact=True).wait_for();await admin.screenshot(path=str(OUT/'node-hooks-1366.png'),animations='disabled');checks.append('node hooks configured before/after independently')
   wide=await sign(15177,'admin',width=1920);await wide.goto('http://127.0.0.1:15177/models');await wide.get_by_role('row').filter(has_text='业务动作验收 '+fixture['tag']).get_by_role('button',name='进入设计').click();await wide.get_by_role('button',name='业务按钮',exact=True).click();await wide.get_by_text('更新当前单据',exact=True).first.wait_for();await wide.screenshot(path=str(OUT/'action-studio-1920.png'),animations='disabled');checks.append('admin at 1920')
   for mobile in [False,True]:
    page=await sign(15178 if mobile else 15176,'employee',mobile);base='http://127.0.0.1:'+('15178/m' if mobile else '15176');await page.goto(base+'/records')
    if mobile:await page.get_by_label('选择业务模型').select_option(fixture['model'])
    else:await page.get_by_role('button',name=re.compile('业务动作验收 '+fixture['tag'])).click()
    row=page.locator('.m-record-card' if mobile else '.el-table__row').filter(has_text='动作验收 '+fixture['tag']).filter(has=page.get_by_role('button',name='编辑',exact=True)).first
    await row.get_by_role('button',name='查看',exact=True).click();await page.get_by_role('button',name='set 动作验收',exact=True).click()
    await page.get_by_role('button',name='确定' if not mobile else '确认',exact=True).last.click()
    await page.wait_for_function("document.querySelector('input[aria-label=memo]')?.value==='updated'");checks.append(('H5' if mobile else 'PC')+' business button executes and reloads record')
    async with page.expect_popup() as popup:await page.get_by_role('button',name='打印表单',exact=True).click()
    printable=await popup.value;await printable.get_by_role('button',name='打印 / 保存 PDF').wait_for();assert 'updated' in await printable.locator('body').inner_text();await printable.screenshot(path=str(OUT/('print-h5.png' if mobile else 'print-pc.png')),animations='disabled');await printable.close();checks.append('authorized print view generated')
    await page.screenshot(path=str(OUT/('business-buttons-h5.png' if mobile else 'business-buttons-pc.png')),animations='disabled');assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
    # Hold a real refresh response, close the detail, then release it. Late data must not reopen the panel.
    held=asyncio.Event();release=asyncio.Event();finished=asyncio.Event()
    async def delayed_history(route):
     held.set();await release.wait()
     try:await route.continue_()
     finally:finished.set()
    await page.route('**/api/models/*/records/*/history',delayed_history)
    await page.get_by_role('button',name='set 动作验收',exact=True).click();await page.get_by_role('button',name='确定' if not mobile else '确认',exact=True).last.click();await asyncio.wait_for(held.wait(),15)
    if mobile:await page.get_by_role('button',name='‹ 返回台账',exact=True).click()
    else:await page.get_by_role('button',name='关闭',exact=True).click()
    async with page.expect_response(lambda r:r.url.endswith('/history')) as late:release.set()
    await (await late.value).finished();await finished.wait();await page.unroute('**/api/models/*/records/*/history',delayed_history)
    await page.wait_for_timeout(300)
    assert await page.get_by_role('button',name='新增记录',exact=True).is_visible()
    assert not await page.get_by_role('textbox',name='memo',exact=True).is_visible()
    checks.append(('H5' if mobile else 'PC')+' closed detail stays closed when late refresh completes')
    if mobile:await page.get_by_label('选择业务模型').select_option(mapping['target'])
    else:await page.get_by_role('button',name=re.compile('带出验收 '+mapping['target'])).click()
    await page.get_by_role('button',name='新增记录',exact=True).click();await page.get_by_role('textbox',name='title',exact=True).fill('浏览器带出验收')
    await page.get_by_role('button',name='选择ref',exact=True).click()
    if mobile:await page.get_by_role('button',name=re.compile('选择此物料')).click()
    else:await page.get_by_role('radio',name='选择 选择此物料',exact=True).check()
    await page.get_by_role('button',name='确认选择',exact=True).click();await page.wait_for_function("document.querySelector('input[aria-label=price]')?.value==='12.5'");assert await page.get_by_role('textbox',name='code',exact=True).input_value()=='SRC-'+mapping['tag'];checks.append(('H5' if mobile else 'PC')+' selector maps actual permitted source fields')
    await page.screenshot(path=str(OUT/('mapping-h5.png' if mobile else 'mapping-pc.png')),animations='disabled');await page.get_by_role('button',name='保存记录',exact=True).click()
    if mobile:await page.get_by_role('heading',name='业务台账',exact=True).wait_for()
    else:await page.get_by_role('dialog').wait_for(state='hidden')
   assert not errors,errors
  finally:
   (OUT/'studio-browser.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
 print(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
