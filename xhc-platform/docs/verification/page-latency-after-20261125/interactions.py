from pathlib import Path
import json,sys
sys.path.insert(0,str(Path.cwd()/'docs/verification/page-latency-20261125'))
from measure import login,BASE,context
from playwright.sync_api import sync_playwright
s=login('admin');results=[]
with sync_playwright() as w:
 b=w.chromium.launch()
 c=context(b,s);p=c.new_page();p.goto(BASE['后台']+'/navigation')
 row=p.locator('.menu-tree-table tbody tr').filter(has=p.locator('button[aria-label^="收起"]')).first
 toggle=row.locator('button[aria-label^="收起"]');label=toggle.get_attribute('aria-label');toggle.click()
 p.get_by_role('button',name='展开'+label[2:],exact=True).click()
 p.get_by_role('button',name=label,exact=True).wait_for()
 results.append('菜单目录展开及收起')
 p.locator('.menu-row-actions').first.get_by_role('button',name='编辑',exact=True).click()
 p.get_by_role('dialog').get_by_role('textbox',name='菜单名称').wait_for()
 p.get_by_role('dialog').get_by_role('button',name='取消').click()
 results.append('打开并取消菜单编辑')
 p.locator('button.menu-drag-handle:enabled').first.click();p.get_by_role('dialog').wait_for();p.keyboard.press('Escape')
 results.append('打开菜单移动位置选择')
 p.goto(BASE['后台']+'/audit');p.locator('.el-table__body tbody tr').first.wait_for()
 with p.expect_response(lambda r:'/api/admin/audit/options' in r.url and r.status==200):
  p.locator('.audit-filters label').filter(has_text='所属组织').locator('.el-select__wrapper').click()
 p.get_by_role('option').first.click()
 p.get_by_role('button',name='查询',exact=True).click();p.locator('.audit-panel').wait_for()
 results.append('审计组织下拉及条件查询');c.close()
 c=context(b,s,True);p=c.new_page();p.goto(BASE['H5']+'/modules/crm');p.get_by_text('我的经营概览',exact=True).first.wait_for()
 for name in ('全部功能','发起流程','我的记录'):
  opts=p.locator('.desk-dock').get_by_role('button',name=name,exact=True)
  opts.first.click()
  if name=='全部功能':
   p.get_by_role('dialog',name='本应用全部功能').wait_for();p.get_by_role('button',name='关闭全部功能').click()
  else:
   p.wait_for_url('**view='+('start' if name=='发起流程' else 'records'));p.locator(".desk-dock [aria-current=page]").filter(has_text=name).wait_for()
  results.append('移动工作台'+name)
 b.close()
Path('docs/verification/page-latency-after-20261125/interactions.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf8')
print(results)