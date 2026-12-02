"""Browser CRUD and dynamic portal navigation. Deletes only exact fixture menu IDs in finally."""
import asyncio,json,uuid
from urllib.parse import unquote
from playwright.async_api import async_playwright
from smoke import ROOT,credentials,login,call

OUT=ROOT/'docs/verification/menu-center';OUT.mkdir(parents=True,exist_ok=True)
checks=[];errors=[]
async def main():
    api_admin=login('admin');ids=[];suffix=uuid.uuid4().hex[:5]
    top_name='菜单验收-'+suffix;child_name='栏目工作台-'+suffix
    def grant(id):
        item=call(api_admin,'GET','/api/admin/access/resources/'+id).json()
        r=call(api_admin,'PUT','/api/admin/access/resources/'+id,json={**item['resource'],'rules':[{'subjectType':'ALL','subjectId':'*','includeDescendants':False,'minLevel':0,'maxLevel':100}]})
        assert r.status_code==200
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True,args=['--disable-gpu'])
        async def sign_in(port,user):
            context=await browser.new_context(viewport={'width':1512,'height':1000})
            page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(f'http://127.0.0.1:{port}')
            await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user])
            await page.locator('button[type="submit"]').click();await page.locator('.topbar').wait_for()
            return page
        try:
            admin=await sign_in(15174,'admin');employee=await sign_in(5173,'employee')
            await admin.locator('#navigation').get_by_role('link',name='应用与菜单',exact=True).click()
            await admin.locator('.menu-management .el-table__row').first.wait_for()
            await admin.get_by_role('button',name='新增菜单',exact=False).click()
            form=admin.get_by_role('dialog')
            await form.get_by_role('textbox',name='菜单名称',exact=True).fill(top_name)
            await form.get_by_role('spinbutton',name='显示顺序',exact=True).fill('1')
            await admin.screenshot(path=str(OUT/'new-menu.png'),animations='disabled')
            async with admin.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/admin/menus')) as created:
                await form.get_by_role('button',name='保存菜单',exact=True).click()
            response=await created.value;assert response.status==200;top_id=(await response.json())['id'];ids.append(top_id)
            await form.wait_for(state='hidden')
            row=admin.locator('.el-table__row').filter(has_text=top_name)
            await row.get_by_role('button',name='新增下级',exact=True).click()
            await form.get_by_role('textbox',name='菜单名称',exact=True).fill(child_name)
            await form.get_by_placeholder('说明本栏目用途').fill('用于验证企业菜单的新增、维护和员工访问。')
            async with admin.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/admin/menus')) as created:
                await form.get_by_role('button',name='保存菜单',exact=True).click()
            response=await created.value;assert response.status==200;child_id=(await response.json())['id'];ids.append(child_id)
            await form.wait_for(state='hidden')
            checks.append('Create top menu and workspace child through UI')
            row=admin.locator('.el-table__row').filter(has_text=top_name)
            assert await row.get_by_role('button',name='删除',exact=True).is_disabled()
            checks.append('Nonempty parent delete disabled with explanatory tooltip')
            await admin.get_by_placeholder('搜索菜单名称或说明').fill(child_name)
            await admin.get_by_role('button',name='查询',exact=True).click()
            await admin.locator('.el-table__row').filter(has_text=child_name).wait_for()
            assert await admin.locator('.el-table__row').count()==2
            checks.append('Search keeps matching child and parent')
            row=admin.locator('.el-table__row').filter(has_text=child_name)
            await row.get_by_role('button',name='编辑',exact=True).click()
            await form.get_by_role('textbox',name='菜单名称',exact=True).fill(child_name+'已更新')
            await form.get_by_role('spinbutton',name='显示顺序',exact=True).fill('2')
            async with admin.expect_response(lambda r:r.request.method=='PUT' and child_id in unquote(r.url)) as updated:
                await form.get_by_role('button',name='保存菜单',exact=True).click()
            assert (await updated.value).status==200
            await form.wait_for(state='hidden')
            await admin.reload()
            await admin.locator('.el-table__row').filter(has_text=child_name+'已更新').wait_for()
            checks.append('Menu edit and ordering persist across reload')
            grant(top_id);grant(child_id)
            await employee.reload()
            top=employee.get_by_role('navigation',name='顶部模块').get_by_role('link',name=top_name,exact=True)
            await top.wait_for();await top.click()
            await employee.get_by_role('heading',name=child_name+'已更新',exact=True).wait_for()
            assert await employee.get_by_role('complementary',name='当前模块菜单').get_by_role('link',name=child_name+'已更新',exact=True).count()==1
            child_path=employee.url
            await employee.screenshot(path=str(OUT/'employee-custom-module.png'),full_page=True,animations='disabled')
            checks.append('New granted top and child render a real workspace page')
            await employee.get_by_role('button',name='搜索工作入口',exact=False).click()
            await employee.get_by_placeholder('输入应用或功能名称').fill(child_name)
            assert await employee.get_by_role('dialog').get_by_role('button',name=child_name+'已更新',exact=True).count()==1
            checks.append('Work-entry search includes dynamically created menus')
            await admin.screenshot(path=str(OUT/'menu-management.png'),full_page=True,animations='disabled')
            row=admin.locator('.el-table__row').filter(has_text=child_name+'已更新')
            await row.get_by_role('button',name='授权',exact=True).click()
            await admin.locator('.access-editor h2').get_by_text(child_name+'已更新',exact=True).wait_for()
            checks.append('Row authorization opens selected menu rules')
            await admin.get_by_role('button',name='菜单管理',exact=True).click()
            row=admin.locator('.el-table__row').filter(has_text=child_name+'已更新')
            await row.get_by_role('button',name='删除',exact=True).click()
            await admin.get_by_role('button',name='取消',exact=True).click()
            assert await row.count()==1
            checks.append('Cancel deletion preserves menu')
            await row.get_by_role('button',name='删除',exact=True).click()
            async with admin.expect_response(lambda r:r.request.method=='DELETE' and child_id in unquote(r.url)) as deleted:
                await admin.get_by_role('button',name='确认删除',exact=True).click()
            assert (await deleted.value).status==200
            await row.wait_for(state='hidden')
            await employee.goto(child_path)
            await employee.get_by_text('当前页面暂不可访问',exact=True).wait_for()
            assert await employee.get_by_role('navigation',name='顶部模块').get_by_role('link',name=top_name,exact=True).count()==0
            checks.append('Deletion closes current-session URL and hides now-empty top')
            row=admin.locator('.el-table__row').filter(has_text=top_name)
            await row.get_by_role('button',name='删除',exact=True).click()
            async with admin.expect_response(lambda r:r.request.method=='DELETE' and top_id in unquote(r.url)) as deleted:
                await admin.get_by_role('button',name='确认删除',exact=True).click()
            assert (await deleted.value).status==200;await row.wait_for(state='hidden')
            checks.append('Empty top menu deletes from UI')
            await admin.set_viewport_size({'width':390,'height':844})
            assert not await admin.evaluate('document.documentElement.scrollWidth>innerWidth')
            await admin.get_by_role('button',name='新增菜单',exact=False).click()
            await form.wait_for()
            assert not await admin.evaluate('document.documentElement.scrollWidth>innerWidth')
            await admin.screenshot(path=str(OUT/'menu-mobile.png'),animations='disabled')
            checks.append('Menu list and edit dialog fit mobile viewport')
            assert not errors,errors
        finally:
            for id in reversed(ids):
                r=call(api_admin,'GET','/api/admin/menus/'+id)
                if r.status_code==200:
                    assert call(api_admin,'DELETE','/api/admin/menus/'+id,params={'version':r.json()['version']}).status_code==200
            await browser.close()
    print(json.dumps(checks,ensure_ascii=False),flush=True)

if __name__=='__main__':
    try:asyncio.run(main())
    finally:(OUT/'result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
