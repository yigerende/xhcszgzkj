"""Create reusable browser configuration and publish a model through real admin controls."""
import asyncio,json,uuid
from playwright.async_api import async_playwright
from category_fixtures import category_id
from smoke import ROOT,credentials,login,call
from audit import sql

OUT=ROOT/'docs/verification/business-enhancement'
async def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    tag=uuid.uuid4().hex[:8];mid='ui_business_'+tag;bid='ui_browser_'+tag;a=login('admin');errors=[];checks=[]
    fields=[{'key':k,'label':label,'type':'text','required':k=='title','width':1,'options':[]} for k,label in [('title','验收主题'),('notes','验收备注')]]
    r=call(a,'POST','/api/admin/models',json={'categoryId':category_id('models'),'id':mid,'name':'UI设计验收 '+tag,'description':'界面验证，不是真实业务配置','schema':{'titleField':'title','fields':fields}});assert r.status_code==200
    async with async_playwright() as p:
        browser=await p.chromium.launch();ctx=await browser.new_context(viewport={'width':1366,'height':768});page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            await page.goto('http://127.0.0.1:15177/');await page.locator('#username').fill('admin');await page.locator('#password').fill(credentials['admin']);await page.locator('button[type=submit]').click();await page.locator('#username').wait_for(state='hidden')
            await page.goto('http://127.0.0.1:15177/browsers');await page.get_by_role('button',name='＋ 新建浏览框').click();drawer=page.locator('.el-drawer')
            def item(name):return drawer.locator('.el-form-item').filter(has=page.locator('.el-form-item__label').get_by_text(name,exact=True))
            await item('浏览框名称').get_by_role('textbox').fill('UI客户浏览框 '+tag)
            await item('唯一标识（小写字母、数字、下划线）').get_by_role('textbox').fill(bid)
            await item('数据源台账').locator('.el-select').click();await page.get_by_role('option',name='客户档案（示例）',exact=True).click()
            await item('返回名称字段').get_by_text('客户档案名称',exact=True).wait_for()
            await item('弹窗显示列（按选择顺序，最多 8 项）').locator('.el-select').click();await page.get_by_role('option',name='编码',exact=True).click();await page.keyboard.press('Escape')
            async with page.expect_response(lambda r:r.url.endswith('/api/admin/browsers') and r.request.method=='POST') as saved:
                await drawer.get_by_role('button',name='保存配置版本').click()
            response=await saved.value;assert response.status==200;config=await response.json();assert config['definition']['columns']==['title','code'];checks.append('Browser source/version/display columns saved through real controls')
            await page.screenshot(path=str(OUT/'browser-configuration-1366.png'),animations='disabled')
            await page.keyboard.press('Escape');await drawer.wait_for(state='hidden')
            await page.goto('http://127.0.0.1:15177/models');await page.locator('.el-table__row').filter(has_text=mid).get_by_role('button',name='进入设计').click()
            await page.locator('[data-field-type="browser"]').drag_to(page.locator('.studio-cell').nth(1),target_position={'x':30,'y':8})
            await page.get_by_role('textbox',name='字段标题',exact=True).fill('关联客户')
            properties=page.locator('.studio-properties')
            selector=properties.locator('.el-form-item').filter(has=page.locator('.el-form-item__label').get_by_text('自定义浏览框',exact=True)).locator('.el-select')
            await selector.click();await page.get_by_role('option',name='UI客户浏览框 '+tag+' · V1',exact=True).click()
            async with page.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as model_saved:
                await page.get_by_role('button',name='保存草稿',exact=True).click()
            response=await model_saved.value;assert response.status==200;model=await response.json()
            keys=[f['type'] for f in model['schema']['fields']];assert keys==['text','browser','text'],keys
            assert model['schema']['fields'][1]['config']['browserId']==bid
            checks.append('Browser field dragged between existing fields and bound to selected configuration')
            await page.screenshot(path=str(OUT/'browser-field-designer-1366.png'),animations='disabled')
            await page.get_by_role('button',name='台账列表',exact=True).click();await page.get_by_role('button',name='自定义列表',exact=True).click()
            await page.locator('.el-checkbox').filter(has_text='关联客户').click();assert await page.get_by_role('checkbox',name='关联客户',exact=True).is_checked()
            await page.get_by_role('button',name='保存草稿',exact=True).click()
            await page.get_by_role('button',name='发布',exact=True).click()
            async with page.expect_response(lambda r:r.url.endswith('/publish') and r.request.method=='POST') as released:
                await page.get_by_role('button',name='确认发布',exact=True).click()
            assert (await released.value).status==200;checks.append('Configured ledger columns publish with immutable form version')
            assert not errors,errors
        finally:
            await browser.close()
            (OUT/'designer-browser-results.json').write_text(json.dumps({'checks':checks,'errors':errors,'model':mid,'browser':bid},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'checks':len(checks),'errors':errors},ensure_ascii=False))

if __name__=='__main__':asyncio.run(main())
