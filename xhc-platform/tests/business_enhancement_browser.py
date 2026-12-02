"""Real PC/H5 browser acceptance on the isolated local production-build preview."""
import asyncio,json,uuid
from playwright.async_api import async_playwright
from smoke import ROOT,credentials,login,call
from audit import sql

OUT=ROOT/'docs/verification/business-enhancement';OUT.mkdir(parents=True,exist_ok=True)
checks=[];errors=[];run_id=None
async def main():
    global run_id
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    tag=uuid.uuid4().hex[:8]
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True)
        async def sign(port,user,mobile=False):
            ctx=await browser.new_context(viewport={'width':390 if mobile else 1366,'height':844 if mobile else 768})
            page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'))
            await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user])
            await page.locator('button[type=submit]').click()
            await page.wait_for_url(lambda u:'/login' not in str(u))
            await page.locator('#username').wait_for(state='hidden')
            return page
        async def capture(page,name):
            await page.evaluate("window.scrollTo(0,0)")
            await page.screenshot(path=str(OUT/name),full_page=False,animations='disabled')
            assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),name+' page overflow'
            checks.append(name+' no page horizontal overflow')
        async def pick(page,button,search,first=True):
            await page.get_by_role('button',name=button,exact=True).click()
            dlg=page.get_by_role('dialog').filter(has=page.get_by_role('textbox',name='浏览框搜索'))
            await dlg.get_by_role('radio').first.wait_for()
            await dlg.get_by_role('button',name='关闭数据选择器').focus();await page.keyboard.press('Shift+Tab')
            assert await page.evaluate('document.activeElement.textContent')=='确认选择'
            await dlg.get_by_role('textbox',name='浏览框搜索').fill(search)
            await dlg.get_by_role('button',name='查询',exact=True).click()
            await dlg.get_by_role('radio').first.wait_for()
            await dlg.get_by_role('radio').first.check()
            await dlg.get_by_role('button',name='确认选择').click()
        try:
            employee=await sign(15176,'employee')
            await employee.goto('http://127.0.0.1:15176/requests/new')
            await employee.get_by_label('审批流程').select_option('demo_sales_order_approval')
            await employee.get_by_role('textbox',name='订单主题',exact=True).fill('UI验收销售订单 '+tag)
            await employee.get_by_label('交付日期',exact=True).fill('2026-12-31')
            await pick(employee,'选择客户','DEMO-C001')
            await pick(employee,'选择经办人','employee')
            await pick(employee,'选择所属部门','示例')
            await employee.get_by_role('button',name='＋ 添加明细').click()
            await pick(employee,'选择产品 / 物料','DEMO-P001')
            await employee.get_by_role('spinbutton',name='数量',exact=True).fill('3')
            await employee.get_by_role('spinbutton',name='含税单价',exact=True).fill('12.35')
            assert await employee.get_by_role('spinbutton',name='单据合计',exact=True).input_value()=='37.05'
            await employee.get_by_role('textbox',name='付款约定').fill('UI 验收用，不是真实订单。')
            await employee.get_by_label('上传订单附件',exact=True).set_input_files({'name':'ui-acceptance.txt','mimeType':'text/plain','buffer':b'UI acceptance attachment only'})
            await employee.get_by_role('button',name='ui-acceptance.txt',exact=True).wait_for()
            await capture(employee,'sales-order-1366.png')
            await employee.get_by_role('button',name='暂存草稿',exact=True).click()
            await employee.locator('.start-success').wait_for()
            checks.append('PC browser references, directory, detail calculation, file upload and draft persisted')
            async with employee.expect_response(lambda r:r.url.endswith('/api/flows/runs') and r.request.method=='POST') as posted:
                await employee.get_by_role('button',name='提交审批',exact=True).click()
                await employee.locator('.el-message-box').get_by_role('button',name='确定',exact=True).click()
            result=await posted.value;assert result.status==200;run_id=(await result.json())['id']
            await employee.locator('.flow-start').wait_for(state='hidden')
            checks.append('PC direct form submission starts actual Flowable instance')
            admin=await sign(15177,'admin')
            await admin.goto('http://127.0.0.1:15176/requests/tasks?run='+run_id)
            dialog=admin.get_by_role('dialog',name='业务审批详情')
            await dialog.wait_for();await dialog.get_by_role('button',name='关闭审批详情').focus();await admin.keyboard.press('Shift+Tab');assert await admin.evaluate('document.activeElement.textContent')=='通过审批';assert await dialog.get_by_role('spinbutton',name='单据合计',exact=True).input_value()=='37.05'
            await dialog.get_by_role('textbox',name='审批意见',exact=True).fill('UI验收通过，非真实经营审批。')
            await capture(admin,'approval-1366.png')
            async with admin.expect_response(lambda r:r.url.endswith('/decision') and r.request.method=='POST') as decision:
                await dialog.get_by_role('button',name='通过审批',exact=True).click()
                await admin.locator('.el-message-box').get_by_role('button',name='确定',exact=True).click()
            assert (await decision.value).status==200
            await employee.goto('http://127.0.0.1:15176/messages')
            await employee.locator('.message-center article').first.wait_for()
            await capture(employee,'employee-messages-1366.png')
            await employee.locator('.message-center article').filter(has=employee.get_by_role('button',name='查看审批 →')).first.get_by_role('button',name='查看审批 →').click()
            await employee.get_by_role('dialog',name='业务审批详情').wait_for()
            assert '已通过' in await employee.locator('.flow-progress').inner_text()
            checks.append('Approval produces employee notification; message opens authorized completed detail')
            mobile=await sign(15178,'employee',True)
            await mobile.goto('http://127.0.0.1:15178/m/messages')
            await mobile.locator('.message-center article').first.wait_for();await capture(mobile,'mobile-messages-390.png')
            await mobile.locator('.message-center article').filter(has=mobile.get_by_role('button',name='查看审批 →')).first.get_by_role('button',name='查看审批 →').click()
            await mobile.get_by_role('dialog',name='业务审批详情').wait_for()
            assert await mobile.get_by_role('spinbutton',name='单据合计',exact=True).input_value()=='37.05'
            await capture(mobile,'mobile-approval-390.png')
            await mobile.get_by_role('button',name='关闭审批详情',exact=True).click()
            await mobile.goto('http://127.0.0.1:15178/m/requests/new')
            await mobile.get_by_label('审批流程').select_option('demo_purchase_order_approval')
            await mobile.get_by_role('button',name='选择供应商',exact=True).click()
            await mobile.get_by_role('dialog').locator('.picker-cards button').first.wait_for()
            await capture(mobile,'mobile-browser-picker-390.png')
            await mobile.get_by_role('button',name='关闭数据选择器').click()
            await mobile.get_by_role('textbox',name='采购主题',exact=True).fill('未保存切换验证')
            await mobile.get_by_role('button',name='基础事项',exact=True).click()
            await mobile.get_by_role('button',name='取消',exact=True).click()
            assert await mobile.get_by_role('textbox',name='采购主题',exact=True).input_value()=='未保存切换验证'
            checks.append('H5 changing form type protects unsaved input')
            checks.append('Independent H5 message/detail rendering and browser-selector card UI')
            await admin.goto('http://127.0.0.1:15177/messages')
            await admin.get_by_role('heading',name='消息中心管理',exact=True).wait_for()
            await admin.get_by_role('button',name='通知规则',exact=True).click()
            await capture(admin,'admin-message-rules-1366.png')
            await admin.get_by_role('button',name='发送记录',exact=True).click()
            await capture(admin,'admin-message-jobs-1366.png')
            await admin.goto('http://127.0.0.1:15177/browsers')
            await admin.locator('.el-table__row').filter(has_text='demo_customer_browser').wait_for()
            await capture(admin,'admin-browsers-1366.png')
            await admin.goto('http://127.0.0.1:15177/models')
            await admin.locator('.el-table__row').filter(has_text='demo_sales_order').get_by_role('button',name='进入设计').click()
            await admin.set_viewport_size({'width':1920,'height':1080})
            await admin.get_by_role('button',name='台账列表',exact=True).click()
            await capture(admin,'admin-list-settings-1920.png')
            await admin.get_by_role('button',name='数据权限',exact=True).click()
            await capture(admin,'admin-data-permissions-1920.png')
            checks.append('Admin browser catalogue, notifications, model list and scope configuration pages')
            assert not errors,errors
        finally:
            await browser.close()
            (OUT/'browser-results.json').write_text(json.dumps({'checks':checks,'errors':errors,'runId':run_id},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'checks':len(checks),'pageErrors':len(errors),'runId':run_id},ensure_ascii=False))

if __name__=='__main__':asyncio.run(main())
