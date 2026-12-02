"""Local browser acceptance for personnel lifecycle; retains disabled fixtures and audit."""
import asyncio
import json
import secrets
import sys
import uuid
from playwright.async_api import async_playwright, expect
from smoke import ROOT, credentials, login, call
from audit import sql

OUT = ROOT / 'docs/verification/directory'
OUT.mkdir(parents=True, exist_ok=True)
checks, errors = [], []
tag = 'UI' + uuid.uuid4().hex[:8]
fixtures = {}
sys.stdout.reconfigure(encoding='utf-8')

def check(name, value=True):
    checks.append({'name': name, 'passed': bool(value)})
    print(('PASS ' if value else 'FAIL ') + name, flush=True)
    if not value:
        raise AssertionError(name)

async def main():
    check('Browser acceptance uses isolated database', sql("SELECT current_database()||':'||inet_server_port()") == 'xhc_enterprise:15432')
    admin_api = login('admin')
    def api(method, path, body=None):
        response = call(admin_api, method, '/api/admin' + path, **({'json': body} if body is not None else {}))
        assert response.status_code == 200, f'{method} {path}: {response.status_code}'
        return response.json()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=['--disable-gpu'])
        context = await browser.new_context(viewport={'width':1440, 'height':1000})
        page = await context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        async def saved(button, path, method):
            async with page.expect_response(lambda r: r.url.endswith('/api/admin' + path) and r.request.method == method) as result:
                await page.get_by_role('button', name=button, exact=True).click()
            response = await result.value
            assert response.status == 200, f'{method} {path}: {response.status}'
            await expect(page.locator('.el-dialog:visible')).to_have_count(0)
            return await response.json()
        async def select(label, option, multiple=False):
            await page.locator('.el-select').filter(has=page.get_by_role('combobox', name=label, exact=True)).click()
            await page.get_by_role('option', name=option, exact=True).click()
            if multiple:
                await page.keyboard.press('Escape')
        async def people_row():
            return page.locator('.el-table__row').filter(has_text=fixtures['username'])
        try:
            await page.goto('http://127.0.0.1:15174/organization')
            await page.locator('#username').fill('admin')
            await page.locator('#password').fill(credentials['admin'])
            await page.locator('button[type=submit]').click()
            await expect(page.get_by_role('heading', name='组织与人员', exact=True)).to_be_visible()
            await expect(page.get_by_role('button', name='新增员工', exact=True)).to_be_visible()
            await page.goto('http://127.0.0.1:15174/permissions')
            await page.get_by_role('button', name='角色管理', exact=True).click()
            await page.get_by_role('button', name='新增角色', exact=True).click()
            await page.get_by_role('textbox', name='角色编码', exact=True).fill(tag.upper())
            await page.get_by_role('textbox', name='角色名称', exact=True).fill(tag + '测试角色')
            await page.get_by_role('textbox', name='角色说明', exact=True).fill('浏览器验收专用，非真实业务角色')
            fixtures['role'] = (await saved('保存角色', '/roles', 'POST'))['code']
            check('Create role through management dialog')
            await page.get_by_placeholder('搜索角色名称或编码').fill(tag)
            row = page.locator('.el-table__row').filter(has_text=tag)
            await row.get_by_role('button', name='编辑', exact=True).click()
            await page.get_by_role('textbox', name='角色名称', exact=True).fill(tag + '协作角色')
            await saved('保存角色', '/roles/' + fixtures['role'], 'PUT')
            await expect(row).to_contain_text(tag + '协作角色')
            check('Rename role persists after reload')
            await page.screenshot(path=str(OUT/'roles-desktop.png'), full_page=True, animations='disabled')

            await page.goto('http://127.0.0.1:15174/organization')
            await page.get_by_role('button', name='新增组织', exact=True).click()
            await page.get_by_role('textbox', name='组织名称', exact=True).fill(tag + '测试部门')
            fixtures['org'] = (await saved('保存组织', '/org', 'POST'))['id']
            check('Create department through organization tree')
            await page.get_by_role('button', name='岗位目录', exact=True).click()
            await page.get_by_role('button', name='新增岗位', exact=True).click()
            await page.get_by_role('textbox', name='岗位名称', exact=True).fill(tag + '测试岗位')
            await select('岗位所属组织', tag + '测试部门')
            fixtures['position'] = (await saved('保存岗位', '/positions', 'POST'))['id']
            check('Create position and select its owning department')

            await page.get_by_role('button', name='人员账号', exact=True).click()
            await page.get_by_role('button', name='新增员工', exact=True).click()
            fixtures['username'] = tag.lower()
            password = secrets.token_urlsafe(18)
            await page.get_by_role('textbox', name='登录账号', exact=True).fill(fixtures['username'])
            await page.get_by_role('textbox', name='员工姓名', exact=True).fill(tag + '测试员工')
            await select('员工所属组织', tag + '测试部门')
            await page.get_by_role('spinbutton', name='员工安全等级', exact=True).fill('40')
            await page.get_by_label('初始密码', exact=True).fill(password)
            await select('员工角色', tag + '协作角色', True)
            await select('员工岗位', tag + '测试岗位 · ' + tag + '测试部门', True)
            await page.screenshot(path=str(OUT/'employee-dialog.png'), animations='disabled')
            await saved('保存员工', '/users', 'POST')
            check('Create employee with organization, roles, position and clearance')
            await page.get_by_placeholder('搜索姓名、账号或组织').fill(fixtures['username'])
            row = await people_row()
            await expect(row).to_contain_text(tag + '协作角色')
            await expect(row).to_contain_text(tag + '测试岗位')
            await row.get_by_role('button', name='编辑', exact=True).click()
            await page.get_by_role('textbox', name='员工姓名', exact=True).fill(tag + '已修改员工')
            await page.get_by_role('spinbutton', name='员工安全等级', exact=True).fill('50')
            await saved('保存员工', '/users/' + fixtures['username'], 'PUT')
            await expect(row).to_contain_text(tag + '已修改员工')
            check('Edit employee details and clearance from the personnel list')

            employee_context = await browser.new_context()
            employee = await employee_context.new_page()
            await employee.goto('http://127.0.0.1:5173')
            await employee.locator('#username').fill(fixtures['username'])
            await employee.locator('#password').fill(password)
            await employee.locator('button[type=submit]').click()
            await expect(employee.locator('.topbar')).to_be_visible()
            check('Created employee can log into desktop portal')
            await row.get_by_role('button', name='重置密码', exact=True).click()
            new_password = secrets.token_urlsafe(18)
            await page.get_by_label('新密码', exact=True).fill(new_password)
            await saved('确认重置', '/users/' + fixtures['username'] + '/password', 'PUT')
            status = await employee.evaluate("async()=> (await fetch('/api/auth/me')).status")
            check('Browser password reset revokes employee existing session', status == 401)
            await employee.goto('http://127.0.0.1:5173')
            await employee.locator('#username').fill(fixtures['username'])
            await employee.locator('#password').fill(new_password)
            await employee.locator('button[type=submit]').click()
            await expect(employee.locator('.topbar')).to_be_visible()
            check('Employee can log in with the new password')

            await row.get_by_role('button', name='停用检查', exact=True).click()
            await expect(page.get_by_text('未发现未办事项，可以停用。历史业务与审计记录保留。', exact=True)).to_be_visible()
            await page.screenshot(path=str(OUT/'offboarding-check.png'), animations='disabled')
            await page.get_by_role('button', name='停用员工', exact=True).click()
            async with page.expect_response(lambda r: r.url.endswith('/state') and r.request.method=='PUT') as result:
                await page.get_by_role('button', name='确认停用', exact=True).click()
            check('Disable employee from impact check dialog', (await result.value).status == 200)
            await expect(row.get_by_role('button', name='启用', exact=True)).to_be_visible()
            check('Browser disable revokes employee existing session', await employee.evaluate("async()=> (await fetch('/api/auth/me')).status") == 401)
            await row.get_by_role('button', name='启用', exact=True).click()
            async with page.expect_response(lambda r: r.url.endswith('/state') and r.request.method=='PUT') as result:
                await page.get_by_role('button', name='确认启用', exact=True).click()
            check('Re-enable employee from personnel list', (await result.value).status == 200)
            await expect(row.get_by_role('button', name='停用检查', exact=True)).to_be_visible()
            await page.screenshot(path=str(OUT/'organization-desktop.png'), full_page=True, animations='disabled')
            await page.set_viewport_size({'width':390,'height':844})
            check('Directory fits narrow viewport', await page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            await row.get_by_role('button', name='编辑', exact=True).click()
            check('Personnel dialog fits narrow viewport', await page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            await page.screenshot(path=str(OUT/'employee-narrow.png'), full_page=True, animations='disabled')
            await page.get_by_role('button', name='取消', exact=True).click()
            await page.set_viewport_size({'width':1440,'height':1000})
            await page.get_by_role('button', name='编辑组织 ' + tag + '测试部门', exact=True).click()
            await page.locator('.el-switch').filter(has=page.get_by_role('switch', name='组织启用', exact=True)).click()
            await page.get_by_role('button', name='保存组织', exact=True).click()
            await expect(page.get_by_text('暂不能停用：0 个启用下级、1 位有效员工、1 个启用岗位', exact=True)).to_be_visible()
            check('UI explains why occupied department cannot be disabled')
            await page.get_by_role('button', name='取消', exact=True).click()
            check('No browser JavaScript errors', not errors)
        except Exception:
            await page.screenshot(path=str(OUT/'browser-failure.png'), full_page=True, animations='disabled')
            raise
        finally:
            # Retain identity/history while ensuring test accounts and grants are inactive.
            if fixtures.get('username'):
                rows = api('GET', '/users')
                u = next((r for r in rows if r['username'] == fixtures['username']), None)
                if u and u['enabled']:
                    api('PUT', '/users/' + u['username'] + '/state', {'version':u['version'],'enabled':False})
            if fixtures.get('position'):
                job = next(r for r in api('GET', '/positions') if r['id']==fixtures['position'])
                api('PUT', '/positions/' + job['id'], {**job,'enabled':False})
            if fixtures.get('org'):
                org = next(r for r in api('GET', '/org') if r['id']==fixtures['org'])
                api('PUT', '/org/' + org['id'], {**org,'enabled':False})
            if fixtures.get('role'):
                role = next(r for r in api('GET', '/roles') if r['code']==fixtures['role'])
                api('PUT', '/roles/' + role['code'], {**role,'enabled':False})
            await browser.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    finally:
        (OUT/'browser.json').write_text(json.dumps({'checks':checks,'errors':errors,'retainedDisabledFixtures':fixtures},ensure_ascii=False,indent=2),encoding='utf-8')
