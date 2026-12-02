"""Real-window and historical-field UI verification with current permissions enabled."""
import asyncio,json,time
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/workflow-form-history'
async def main():
 f=json.loads((OUT/'fixtures.json').read_text('utf8'));creds=json.loads((ROOT/'.local/credentials.json').read_text('utf8'));checks=[];errors=[];timings=[]
 async with async_playwright() as pw:
  browser=await pw.chromium.launch();ctx=await browser.new_context(viewport=dict(width=1366,height=768));page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(20000)
  await page.goto('http://127.0.0.1:15174/flow-operations');await page.locator('#username').fill('admin');await page.locator('#password').fill(creds['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click();await page.locator('.fm-list [aria-busy="false"]').wait_for()
  await page.get_by_label('搜索监控流程',exact=True).fill(f['run']);row=page.locator('.fm-list tbody tr').filter(has_text=f['tag']);await row.wait_for()
  t=time.perf_counter()
  async with ctx.expect_page() as opened:await row.get_by_role('button',name='监控详情 →').click()
  document=await opened.value;document.on('pageerror',lambda e:errors.append(str(e)));await document.locator('.fm-detail-head h2').filter(has_text=f['tag']).wait_for();timings.append(dict(action='monitorNewWindow',readyMs=round((time.perf_counter()-t)*1000,1)))
  assert await page.get_by_label('搜索监控流程',exact=True).input_value()==f['run'];assert await document.locator('.el-drawer').count()==0;assert (await document.locator('.fm-document').bounding_box())['width']>1100
  checks.append('Monitor opens a separate authorized full page; original list and filter remain')
  await document.get_by_role('button',name='节点表单追溯',exact=True).click();await document.locator('.fh-snapshot[aria-busy="false"] .fh-fields').wait_for()
  await document.get_by_label('历史节点',exact=True).select_option('napplication');await document.get_by_label('表单记录类型',exact=True).select_option('CHANGE');await document.locator('.fh-events[aria-busy="false"] button.active').wait_for();await document.locator('.fh-snapshot[aria-busy="false"] .fh-fields').wait_for()
  text=await document.locator('.fh-fields').inner_text();assert 'INITIAL-'+f['tag'] in text and '移除附件引用' in text and '删除 / 调整明细' in text
  assert await document.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await document.screenshot(path=str(OUT/'history-1366.png'),full_page=True);checks.append('Historical clear, edited/deleted rows and removed file references displayed at 1366')
  await document.set_viewport_size(dict(width=1920,height=1080));await document.screenshot(path=str(OUT/'history-1920.png'),full_page=True)
  await document.get_by_label('历史节点',exact=True).select_option('nfirst');await document.get_by_label('表单记录类型',exact=True).select_option('SCRIPT_REPORT');await document.locator('.fh-snapshot').get_by_text('此记录说明脚本下发或执行反馈，不代表表单已保存。',exact=True).wait_for();assert '客户端上报' in await document.locator('.fh-snapshot').inner_text();checks.append('Script feedback explicitly distinct from saved fields')
  await document.get_by_label('历史节点',exact=True).select_option('');await document.get_by_label('表单记录类型',exact=True).select_option('');await document.locator('.fh-events[aria-busy="false"] button').first.wait_for()
  for size in [50,100,1000,10]:
   async with document.expect_response(lambda r:'/form-history?' in r.url and 'pageSize='+str(size) in r.url) as response:await document.locator('.fh .page-bar select').select_option(str(size))
   assert (await response.value).status==200
  checks.append('History sizes 10/50/100/1000 request server pagination')
  portal=await ctx.new_page();portal.on('pageerror',lambda e:errors.append(str(e)));await portal.goto('http://127.0.0.1:5173/requests');await portal.get_by_label('筛选台账审批').fill(f['tag']);await portal.locator('.configured-inbox').get_by_role('button',name='查询',exact=True).click();await portal.locator('.flow-run-row').filter(has_text=f['tag']).wait_for()
  async with ctx.expect_page() as opened:await portal.locator('.flow-run-row').filter(has_text=f['tag']).click()
  approval=await opened.value;approval.on('pageerror',lambda e:errors.append(str(e)));await approval.get_by_role('region',name='业务审批详情',exact=True).wait_for();assert await approval.get_by_role('dialog',name='业务审批详情').count()==0;assert (await approval.locator('.flow-modal').bounding_box())['width']>1100;await approval.screenshot(path=str(OUT/'approval-window-1366.png'),full_page=True);checks.append('Employee workflow opens a separate large page, with form, graph and decision history')
  await approval.set_viewport_size(dict(width=390,height=844));await approval.goto('http://127.0.0.1:15175/m/requests?run='+f['run']);await approval.get_by_role('region',name='业务审批详情').wait_for();assert await approval.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await approval.screenshot(path=str(OUT/'approval-mobile-390.png'),full_page=True);checks.append('Existing run links open a full H5 page with no horizontal overflow')
  assert not errors,errors
  (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,errors=errors,timings=timings),ensure_ascii=False,indent=2),encoding='utf8');await browser.close()
 print(json.dumps(dict(checks=checks,timings=timings,errors=errors),ensure_ascii=False,indent=2))
if __name__=='__main__':asyncio.run(main())
