"""Exercise audit filters, detail/history, UI reporting and responsive layout."""
import asyncio,json
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf-8'))
OUT=ROOT/'docs/verification/audit-center'
async def main():
    OUT.mkdir(parents=True,exist_ok=True);checks=[];errors=[];reports=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True,args=['--disable-gpu'])
        async def signin(port,user):
            context=await browser.new_context(viewport={'width':1512,'height':1000});page=await context.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:reports.append(json.loads(r.post_data)) if r.url.endswith('/api/activity/events') and r.post_data else None)
            await page.goto(f'http://127.0.0.1:{port}/',wait_until='networkidle')
            await page.locator('#username').fill(user);await page.locator('#password').fill(CREDS[user]);await page.locator('button[type="submit"]').click()
            await page.locator('.topbar').wait_for();await page.wait_for_load_state('networkidle');return context,page
        try:
            context,page=await signin(15174,'admin')
            await page.locator('#navigation').get_by_role('link',name='审计中心',exact=True).click()
            await page.get_by_role('heading',name='审计中心',exact=True).wait_for();await page.wait_for_load_state('networkidle')
            assert await page.locator('.audit-panel .el-table__row').count()>0;checks.append('Audit list loads real events')
            await page.screenshot(path=str(OUT/'desktop.png'),full_page=True,animations='disabled')
            ids=await page.locator('.audit-time small').all_text_contents()
            async with page.expect_response(lambda response:'/api/admin/audit/events?' in response.url and 'page=2&' in response.url) as response_info:
                await page.locator('.audit-pagination .btn-next').click()
            await (await response_info.value).json()
            await page.wait_for_function('(oldId)=>document.querySelector(".audit-time small")?.textContent!==oldId',arg=ids[0])
            await page.wait_for_load_state('networkidle')
            assert not set(ids)&set(await page.locator('.audit-time small').all_text_contents());checks.append('Server pagination has no repeated rows')
            await page.get_by_role('tab',name='配置变更',exact=True).click();await page.wait_for_load_state('networkidle')
            await page.get_by_role('textbox',name='审计关键词',exact=True).fill('保存表单草稿')
            await page.get_by_role('button',name='查询',exact=True).click();await page.wait_for_load_state('networkidle')
            assert await page.locator('.audit-panel .el-table__row').count()>0
            assert all('保存表单草稿' in text for text in await page.locator('.audit-operation').all_text_contents());checks.append('Category and keyword filters applied')
            await page.locator('.audit-panel .el-table__row').filter(has=page.get_by_text('成功',exact=True)).first.get_by_role('button',name='查看',exact=True).click()
            await page.locator('.audit-detail-title').wait_for();await page.wait_for_load_state('networkidle')
            assert await page.get_by_role('heading',name='变更内容',exact=True).is_visible()
            assert await page.locator('.audit-after').count()>0
            assert await page.locator('.audit-detail-body .el-timeline-item').count()>=2;checks.append('Detail displays changes and request chain')
            await page.screenshot(path=str(OUT/'detail.png'),full_page=False,animations='disabled')
            await page.locator('.el-drawer__close-btn').click();await page.locator('.el-drawer').wait_for(state='hidden')
            await page.get_by_role('textbox',name='审计关键词',exact=True).fill('no-such-audit-fixture-492058')
            await page.get_by_role('button',name='查询',exact=True).click();await page.wait_for_load_state('networkidle')
            await page.get_by_text('没有符合条件的记录',exact=True).wait_for();checks.append('Empty state displayed')
            await page.get_by_role('button',name='重置',exact=True).click();await page.wait_for_load_state('networkidle')
            await page.route('**/api/admin/audit/events?*',lambda route:route.fulfill(status=503,content_type='application/json',body='{"message":"Test service unavailable"}'))
            await page.get_by_role('button',name='刷新记录',exact=True).click();await page.get_by_text('Test service unavailable',exact=True).wait_for();checks.append('Query failure is visible')
            await page.unroute('**/api/admin/audit/events?*');await page.get_by_role('button',name='刷新记录',exact=True).click();await page.wait_for_load_state('networkidle')
            for width in [768,390,320]:
                await page.set_viewport_size({'width':width,'height':900});await page.wait_for_timeout(150)
                assert not await page.evaluate('document.documentElement.scrollWidth>innerWidth'),f'Audit overflow at {width}'
                await page.screenshot(path=str(OUT/f'mobile-{width}.png'),full_page=True,animations='disabled');checks.append(f'Audit responsive {width}')
            await page.locator('.audit-panel .el-table__row').first.get_by_role('button',name='查看',exact=True).click()
            await page.locator('.audit-detail-title').wait_for();await page.wait_for_load_state('networkidle')
            assert not await page.evaluate('document.documentElement.scrollWidth>innerWidth');await page.screenshot(path=str(OUT/'detail-mobile.png'),full_page=False,animations='disabled');checks.append('Mobile detail drawer')
            employee_context,employee=await signin(5173,'employee')
            await employee.goto('http://127.0.0.1:5173/requests',wait_until='networkidle')
            await employee.get_by_role('button',name='查看历史',exact=True).first.click();await employee.locator('.el-drawer .el-timeline-item').first.wait_for();checks.append('Employee business history')
            await employee.screenshot(path=str(OUT/'employee-history.png'),full_page=False,animations='disabled')
            await employee.locator('.el-drawer__close-btn').click();await employee.locator('.el-drawer').wait_for(state='hidden')
            await employee.get_by_role('button',name='发起申请',exact=False).first.click();await employee.get_by_role('button',name='取消',exact=True).click();await employee.wait_for_load_state('networkidle')
            assert any(r['action']=='cancel' and r['page']=='requests' for r in reports);checks.append('Cancel telemetry sent without content')
            assert all(set(r)=={'page','action','control'} for r in reports);checks.append('UI telemetry excludes input values and credentials')
            await employee.route('**/api/activity/events',lambda route:route.fulfill(status=503,content_type='application/json',body='{}'))
            await employee.get_by_role('button',name='刷新',exact=True).click();await employee.locator('.activity-notice').wait_for();checks.append('Telemetry failure is visible')
            await employee.unroute('**/api/activity/events');await employee.get_by_role('button',name='重试同步',exact=True).click();await employee.locator('.activity-notice').wait_for(state='hidden');checks.append('Pending telemetry can retry')
            assert not errors,errors;checks.append('No JavaScript errors')
        finally:
            (OUT/'checks.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
            await browser.close()
    print(f'{len(checks)} audit browser checks passed',flush=True)
asyncio.run(main())
