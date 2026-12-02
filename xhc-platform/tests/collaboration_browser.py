"""Real Chromium PC/admin/H5 collaboration interactions; retains audit, cleans own business fixtures."""
import asyncio,json,uuid,os
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/os.environ.get('XHC_PORTAL_REPORT','docs/verification/collaboration');OUT.mkdir(parents=True,exist_ok=True)
CREDS=json.loads((ROOT/'.local/credentials.json').read_text(encoding='utf8'));TAG='界面验收 '+uuid.uuid4().hex[:6]
async def main():
 checks=[];errors=[];failed=[];created={};categoryId=None;screens=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch();ctx=await browser.new_context(viewport={'width':1366,'height':900},timezone_id='Asia/Shanghai');page=await ctx.new_page();page.set_default_timeout(20000)
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.on('response',lambda r:failed.append({'status':r.status,'url':r.url}) if '/api/' in r.url and r.status>=500 else None)
  async def screen(name):
   await page.wait_for_function("document.querySelectorAll('[aria-busy=true]').length===0")
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name+' overflows'
   await page.screenshot(path=str(OUT/(name+'.png')),full_page=True);screens.append(name)
  async def api(method,url,data=None):
   return await page.evaluate('''async ({method,url,data})=>{const c=await fetch('/api/auth/csrf').then(r=>r.json());const r=await fetch('/api'+url,{method,headers:{'Content-Type':'application/json',[c.headerName]:c.token,'X-XHC-Surface':'admin'},...(data?{body:JSON.stringify(data)}:{})});return {status:r.status,body:await r.json()}}''',{'method':method,'url':url,'data':data})
  try:
   await page.goto('http://127.0.0.1:15174/portals');await page.locator('#username').fill('admin');await page.locator('#password').fill(CREDS['admin']);await page.get_by_role('button',name='登录管理中心',exact=True).click()
   await page.get_by_role('heading',name='门户配置',exact=True).wait_for();await screen('admin-portals-1366')
   r=await api('POST','/admin/engine-categories/portals',{'name':TAG+' category','description':'Browser fixture','sortOrder':1});categoryId=r['body']['id'];await page.reload();await page.get_by_label('搜索分类',exact=True).fill(TAG);await page.locator('[data-category-id="'+categoryId+'"] .category-choice').click();await page.get_by_role('button',name='新建门户').click();await page.get_by_role('dialog',name='新建门户',exact=True).get_by_role('button',name='进入设计').click();await page.get_by_label('门户名称',exact=True).fill(TAG)
   await page.get_by_role('button',name='保存草稿',exact=True).click();await page.get_by_text('门户草稿已保存',exact=True).wait_for()
   response=await api('GET','/admin/portals?q='+TAG);created['portal']=response['body']['items'][0]['id'];checks.append('Portal draft created through editor')
   widget=page.locator('.portal-canvas-grid button').first;await widget.click();await page.locator('input[type=range]').fill('6');await page.locator('.portal-canvas-grid button').nth(2).drag_to(page.locator('.portal-canvas-grid button').nth(1));await screen('admin-portal-designer-1366')
   await page.get_by_role('button',name='保存草稿',exact=True).click();await page.get_by_text('门户草稿已保存',exact=True).wait_for()
   stored=await api('GET','/admin/portals/'+created['portal']);assert stored['body']['configuration']['widgets'][0]['span']==6;checks.append('Portal drag and width persist')
   await page.get_by_role('button',name='预览',exact=True).click();await page.get_by_role('button',name='移动端',exact=True).click();await screen('admin-portal-mobile-preview');await page.get_by_role('dialog',name='门户布局预览').locator('.el-dialog__headerbtn').click()
   await page.goto('http://127.0.0.1:15174/notices');await page.get_by_role('heading',name='公告资讯管理').wait_for();await page.get_by_role('button',name='分类管理',exact=True).click();catdlg=page.get_by_role('dialog',name='公告分类管理');await catdlg.get_by_placeholder('分类名称',exact=True).fill(TAG);await catdlg.get_by_role('button',name='新增分类',exact=True).click();await catdlg.get_by_text(TAG,exact=True).wait_for();await catdlg.locator('.el-dialog__headerbtn').click()
   await page.get_by_role('button',name='新建公告').click();dlg=page.get_by_role('dialog',name='新建公告',exact=True);await dlg.get_by_label('公告标题',exact=True).fill(TAG+' 公告');await dlg.get_by_role('button',name='选择公告分类').click();await dlg.get_by_placeholder('输入名称搜索').fill(TAG);await dlg.locator('.cp-results button').filter(has_text=TAG).click();await dlg.get_by_placeholder('输入内容…').fill('用于验证企业公告发布、员工阅读和审计留痕。');await dlg.get_by_label('要求员工确认阅读').check();await dlg.get_by_role('button',name='保存草稿',exact=True).click();await dlg.wait_for(state='hidden')
   row=page.locator('tbody tr').filter(has_text=TAG+' 公告');await row.wait_for();response=await api('GET','/admin/notices?q='+TAG);created['notice']=response['body']['items'][0]['id']
   await row.get_by_role('button',name='发布',exact=True).click();await page.locator('.el-message-box').get_by_role('button',name='发布',exact=True).click();await row.get_by_text('已发布',exact=True).wait_for();await screen('admin-notices-1366');checks.append('Announcement category, edit and publication through UI')
   await page.goto('http://127.0.0.1:5173/notices?notice='+created['notice']);await page.get_by_role('dialog',name=TAG+' 公告',exact=True).wait_for();await page.get_by_role('button',name='我已阅读并知悉',exact=True).click();await page.get_by_text('已确认阅读',exact=True).wait_for();await screen('employee-notice-detail-1366');await page.get_by_role('button',name='关闭',exact=True).click();checks.append('Employee notice deep link, actual read and acknowledgment')
   await page.goto('http://127.0.0.1:5173/calendar');await page.get_by_role('heading',name='我的日程',exact=True).wait_for();await page.get_by_role('button',name='新建安排').click();dlg=page.get_by_role('dialog',name='新建工作安排',exact=True);await dlg.get_by_label('安排标题',exact=True).fill(TAG+' 日程');await dlg.get_by_label('地点',exact=True).fill('研发会议室');await dlg.get_by_role('button',name='保存安排',exact=True).click();detail=page.get_by_role('dialog',name=TAG+' 日程',exact=True);await detail.wait_for();response=await api('GET','/calendar?q='+TAG);created['event']=response['body']['items'][0]['id'];await screen('employee-calendar-detail-1366');await detail.get_by_role('button',name='关闭',exact=True).click();checks.append('Calendar created and read through UI')
   for name in ['周','日','月']:
    await page.get_by_role('button',name=name,exact=True).click();await page.locator('.calendar-grid').wait_for()
   await screen('employee-calendar-1366');checks.append('Month/week/day calendar switching')
   await page.goto('http://127.0.0.1:5173/');await page.locator('.pd-grid').wait_for();await page.wait_for_function("document.querySelectorAll('.pw-list[aria-busy=true]').length===0");await screen('employee-portal-1366');await page.set_viewport_size({'width':1920,'height':1080});await screen('employee-portal-1920');await page.set_viewport_size({'width':1366,'height':900});checks.append('Published portal runtime desktop layout')
   for path,heading in [('/messages','消息中心'),('/delegations','审批委托')]:
    await page.goto('http://127.0.0.1:5173'+path);await page.get_by_role('heading',name=heading,exact=False).first.wait_for();await screen('employee-'+path[1:]+'-1366')
   await page.goto('http://127.0.0.1:5173/messages');await page.get_by_role('button',name='通知偏好',exact=True).click();await page.get_by_role('dialog',name='我的通知偏好').wait_for();await page.get_by_text('必要工作通知',exact=True).first.wait_for();await screen('employee-notification-preferences');await page.get_by_role('button',name='完成',exact=True).click();checks.append('Notifications preferences and necessary categories')
   await page.goto('http://127.0.0.1:15174/flow-operations');await page.get_by_role('heading',name='流程运营',exact=True).wait_for();await page.get_by_role('button',name='时限与督办',exact=True).click();await page.get_by_role('button',name='节点时限').click();dlg=page.get_by_role('dialog',name='配置节点时限');await dlg.get_by_role('button',name='选择流程').click();await dlg.locator('.cp-results button').first.wait_for();await dlg.locator('.cp-results button').first.click();await dlg.get_by_label('办理节点').locator('option').nth(1).wait_for(state='attached');await screen('admin-node-timer');await dlg.get_by_role('button',name='取消',exact=True).click();await page.get_by_role('button',name='操作记录',exact=True).click();await screen('admin-flow-operations-1366');checks.append('Workflow operational pages and real node options')
   await page.goto('http://127.0.0.1:15174/messages');await page.get_by_role('button',name='消息模板',exact=True).click();await page.locator('.cw-table tbody tr').first.wait_for();await page.locator('.cw-table tbody tr').first.get_by_role('button',name='编辑',exact=True).click();await page.get_by_role('dialog').filter(has_text='编辑模板').wait_for();await screen('admin-message-template');await page.get_by_role('button',name='取消',exact=True).last.click();checks.append('Notification template editor')
   await page.set_viewport_size({'width':390,'height':844})
   for path,marker in [('/','.pd-grid'),('/notices','.notice-item'),('/calendar','.calendar-grid'),('/delegations','.delegation-cards'),('/messages','.message-center')]:
    await page.goto('http://127.0.0.1:15175/m'+path);await page.locator(marker).first.wait_for();await screen('mobile-'+(path[1:] or 'portal')+'-390')
   await page.goto('http://127.0.0.1:15175/m/calendar?event='+created['event']);await page.get_by_role('dialog',name=TAG+' 日程').wait_for();await screen('mobile-calendar-detail-390');checks.append('Independent H5 pages and exact day detail at 390 px')
   assert not errors,errors;assert not failed,failed;checks.append('No JavaScript exceptions, server errors or page overflow')
  finally:
   # Cleanup the test's own objects; the immutable audit and release history remains.
   await page.goto('http://127.0.0.1:15174/portals')
   if created.get('portal'):
    r=await api('GET','/admin/portals/'+created['portal']);await api('DELETE','/admin/portals/'+created['portal']+'?version='+str(r['body']['version']))
   if created.get('notice'):
    r=await api('GET','/admin/notices/'+created['notice']);await api('POST','/admin/notices/'+created['notice']+'/withdraw',{'version':r['body']['version']})
   if created.get('event'):
    r=await api('GET','/calendar/'+created['event']);await api('POST','/calendar/'+created['event']+'/status',{'version':r['body']['version'],'status':'CANCELLED'})
   if categoryId:await api('DELETE','/admin/engine-categories/portals/'+categoryId+'?version=1')
   (OUT/'browser.json').write_text(json.dumps({'checks':checks,'errors':errors,'failedResponses':failed,'screenshots':screens},ensure_ascii=False,indent=2),encoding='utf8');await browser.close()
 print(str(len(checks))+' browser checks passed',flush=True)
asyncio.run(main())
