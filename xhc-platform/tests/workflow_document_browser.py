"""Real PC/H5 document and directory UI regression; no business submissions.

Uses the isolated agent-browser session through CDP. Only the multiple-picker
interaction fixture intercepts its own fake endpoint; production APIs stay live.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/verification/workflow-document'
DIRECTORY = '/portals/7a50940b-8e7d-4e33-9ea8-2401406a06b3'
checks = []


def check(name, condition):
    checks.append(dict(name=name, passed=bool(condition)))
    print(('PASS ' if condition else 'FAIL ') + name, flush=True)
    assert condition, name


def fits(page):
    return page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def shot(page, name):
    page.bring_to_front()
    page.screenshot(path=str(OUT / name))


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp('http://127.0.0.1:23261')
        context = browser.contexts[0]
        page = context.new_page()
        page.set_viewport_size(dict(width=1440, height=960))
        page.goto('http://127.0.0.1:5173/requests/new')
        page.wait_for_selector('a[href="/requests/new?flow=rd_initiation"]')
        with page.expect_popup() as opened:
            page.locator('a[href="/requests/new?flow=rd_initiation"]').click()
        doc = opened.value
        doc.set_viewport_size(dict(width=1440, height=960))
        doc.wait_for_selector('.model-input-grid')
        check('Application opens full document in a new tab without portal shell', doc.locator('.workflow-document').count() == 1 and doc.locator('.topbar,.ep-module-nav').count() == 0)
        title = doc.get_by_placeholder('请输入申请项目名称')
        title.fill('仅界面验证，不保存')
        request_urls = []
        doc.on('request', lambda r: request_urls.append((r.method, r.url)))
        doc.get_by_role('tab', name='流程图', exact=True).click()
        doc.wait_for_selector('.route-terminal')
        check('Route tab displays actual application and archive nodes', doc.locator('.route-terminal').count() == 2)
        shot(doc, 'route-desktop.png')
        doc.get_by_role('tab', name='审批记录', exact=True).click()
        expect(doc.locator('.wd-empty')).to_contain_text('申请提交后')
        doc.get_by_role('tab', name='流程表单', exact=True).click()
        check('Tab switching keeps form input and never submits business', title.input_value() == '仅界面验证，不保存' and not any(m == 'POST' and ('/records' in u or '/runs' in u) for m, u in request_urls))
        doc.evaluate("void document.querySelector('#app').__vue_app__.config.globalProperties.$router.push('/requests/new')")
        doc.locator('.el-message-box').wait_for()
        doc.locator('.el-message-box').get_by_role('button', name='取消', exact=True).click()
        check('Unsaved form navigation requires confirmation and cancel preserves values', 'flow=rd_initiation' in doc.url and title.input_value() == '仅界面验证，不保存')
        for width, height in [(1366, 768), (1440, 960), (1920, 1080)]:
            doc.set_viewport_size(dict(width=width, height=height))
            check('PC document has no outer overflow ' + str(width), fits(doc))
        doc.set_viewport_size(dict(width=1440, height=960))
        title.fill('')
        shot(doc, 'application-desktop.png')
        doc.get_by_role('button', name='选择关联 CRM 客户', exact=True).click()
        first = doc.locator('.picker-body tbody tr').first
        first.wait_for()
        first.locator('td').nth(1).click()
        check('Clicking customer row text selects radio', first.locator('input').is_checked())
        first.click()
        check('Repeated single row click stays selected', first.locator('input').is_checked())
        first.locator('input').focus()
        first.locator('input').press('Space')
        check('Keyboard on radio does not double toggle', first.locator('input').is_checked())
        doc.locator('.picker-dialog footer').get_by_role('button', name='取消', exact=True).click()
        check('Cancelling selection leaves form unchanged', doc.locator('.data-picker').nth(1).locator('.selected-chip').count() == 0)
        doc.get_by_role('button', name='选择关联 CRM 客户', exact=True).click()
        first = doc.locator('.picker-body tbody tr').first
        first.wait_for()
        first.focus()
        first.press('Space')
        check('Space on focused row selects record', first.locator('input').is_checked())
        shot(doc, 'picker-desktop.png')
        doc.locator('.picker-dialog footer').get_by_role('button', name='确认选择', exact=True).click()
        check('Confirm writes selected reference into form', doc.locator('.data-picker').nth(1).locator('.selected-chip').count() == 1)
        doc.get_by_role('button', name='清空关联 CRM 客户', exact=True).click()
        doc.get_by_role('button', name='选择研发管理负责人', exact=True).click()
        first = doc.locator('.picker-body tbody tr').first
        first.wait_for()
        first.locator('td').nth(1).click()
        check('Personnel uses the same whole-row selection', first.locator('input').is_checked())
        doc.locator('.picker-dialog footer').get_by_role('button', name='取消', exact=True).click()
        # Mount the real shared picker using an isolated, explicitly fake browser endpoint.
        def picker_data(route):
            from urllib.parse import urlparse, parse_qs
            params = parse_qs(urlparse(route.request.url).query)
            number, size = int(params.get('page', ['1'])[0]), int(params.get('pageSize', ['10'])[0])
            rows = [dict(id='ui-' + str(i), label='隔离选择项 ' + str(i), values={}) for i in range(23)]
            q = params.get('q', [''])[0]
            if q:
                rows = [r for r in rows if q in r['label']]
            route.fulfill(json=dict(items=rows[(number - 1) * size:number * size], total=len(rows), page=number, pageSize=size, columns=[]))
        doc.route('**/api/browsers/ui_only_fixture/records?*', picker_data)
        doc.evaluate('''async () => {
          const resources=performance.getEntriesByType('resource').map(r=>r.name);
          const vue=await import(resources.find(u=>u.includes('/deps/vue.js?')));
          const Picker=(await import(resources.find(u=>u.includes('/DataPicker.vue')&&!u.includes('&vue')))).default;
          const host=document.createElement('div');host.id='picker-verification-harness';document.body.append(host);
          window.__pickerValue=vue.ref([]);
          window.__pickerApp=vue.createApp({render:()=>vue.h(Picker,{field:{key:'multiple_fixture',label:'多选验收',type:'browser',config:{browserId:'ui_only_fixture',version:1,multiple:true}},modelValue:window.__pickerValue.value,'onUpdate:modelValue':v=>window.__pickerValue.value=v})});
          window.__pickerApp.mount(host);
        }''')
        doc.get_by_role('button', name='选择多选验收', exact=True).click()
        first = doc.locator('.picker-body tbody tr').first
        first.wait_for()
        first.locator('td').nth(1).click()
        check('Multiple picker row click selects', first.locator('input').is_checked())
        first.locator('input').focus()
        first.locator('input').press('Space')
        check('Multiple checkbox Space toggles exactly once', not first.locator('input').is_checked())
        first.focus()
        first.press('Enter')
        check('Multiple row Enter selects', first.locator('input').is_checked())
        doc.locator('.picker-paging').get_by_role('button', name='下一页', exact=True).click()
        expect(doc.locator('.picker-body tbody tr').first).to_contain_text('隔离选择项 10')
        doc.locator('.picker-body tbody tr').first.click()
        doc.locator('.picker-dialog footer').get_by_role('button', name='确认选择', exact=True).click()
        check('Multiple selections persist across server pages', doc.evaluate('window.__pickerValue.value.map(x=>x.id).join(",")') == 'ui-0,ui-10')
        doc.evaluate('window.__pickerApp.unmount();document.querySelector("#picker-verification-harness").remove()')
        doc.unroute('**/api/browsers/ui_only_fixture/records?*', picker_data)
        # The directory is a configured directory page, without home-portal decoration.
        page.goto('http://127.0.0.1:5173' + DIRECTORY)
        page.wait_for_selector('.pdirectory-table tbody tr')
        check('Directory directly shows organization, search and people without portal banner', page.locator('.portal-directory').count() == 1 and page.locator('.workplace-welcome,.portal-entry-bar').count() == 0)
        page.get_by_role('textbox', name='搜索通讯录').fill('平台管理员')
        page.locator('.portal-directory form button').click()
        expect(page.locator('.pdirectory-table tbody tr')).to_have_count(1)
        check('Directory search uses live people data', '平台管理员' in page.locator('.pdirectory-table').inner_text())
        page.get_by_role('textbox', name='搜索通讯录').fill('')
        page.locator('.portal-directory form button').click()
        expect(page.locator('.pdirectory-table tbody tr')).to_have_count(10)
        shot(page, 'directory-desktop.png')
        # Select an actual existing own run read-only. Never approve or change it.
        own = page.evaluate('''async()=>{const r=await fetch('/api/flows/inbox?mode=mine&pageSize=10',{headers:{'X-XHC-Surface':'portal'}});return await r.json()}''')
        run = own['items'][0]
        page.goto('http://127.0.0.1:5173/requests?run=' + run['id'])
        page.wait_for_selector('.workflow-document')
        page.get_by_role('tab', name='审批记录', exact=True).click()
        shot(page, 'history-desktop.png')
        page.get_by_role('tab', name='流程状态', exact=True).click()
        page.wait_for_selector('.status-table tbody tr')
        check('Live status lists actual people in full document', page.locator('.status-table tbody tr').count() > 0 and page.locator('.topbar,.ep-module-nav').count() == 0)
        shot(page, 'status-desktop.png')
        # Independent H5 shell and the same model column arrangement.
        mobile = context.new_page()
        mobile.set_viewport_size(dict(width=390, height=844))
        mobile.goto('http://127.0.0.1:15175/m/requests/new?flow=rd_initiation')
        mobile.wait_for_selector('.model-input-grid')
        check('H5 document hides employee header', mobile.locator('.m-header').count() == 0 and mobile.locator('.workflow-document').count() == 1)
        for width in [320, 360, 390, 414]:
            mobile.set_viewport_size(dict(width=width, height=844))
            check('H5 document only scrolls within form ' + str(width), fits(mobile))
        mobile.set_viewport_size(dict(width=390, height=844))
        shot(mobile, 'application-mobile.png')
        mobile.get_by_role('button', name='选择关联 CRM 客户', exact=True).click()
        mobile.locator('.picker-cards button').first.wait_for()
        mobile.locator('.picker-cards button').first.click()
        check('H5 taps entire choice card', mobile.locator('.picker-cards button.chosen').count() == 1 and fits(mobile))
        shot(mobile, 'picker-mobile.png')
        mobile.locator('.picker-chosen button').first.click()
        check('H5 selected chip can remove a single choice', mobile.locator('.picker-cards button.chosen').count() == 0)
        mobile.locator('.picker-dialog footer').get_by_role('button', name='取消', exact=True).click()
        mobile.get_by_role('tab', name='流程图', exact=True).click()
        mobile.wait_for_selector('.route-terminal')
        check('H5 route tab does not overflow viewport', fits(mobile))
        shot(mobile, 'route-mobile.png')
        mobile.goto('http://127.0.0.1:15175/m/requests?run=' + run['id'])
        mobile.wait_for_selector('.workflow-document')
        mobile.get_by_role('tab', name='流程状态', exact=True).click()
        mobile.wait_for_selector('.status-table tbody tr')
        check('H5 status table scrolls internally', fits(mobile))
        shot(mobile, 'status-mobile.png')
        mobile.goto('http://127.0.0.1:15175/m' + DIRECTORY)
        mobile.wait_for_selector('.portal-directory')
        check('H5 directory remains a directory without portal banner', mobile.locator('.workplace-welcome,.portal-entry-bar').count() == 0 and fits(mobile))
        check('H5 functional page has compact title with same-row refresh', mobile.locator('.workplace-overline').count() == 0 and abs(mobile.locator('.workplace-heading h1').bounding_box()['y'] - mobile.locator('.workplace-refresh').bounding_box()['y']) < 10)
        shot(mobile, 'directory-mobile.png')
        mobile.close()
        doc.close()
        page.close()


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        main()
    finally:
        (OUT / 'browser-checks.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), 'utf-8')
