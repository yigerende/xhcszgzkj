"""Real browser verifies enterprise access editor and navigation revocation; restores policy in finally."""
import asyncio,json
from urllib.parse import unquote
from pathlib import Path
from playwright.async_api import async_playwright
from smoke import ROOT,credentials,login,call

OUT=ROOT/'docs/verification/access-center';OUT.mkdir(parents=True,exist_ok=True)
checks=[];errors=[]
async def main():
    api_admin=login('admin');resource='menu:workflow:tasks'
    def fetch():
        d=call(api_admin,'GET','/api/admin/access/resources/'+resource).json();return {**d['resource'],'rules':d['rules']}
    before=fetch()
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True,args=['--disable-gpu'])
        async def sign_in(port,user):
            ctx=await browser.new_context(viewport={'width':1512,'height':1000})
            page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(f'http://127.0.0.1:{port}')
            await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user])
            await page.locator('button[type="submit"]').click();await page.locator('.topbar').wait_for()
            return page
        try:
            employee=await sign_in(5173,'employee');admin=await sign_in(15174,'admin')
            await employee.get_by_role('navigation',name='顶部模块').get_by_role('link',name='流程中心',exact=True).click()
            await employee.get_by_role('complementary',name='当前模块菜单').get_by_role('link',name='我的待办',exact=True).click()
            await employee.get_by_role('heading',name='基础事项待办',exact=True).wait_for()
            checks.append('Top module selects matching left navigation and task view')
            await employee.screenshot(path=str(OUT/'portal-workflow.png'),full_page=True,animations='disabled')
            await admin.locator('#navigation').get_by_role('link',name='应用与菜单',exact=True).click()
            await admin.get_by_role('button',name='授权配置',exact=True).click()
            await admin.get_by_placeholder('搜索权限资源').fill('我的待办')
            await admin.locator('.access-tree').get_by_text('我的待办',exact=True).click()
            await admin.locator('.access-editor h2').get_by_text('我的待办',exact=True).wait_for()
            await admin.get_by_role('button',name='添加授权',exact=False).click()
            rule=admin.locator('.access-rule').last
            await rule.locator('.el-select').nth(0).click()
            for label in ['部门','分部','所有人','人力资源','角色','岗位']:
                await admin.get_by_role('option',name=label,exact=True).wait_for()
            await admin.screenshot(path=str(OUT/'six-subject-selector.png'),full_page=True,animations='disabled')
            checks.append('All six subject options rendered in selector')
            await admin.get_by_role('option',name='人力资源',exact=True).click()
            await rule.locator('.el-select').nth(1).click()
            await admin.get_by_role('option',name='平台管理员（admin）',exact=True).click()
            await admin.get_by_role('button',name='移除授权规则 1',exact=True).click()
            async with admin.expect_response(lambda r:'/api/admin/access/resources/'+resource in unquote(r.url) and r.request.method=='PUT') as saved:
                await admin.get_by_role('button',name='保存授权',exact=True).click()
            assert (await saved.value).status==200
            await admin.get_by_text('授权已保存，下次请求按新规则校验',exact=True).wait_for()
            await admin.screenshot(path=str(OUT/'menu-authorization.png'),full_page=True,animations='disabled')
            checks.append('Subject grant saved from UI and persisted')
            await employee.goto('http://127.0.0.1:5173/requests')
            await employee.get_by_role('heading',name='流程中心',exact=True).wait_for()
            assert await employee.get_by_role('complementary',name='当前模块菜单').get_by_role('link',name='我的待办',exact=True).count()==0
            assert await employee.get_by_role('navigation',name='顶部模块').get_by_role('link',name='流程中心',exact=True).count()==1
            checks.append('Revoking a child hides only that employee left-menu entry')
            await employee.goto('http://127.0.0.1:5173/requests/tasks')
            await employee.get_by_text('当前页面暂不可访问',exact=True).wait_for()
            checks.append('Direct forbidden URL rejected after revocation without re-login')
            await admin.locator('#navigation').get_by_role('link',name='角色与权限',exact=True).click()
            await admin.get_by_role('button',name='人员等级与岗位',exact=True).click()
            await admin.get_by_role('combobox',name='每页条数',exact=True).select_option('1000')
            row=admin.locator('.el-table__row').filter(has_text='体验员工')
            await row.get_by_role('button',name='调整',exact=True).click()
            await admin.get_by_role('spinbutton',name='人员安全等级',exact=True).wait_for()
            await admin.screenshot(path=str(OUT/'employee-clearance.png'),animations='disabled')
            await admin.get_by_role('button',name='取消',exact=True).click()
            await row.get_by_role('button',name='权限预览',exact=True).click()
            await admin.get_by_role('heading',name='可访问的前台导航',exact=True).wait_for()
            await admin.screenshot(path=str(OUT/'effective-preview.png'),animations='disabled')
            checks.append('Personnel clearance editor and effective-access preview render')
            await admin.locator('.el-drawer__close-btn').click()
            await admin.set_viewport_size({'width':390,'height':844})
            await admin.goto('http://127.0.0.1:15174/navigation')
            await admin.get_by_role('button',name='授权配置',exact=True).click()
            await admin.locator('.access-editor h2').wait_for();await admin.wait_for_timeout(300)
            assert not await admin.evaluate('document.documentElement.scrollWidth>innerWidth')
            await admin.screenshot(path=str(OUT/'admin-mobile.png'),full_page=True,animations='disabled')
            await employee.set_viewport_size({'width':390,'height':844})
            await employee.goto('http://127.0.0.1:5173/requests')
            await employee.get_by_role('heading',name='流程中心',exact=True).wait_for()
            assert not await employee.evaluate('document.documentElement.scrollWidth>innerWidth')
            checks.append('Both access editor and employee navigation fit mobile viewport')
            assert not errors,errors
        finally:
            current=fetch()
            restored=call(api_admin,'PUT','/api/admin/access/resources/'+resource,json={**before,'version':current['version']})
            assert restored.status_code==200,'Policy fixture restoration failed'
            await browser.close()
    print(json.dumps(checks,ensure_ascii=False),flush=True)

if __name__=='__main__':
    try:asyncio.run(main())
    finally:(OUT/'result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
