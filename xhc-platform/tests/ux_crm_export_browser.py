from pathlib import Path
from uuid import uuid4
import csv, json
from playwright.sync_api import sync_playwright,expect
from fixture_cleanup import rows,values
from cleanup_test_data import sql
from smoke import ROOT,login
def main():
    a=login('admin');checks=[]
    for name,base,width in [('PC','http://127.0.0.1:5173',1366),('H5','http://127.0.0.1:15175/m',390)]:
        jid=None
        with sync_playwright() as pw:
            b=pw.chromium.launch()
            try:
                p=b.new_page(viewport=dict(width=width,height=850))
                p.context.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies])
                p.goto(base+'/')
                p.goto(base+'/crm/customers')
                p.get_by_role('button',name='＋ 新建' if name=='H5' else '新建客户',exact=True).click()
                customer=p.get_by_role('textbox',name='CRM 记录名称',exact=True)
                customer.fill('TEMP 导航保护')
                dialogs=[]
                def cancel_back(dialog):
                    dialogs.append(dialog.type)
                    dialog.dismiss()
                p.once('dialog',cancel_back)
                p.evaluate('history.back()')
                expect(customer).to_have_value('TEMP 导航保护')
                p.wait_for_timeout(250)
                assert dialogs==['beforeunload'] and '/crm/customers' in p.url
                p.get_by_role('button',name='‹ 返回客户管理' if name=='H5' else '关闭',exact=True).click()
                p.get_by_role('button',name='确认' if name=='H5' else '确定',exact=True).click()
                search=p.get_by_role('textbox',name='搜索 CRM',exact=True)
                if name=='PC':search=p.locator('input[placeholder*="联系人"]').first
                search.fill('TEMP-only-'+uuid4().hex);search.press('Enter')
                p.get_by_role('button',name='导出',exact=True).click()
                with p.expect_response(lambda r:r.url.endswith('/api/exports') and r.request.method=='POST') as response:
                    p.get_by_role('button',name='开始导出').click()
                result=response.value.json();jid=result['id']
                assert result['id'] and response.value.status==200
                job=p.locator('.export-job').first
                with p.expect_download() as downloaded:job.get_by_role('button',name='下载').click()
                with open(downloaded.value.path(),encoding='utf-8-sig',newline='') as f: assert len(list(csv.reader(f)))==1
                checks.append(dict(surface=name,emptyAuthorizedFilterExported=True,browserBackCancelledWithInputPreserved=True))
                print('PASS',name,'export center downloaded the empty filter with headings only',flush=True)
            finally:
                b.close()
                if jid:sql('DELETE FROM business_export_job WHERE id IN ('+values([jid])+')')
    (ROOT/'docs/verification/system-ux-optimization-20261119/export-browser.json').write_text(json.dumps(checks,indent=2),'utf8')
if __name__=='__main__':main()
