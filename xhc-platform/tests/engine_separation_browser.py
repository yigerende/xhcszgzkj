"""Readonly UI regression for the separated configuration workbenches."""
import json,time
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,login

OUT=ROOT/'docs/verification/engine-separation-20261116'
checks=[]
def check(name,ok,**details):
    checks.append(dict(name=name,passed=bool(ok),**details))
    (OUT/'browser-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    assert ok,name

def main():
    session=login('admin')
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        context=browser.new_context(viewport=dict(width=1440,height=960))
        context.add_cookies([dict(name=c.name,value=c.value,domain='127.0.0.1',path=c.path or '/') for c in session.cookies])
        page=context.new_page();page.set_default_timeout(20000);errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            page.goto('http://127.0.0.1:5173/requests/new')
            rd=page.get_by_role('link',name='研发项目立项审批，在新窗口申请')
            expect(rd).to_be_visible()
            check('Employee catalog includes usable R&D initiation and native categories','OA ·' not in page.locator('body').inner_text())
            with context.expect_page() as popup:
                page.get_by_role('link',name='管理后台 ↗').click()
            admin=popup.value;admin.wait_for_url('http://127.0.0.1:15174/**')
            check('Management entry opens a separate browser page',page.url.endswith('/requests/new') and admin is not page)
            admin.close()
            with context.expect_page() as popup:rd.click()
            document=popup.value;expect(document.get_by_role('textbox',name='申请项目名称',exact=True)).to_be_visible()
            check('Flow opens a complete separate document',document.url.endswith('/requests/new?flow=rd_initiation') and document.get_by_role('tab',name='流程图',exact=True).is_visible())
            document.screenshot(path=str(OUT/'rd-desktop.png'));document.close()

            page.goto('http://127.0.0.1:15174/workflows')
            search=page.get_by_role('textbox',name='搜索流程',exact=True);expect(search).to_be_visible()
            started=time.perf_counter();search.fill('rd_initiation')
            row=page.get_by_role('row').filter(has_text='研发项目立项审批')
            expect(row).to_have_count(1)
            check('Workflow name/ID search returns real filtered rows',True,elapsedMs=round((time.perf_counter()-started)*1000,1))
            page.get_by_role('button',name='流程发起绑定',exact=True).click()
            choose=page.get_by_role('combobox',name='选择来源模型',exact=True);choose.click();choose.fill('rd_project')
            page.get_by_role('option',name='研发项目 · rd_project',exact=True).click()
            expect(page.get_by_role('combobox',name='台账新建时发起流程',exact=True)).to_be_visible()
            check('Workflow workbench owns launch and default-approval bindings',page.get_by_role('combobox',name='单据默认审批流程',exact=True).is_visible())
            page.get_by_role('button',name='关闭此对话框',exact=True).click()

            page.goto('http://127.0.0.1:15174/models?model=rd_request')
            expect(page.locator('.studio-tabs')).to_be_visible()
            tabs=page.locator('.studio-tabs').inner_text()
            check('Model designer contains only model concerns','数据字段' in tabs and all(t not in tabs for t in ['台账按钮','应用视图','流程配置']))
            page.screenshot(path=str(OUT/'model-form.png'))

            page.goto('http://127.0.0.1:15174/ledgers?model=rd_project')
            expect(page.get_by_role('button',name='视图与统计',exact=True)).to_be_visible()
            page.get_by_role('button',name='视图与统计',exact=True).click()
            expect(page.get_by_role('heading',name='台账页签与视图',exact=True)).to_be_visible()
            check('Ledger workbench owns views and statistics','节点前' not in page.locator('.ledger-body').inner_text() and '台账新建时发起流程' not in page.locator('.ledger-body').inner_text())
            page.screenshot(path=str(OUT/'ledger-views.png'))

            page.set_viewport_size(dict(width=390,height=844))
            page.goto('http://127.0.0.1:15175/m/requests/new?flow=rd_initiation')
            expect(page.get_by_role('textbox',name='申请项目名称',exact=True)).to_be_visible()
            check('H5 loads the workflow-bound form and submission controls',page.get_by_role('button',name='提交审批',exact=True).is_visible())
            check('H5 has no document-level horizontal overflow',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.screenshot(path=str(OUT/'rd-mobile.png'))
            check('No uncaught page errors',not errors)
        finally:context.close();browser.close()

if __name__=='__main__':main()
