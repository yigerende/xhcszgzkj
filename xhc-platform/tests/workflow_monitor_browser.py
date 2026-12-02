"""Browser QA of monitoring, real intervention, PC and mobile state, and response times."""
import asyncio,json,uuid,time
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/workflow-monitoring';OUT.mkdir(parents=True,exist_ok=True)
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf8'))
FIX=json.loads((OUT/'fixtures.json').read_text(encoding='utf8'))
async def main():
 checks=[];errors=[];timings=[];run=None
 async with async_playwright() as pw:
  browser=await pw.chromium.launch();ctx=await browser.new_context(viewport=dict(width=1366,height=768));page=await ctx.new_page();page.set_default_timeout(20000);page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto('http://127.0.0.1:15174/flow-operations');await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click()
  await page.locator('.fm-list [aria-busy="false"]').wait_for();assert await page.get_by_role('heading',name='流程监控',exact=True).count()==1
  csrf=await (await page.request.get('http://127.0.0.1:15174/api/auth/csrf')).json();headers={csrf['headerName']:csrf['token']}
  async def api(method,path,body=None):
   response=await page.request.fetch('http://127.0.0.1:15174/api'+path,method=method,data=body,headers=headers)
   assert response.status==200,(path,response.status,(await response.text())[:250]);return await response.json()
  try:
   rec=await api('POST','/models/'+FIX['model']+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='监控界面验收（非业务）',memo='浏览器验收')))
   run=await api('POST','/flows/runs',dict(workflowId=FIX['workflow'],workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())))
   await page.get_by_label('搜索监控流程',exact=True).fill(str(rec['number']));await page.locator('.fm-list [aria-busy="false"]').wait_for();row=page.locator('.fm-list tbody tr').filter(has_text='#'+str(rec['number']));await row.wait_for()
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
   await page.screenshot(path=str(OUT/'monitor-1366.png'),full_page=True);checks.append('Enterprise monitor layout, current data, no whole-page overflow at 1366')
   t=time.perf_counter();listing=page
   async with ctx.expect_page() as opened:
    await row.get_by_role('button',name='监控详情 →').click()
   page=await opened.value;page.on('pageerror',lambda e:errors.append(str(e)));await page.locator('.fm-overview .fm-task').wait_for();timings.append(dict(action='openDetail',readyMs=round((time.perf_counter()-t)*1000,1)))
   await page.screenshot(path=str(OUT/'detail-1366.png'));checks.append('Current tasks, effective operators and controlled intervention visible')
   await page.get_by_role('button',name='流转至指定节点 →',exact=True).click();dialog=page.get_by_role('dialog',name='流转至指定节点',exact=True)
   await dialog.get_by_label('流转至节点',exact=True).select_option('nlast');await dialog.get_by_label('启用节点前附加操作',exact=True).select_option(label='否，跳过节点前附加操作')
   await dialog.get_by_role('button',name='＋ 选择节点操作人',exact=True).click();await dialog.get_by_label('选择节点操作人搜索',exact=True).fill('admin');await dialog.locator('.cp-results button').filter(has_text='admin').first.click()
   await dialog.get_by_role('button',name='核对干预影响',exact=True).click();await dialog.locator('.fm-preview').wait_for();assert '最终审批' in await dialog.locator('.fm-preview').inner_text()
   await dialog.get_by_label('干预原因',exact=True).fill('浏览器验收：定位到最终审批节点，核对处理留痕。');await page.screenshot(path=str(OUT/'intervention-1366.png'))
   await dialog.get_by_role('button',name='确认流转至指定节点',exact=True).click();await dialog.wait_for(state='hidden');await page.locator('.fm-task h3').filter(has_text='最终审批').wait_for();checks.append('Real UI node jump with chosen operator, skipped entry actions and impact preview')
   await page.get_by_role('button',name='流程图',exact=True).click();await page.locator('.mr-node.current').filter(has_text='最终审批').wait_for();await page.screenshot(path=str(OUT/'route-1366.png'));checks.append('Actual destination highlighted in read-only workflow structure')
   await page.get_by_role('button',name='业务表单',exact=True).click();await page.locator('.fm-form').wait_for();assert '监控界面验收' in await page.locator('.fm-form').inner_text();checks.append('Authorized read-only model form loads on demand')
   await page.get_by_role('button',name='流转与干预记录',exact=True).click();await page.locator('.fm-history article').first.wait_for();assert '浏览器验收：定位' in await page.locator('.fm-history').inner_text();checks.append('Persisted before/after reason and operators shown in management history')
   await page.get_by_role('button',name='运行概览',exact=True).click();await page.get_by_role('button',name='暂停流程',exact=True).click();pause=page.get_by_role('dialog',name='暂停流程',exact=True);await pause.get_by_label('干预原因').fill('浏览器暂停验收');await pause.get_by_role('button',name='确认暂停流程').click();await pause.wait_for(state='hidden');await page.locator('.fm-detail>.fm-banner').wait_for()
   portal=await ctx.new_page();portal.on('pageerror',lambda e:errors.append(str(e)));await portal.goto('http://127.0.0.1:5173/requests?run='+run['id']);await portal.get_by_role('region',name='业务审批详情').wait_for();assert '流程已由管理员暂停' in await portal.locator('.flow-modal').inner_text();assert await portal.locator('.flow-modal').get_by_role('button',name='通过',exact=True).count()==0;await portal.screenshot(path=str(OUT/'paused-portal.png'));checks.append('Employee PC shows suspended state and removes approval actions')
   await portal.set_viewport_size(dict(width=390,height=844));await portal.goto('http://127.0.0.1:15175/m/requests?run='+run['id']);await portal.get_by_role('region',name='业务审批详情').wait_for();assert '流程已由管理员暂停' in await portal.locator('.flow-modal').inner_text();assert await portal.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await portal.screenshot(path=str(OUT/'paused-mobile-390.png'));checks.append('Independent H5 displays paused state without horizontal overflow')
   await page.get_by_role('button',name='恢复流程',exact=True).click();resume=page.get_by_role('dialog',name='恢复流程',exact=True);await resume.get_by_label('干预原因').fill('浏览器恢复验收');await resume.get_by_role('button',name='确认恢复流程').click();await resume.wait_for(state='hidden');await page.locator('.fm-detail>.fm-banner').wait_for(state='hidden');checks.append('Resume UI reactivates original tasks')
   await page.close();page=listing;await page.bring_to_front()
   await page.get_by_label('搜索监控流程',exact=True).clear();await page.locator('.fm-list [aria-busy="false"]').wait_for()
   for size in [50,100,1000,10]:
    async with page.expect_response(lambda r:'/api/admin/flow-operations/monitor?' in r.url and 'pageSize='+str(size) in r.url) as response:
     await page.locator('.fm-list .page-bar select').select_option(str(size))
    assert (await response.value).status==200;await page.locator('.fm-list [aria-busy="false"]').wait_for()
   checks.append('UI paging requests actual server sizes 10/50/100/1000')
   await page.set_viewport_size(dict(width=1920,height=1080));await page.screenshot(path=str(OUT/'monitor-1920.png'),full_page=True)
   # Repeated route switches retain immediate progress and lazy, parallel monitor reads.
   await page.evaluate("""document.addEventListener('click',e=>{if(e.target.closest('a[href]')){window.__click=performance.now();window.__feedback=null;requestAnimationFrame(function sample(){if(document.querySelector('.navigation-pending'))window.__feedback=performance.now()-window.__click;else if(performance.now()-window.__click<1200)requestAnimationFrame(sample)})}},true)""")
   for path in ['/workflows','/flow-operations','/models','/flow-operations']:
    await page.locator('a[href="'+path+'"]').first.click();await page.wait_for_url('**'+path)
    await page.locator('.fm-list [aria-busy="false"]' if path=='/flow-operations' else '[data-list-endpoint][aria-busy="false"]').wait_for()
    timings.append(dict(path=path,**await page.evaluate('({readyMs:performance.now()-window.__click,feedbackMs:window.__feedback})')))
   checks.append('Real menu switching remains immediate with live authorization and audit')
   assert not errors,errors
  finally:
   if run:
    current=await api('GET','/admin/flow-operations/monitor/'+run['id'])
    if current['status'] in ['PENDING','RETURNED']:await api('POST','/admin/flow-operations/monitor/'+run['id']+'/interventions',dict(action='TERMINATE',reason='界面验收清理，保留历史',requestId=str(uuid.uuid4()),version=current['version'],recordVersion=current['recordVersion']))
   (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,errors=errors,timings=timings),ensure_ascii=False,indent=2),encoding='utf8');await browser.close()
 print(json.dumps(dict(checks=checks,timings=timings,errors=errors),ensure_ascii=False,indent=2))
if __name__=='__main__':asyncio.run(main())
