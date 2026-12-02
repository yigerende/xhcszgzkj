"""Local-only mobile acceptance. Keeps labelled requests and their audit evidence."""
import asyncio
import json
import sys
import uuid
from pathlib import Path
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/verification/mobile'
OUT.mkdir(parents=True, exist_ok=True)
CREDS = json.loads((ROOT / '.local/credentials.json').read_text(encoding='utf-8'))
BASE = 'http://127.0.0.1:15175/m'
checks = []
created = []
sys.stdout.reconfigure(encoding='utf-8')

def check(name, value):
    checks.append({'name': name, 'passed': bool(value)})
    print(('PASS ' if value else 'FAIL ') + name, flush=True)
    if not value:
        raise AssertionError(name)

async def api(page, path, method='GET', body=None):
    return await page.evaluate('''async ({path, method, body}) => {
      const headers = {'X-XHC-Surface':'portal'};
      if (method !== 'GET') {
        const csrf = await (await fetch('/api/auth/csrf')).json();
        headers[csrf.headerName] = csrf.token;
        headers['Content-Type'] = 'application/json';
      }
      const response = await fetch('/api'+path, {method, headers, body:body===null?undefined:JSON.stringify(body)});
      return {status:response.status, data:await response.json().catch(()=>null)};
    }''', {'path':path, 'method':method, 'body':body})

async def login(page, username):
    await page.goto(BASE + '/')
    await page.locator('#username').fill(username)
    await page.locator('#password').fill(CREDS[username])
    await page.get_by_role('button', name='登录工作空间').click()
    await expect(page.locator('.m-header')).to_be_visible()
    await expect(page.locator('.m-greeting')).to_be_visible()

async def no_overflow(page, name):
    value = await page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    check(name, value)

async def main():
    errors = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True, args=['--disable-gpu'])
        employee_context = await browser.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
        employee = await employee_context.new_page()
        employee.on('pageerror', lambda error: errors.append(str(error)))
        await employee.goto(BASE + '/')
        await expect(employee.locator('#username')).to_be_visible()
        await employee.screenshot(path=str(OUT/'login.png'), full_page=True, animations='disabled')
        check('Anonymous mobile requests are denied', (await api(employee, '/workflow/requests'))['status'] == 401)
        await login(employee, 'employee')
        check('Mobile employee login', (await api(employee, '/auth/me'))['data']['username'] == 'employee')
        await employee.screenshot(path=str(OUT/'home.png'), full_page=True, animations='disabled')
        allowed = {(BASE + item['path']).replace('/m/', '/m/', 1) for item in (await api(employee, '/auth/me'))['data']['menus'] if item.get('path')}
        links = await employee.locator('.m-main a,.m-tabbar a').evaluate_all('(items)=>items.map(item=>item.href)')
        check('Mobile navigation uses server-authorized menu paths', bool(links) and all(link in allowed for link in links))
        for width in [320,390,768]:
            await employee.set_viewport_size({'width':width,'height':844})
            await no_overflow(employee, f'Home has no horizontal overflow at {width}px')
        await employee.set_viewport_size({'width':390,'height':844})
        check('Employee cannot access admin through mobile origin', (await api(employee, '/admin/org'))['status'] == 403)

        admin_context = await browser.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
        admin = await admin_context.new_page()
        admin.on('pageerror', lambda error: errors.append(str(error)))
        await login(admin, 'admin')
        prefix = 'MOBILE-' + uuid.uuid4().hex[:8]
        for approved in [True,False]:
            title = prefix + ('-通过验证' if approved else '-拒绝验证')
            await employee.goto(BASE + '/requests/new')
            await employee.get_by_placeholder('请输入申请事项').fill(title)
            await employee.get_by_placeholder('请描述申请内容与原因').fill('移动端自动验收记录，不是真实业务单据。')
            if approved:
                await employee.locator('.m-tabbar a').first.click()
                await expect(employee.get_by_text('未提交的内容不会保留，确认离开？')).to_be_visible()
                await employee.locator('.van-dialog__cancel').click()
                await expect(employee.get_by_placeholder('请输入申请事项')).to_have_value(title)
                check('Leaving a filled form asks and cancellation preserves draft', True)
                await employee.screenshot(path=str(OUT/'new-request.png'), full_page=True, animations='disabled')
            async with employee.expect_response(lambda response: response.url.endswith('/api/workflow/requests') and response.request.method=='POST') as result:
                await employee.get_by_role('button', name='提交申请', exact=True).click()
            response = await result.value
            body = await response.json()
            check('Mobile submission '+str(approved), response.status == 200)
            created.append(body['id'])
            await employee.wait_for_url(BASE+'/requests')
            await employee.get_by_placeholder('搜索申请标题或说明').fill(title)
            card = employee.locator('.m-request-card').filter(has_text=title)
            await expect(card).to_be_visible()
            tasks = (await api(admin, '/workflow/tasks'))['data']
            task = next(item for item in tasks if item['id']==body['id'])
            check('Employee cannot self-approve through mobile', (await api(employee, '/workflow/tasks/'+task['taskId']+'/complete', 'POST', {'approved':True}))['status']==403)
            await card.click()
            await expect(employee.locator('.m-timeline')).to_contain_text('提交业务申请')
            await no_overflow(employee, 'Request detail has no horizontal overflow')
            await employee.get_by_role('button', name='关闭申请详情').click()
            await admin.goto(BASE+'/requests/tasks')
            await admin.get_by_placeholder('搜索申请标题或说明').fill(title)
            await admin.locator('.m-request-card').filter(has_text=title).click()
            action = admin.get_by_role('button', name='通过申请' if approved else '拒绝申请', exact=True)
            await action.click()
            await expect(admin.locator('.van-dialog')).to_be_visible()
            if approved:
                await admin.locator('.van-dialog__cancel').click()
                check('Cancel approval leaves task pending', any(item['id']==body['id'] for item in (await api(admin, '/workflow/tasks'))['data']))
                await admin.screenshot(path=str(OUT/'approval.png'), full_page=True, animations='disabled')
                await action.click()
            async with admin.expect_response(lambda response: '/complete' in response.url and response.request.method=='POST') as result:
                await admin.locator('.van-dialog__confirm').click()
            check('Mobile approval command '+str(approved), (await result.value).status == 200)
            await expect(admin.locator('.m-detail-sheet')).not_to_be_visible()
            await employee.get_by_role('button', name='刷新', exact=True).click()
            await expect(card).to_contain_text('已通过' if approved else '已拒绝')
            await card.click()
            await expect(employee.locator('.m-timeline')).to_contain_text('通过申请审批' if approved else '拒绝申请审批')
            check('Applicant sees persisted result and audit history '+str(approved), True)
            await employee.get_by_role('button', name='关闭申请详情').click()
            events = (await api(admin, '/admin/audit/events?q='+body['id']+'&pageSize=100'))['data']['items']
            business = [item for item in events if item['stage']=='BUSINESS']
            check('Mobile business commands share authoritative portal audit '+str(approved),
                  any(item['action']=='workflow:start' and item['actor']=='employee' for item in business)
                  and any(item['action']==('workflow:approved' if approved else 'workflow:rejected') and item['actor']=='admin' for item in business)
                  and all(item['source']=='portal' and item['trust']=='server_confirmed' for item in business))
        await employee.screenshot(path=str(OUT/'requests.png'), full_page=True, animations='disabled')
        desktop = await employee_context.new_page()
        await desktop.set_viewport_size({'width':1440,'height':1000})
        await desktop.goto('http://127.0.0.1:5173/requests')
        await desktop.get_by_placeholder('搜索申请标题或说明').fill(prefix)
        await expect(desktop.locator('.el-table__body')).to_contain_text(prefix+'-通过验证')
        await expect(desktop.locator('.el-table__body')).to_contain_text(prefix+'-拒绝验证')
        check('Desktop and mobile share session and actual workflow records', True)
        await employee.goto(BASE+'/workspace/not-registered')
        await expect(employee.get_by_text('当前账号无权访问此页面')).to_be_visible()
        check('Unregistered menu path fails closed', employee.url.endswith('/m/no-access'))
        await employee.goto(BASE+'/assistant')
        await expect(employee.get_by_text('业务助手尚未接入')).to_be_visible()
        check('Agent remains honestly disconnected', True)
        events = (await api(admin, '/admin/audit/events?actor=employee&pageSize=100&source=portal'))['data']['items']
        check('Mobile interactions enter client-reported audit', any(item['trust']=='client_reported' for item in events))
        await employee.get_by_role('button', name='打开我的账号').click()
        await employee.get_by_role('button', name='退出登录', exact=True).click()
        await employee.locator('.van-dialog__confirm').click()
        await expect(employee.locator('#username')).to_be_visible()
        check('Mobile logout revokes the shared server session', (await api(desktop, '/auth/me'))['status']==401)
        check('No browser JavaScript errors', not errors)
        await browser.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    finally:
        (OUT/'result.json').write_text(json.dumps({'checks':checks,'retainedTestRequests':created},ensure_ascii=False,indent=2),encoding='utf-8')
