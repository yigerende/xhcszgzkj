"""Read-only local design/preview checks using the authenticated migration browser.
No business submissions or configuration saves; no source OA access.
"""
import json
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/verification/oa-workflows-20261110'
checks = []

def check(name, passed, **details):
    checks.append(dict(name=name, passed=bool(passed), **details))
    print(('PASS ' if passed else 'FAIL ') + name, flush=True)
    assert passed, name

def main():
    plan = json.loads((ROOT / '.local/oa-workflow-import-20261110/import-plan.json').read_text('utf-8'))
    definitions = {x['sourceWorkflowId']: x for x in plan['items']}
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(os.environ.get('XHC_QA_CDP', 'http://127.0.0.1:54128'),timeout=15000)
        page = browser.contexts[0].new_page()
        page.set_viewport_size(dict(width=1600, height=1000))
        errors, writes = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: writes.append(r.url) if r.method in ('POST','PUT','DELETE','PATCH') and any(s in r.url for s in ('/api/admin/models','/api/admin/flow-designs','/api/flows/runs','/records')) else None)
        try:
            page.goto('http://127.0.0.1:15174/workflows?model=oa_form_303')
            page.get_by_role('button', name='设计流程 →', exact=True).click()
            page.locator('.connection-node').first.wait_for()
            check('Migrated graph renders every node and edge', page.locator('.connection-node').count()==5 and page.locator('.connection-label').count()==7)
            page.locator('.connection-scroll').evaluate('(e)=>{e.style.maxHeight="none"}')
            page.locator('.connections-editor').screenshot(path=str(OUT/'flow-303.png'))
            page.locator('.connection-label').first.click()
            expect(page.get_by_label('出口名称')).to_be_visible()
            check('Edge selection exposes endpoint and condition configuration', page.get_by_label('起点').count()==1 and page.locator('.condition-editor').count()>0)
            page.locator('.edge-config').screenshot(path=str(OUT/'flow-edge-settings.png'))
            page.locator('.connection-node.application').click()
            page.get_by_role('button', name='字段权限', exact=True).click()
            check('Application node has its own field permissions', page.locator('.field-permission').count()==len(definitions['303']['model']['schema']['fields']))
            page.locator('.preparation summary').click()
            check('Pending association checklist is visible', page.locator('.preparation input[type=checkbox]').count()>0)
            page.goto('http://127.0.0.1:15174/workflows?model=oa_form_297')
            page.get_by_role('button', name='设计流程 →', exact=True).click()
            page.locator('.connection-node').first.wait_for()
            check('Direct archive design has only application and archive', page.locator('.connection-node').count()==2 and page.locator('.connection-label').count()==1)
            for source in ('293','192'):
                start=time.perf_counter()
                page.goto('http://127.0.0.1:15174/models?model=oa_form_'+source)
                expected=len(definitions[source]['model']['schema']['fields'])
                expect(page.locator('.studio-cell')).to_have_count(expected)
                duration=round((time.perf_counter()-start)*1000)
                check('Large form '+source+' renders all fields', True, fields=expected, localSingleSessionReadyMs=duration)
                page.locator('.studio-field-select').last.click()
                expected_key=definitions[source]['model']['schema']['fields'][-1]['key']
                expect(page.get_by_role('textbox', name='字段标识', exact=True)).to_have_value(expected_key)
                check('Last field remains selectable in large form '+source, True)
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=str(OUT/('form-'+source+'.png')))
            page.goto('http://127.0.0.1:15174/models?model=oa_form_303')
            page.get_by_role('button', name='预览', exact=True).click()
            dialog=page.get_by_role('dialog', name='员工表单预览')
            dialog.locator('.model-input-grid').wait_for()
            dialog.locator('.form-group-tabs').get_by_role('button',name='业务信息',exact=True).click()
            unbound=dialog.locator('.data-picker').filter(has_text='浏览来源待配置')
            expect(unbound.first).to_be_visible()
            check('Unbound source is explicit and disabled', unbound.count()>0 and unbound.locator('button').count()==0)
            pc_columns=dialog.locator('.model-input-grid').first.evaluate('(e)=>getComputedStyle(e).gridTemplateColumns.split(" ").length')
            dialog.screenshot(path=str(OUT/'form-preview-pc.png'))
            dialog.locator('.el-radio-button').filter(has_text='手机').click()
            expect(dialog.locator('.studio-preview-sheet')).to_have_class('studio-preview-sheet phone')
            mobile_columns=dialog.locator('.model-input-grid').first.evaluate('(e)=>getComputedStyle(e).gridTemplateColumns.split(" ").length')
            check('Mobile preview preserves configured PC column count', pc_columns==mobile_columns)
            dialog.screenshot(path=str(OUT/'form-preview-mobile.png'))
            check('No configuration or business write performed by browser checks', not writes)
            check('No Vue/runtime page errors', not errors)
        finally:
            (OUT/'browser-checks.json').write_text(json.dumps(dict(checks=checks,errors=errors,writes=writes),ensure_ascii=False,indent=2),'utf-8')
            page.close()

if __name__=='__main__':
    main()
