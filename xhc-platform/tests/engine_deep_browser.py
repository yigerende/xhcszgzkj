"""Real production pages: concurrent edits, rows, option filters, tabs and approval lifecycle."""
import asyncio,json,re,uuid
from playwright.async_api import async_playwright
from smoke import ROOT,credentials,login,call
from audit import sql,literal
OUT=ROOT/'docs/verification/engine-enhancement';checks=[];errors=[]
fixture=json.loads((ROOT/'.local/engine-deep-fixture.json').read_text(encoding='utf-8'))
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  async def sign(port,user,mobile=False):
   ctx=await browser.new_context(viewport={'width':390 if mobile else 1366,'height':844 if mobile else 768});page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));await page.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'));await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user]);await page.locator('button[type=submit]').click();await page.locator('#username').wait_for(state='hidden');return page
  try:
   for mobile in [False,True]:
    port=15178 if mobile else 15176;page=await sign(port,'employee',mobile);await page.goto(f'http://127.0.0.1:{port}'+('/m' if mobile else '')+'/records')
    if mobile:await page.get_by_label('选择业务模型').select_option(fixture['model'])
    else:await page.get_by_role('button',name=re.compile('完整引擎验收 '+fixture['tag'])).click()
    await page.get_by_role('button',name='新增记录',exact=True).click();await page.get_by_text('联动验收已就绪',exact=True).wait_for(timeout=15000)
    async def delay(route):await asyncio.sleep(.2);await route.continue_()
    await page.route('**/api/form-events/runtime',delay)
    await page.get_by_role('textbox',name='title',exact=True).fill('浏览器联动验收 '+fixture['tag'])
    await page.get_by_role('textbox',name='a',exact=True).fill('first');await page.wait_for_timeout(230)
    await page.get_by_role('textbox',name='b',exact=True).fill('second');await page.get_by_role('textbox',name='a',exact=True).fill('latest')
    await page.wait_for_function("document.querySelector('input[aria-label=a_result]')?.value==='A:latest'&&document.querySelector('input[aria-label=b_result]')?.value==='B:second'",timeout=15000);checks.append(('H5' if mobile else 'PC')+' fast edits preserve both event fields and latest value')
    await page.get_by_role('button',name='业务明细',exact=True).click();await page.get_by_role('spinbutton',name='qty',exact=True).fill('6');await page.get_by_role('spinbutton',name='price',exact=True).fill('12.5')
    await page.wait_for_function("[...document.querySelectorAll('select[aria-label=payment] option')].map(x=>x.value).join(',')===',cash'");await page.get_by_role('spinbutton',name='qty',exact=True).fill('2');await page.wait_for_function("document.querySelector('select[aria-label=payment] option[value=credit]')!==null");await page.get_by_label('payment',exact=True).select_option('credit');checks.append('conditional options restrict and restore')
    await page.get_by_role('button',name='＋ 添加明细',exact=True).click();await page.wait_for_function("document.querySelector('input[aria-label=note]')?.value==='new-row'",timeout=15000)
    await page.locator('.detail-table input[aria-label=qty]').fill('3');await page.wait_for_function("document.querySelector('input[aria-label=note]')?.value==='row:3'",timeout=15000);checks.append('new row and exact row-field lifecycle carries rowIndex')
    await page.get_by_role('button',name='＋ 添加明细',exact=True).click();await page.wait_for_function("document.querySelectorAll('input[aria-label=note]')[1]?.value==='new-row'")
    held=asyncio.Event();release=asyncio.Event()
    async def hold_row_event(route):
     body=route.request.post_data_json
     if body.get('event')=='CHANGE' and body.get('field')=='items.qty' and not held.is_set():held.set();await release.wait()
     await route.fallback()
    await page.route('**/api/form-events/runtime',hold_row_event)
    await page.locator('.detail-table input[aria-label=qty]').first.fill('4');await asyncio.wait_for(held.wait(),15)
    await page.get_by_role('button',name='移除此行',exact=True).first.click()
    assert await page.locator('.detail-table article').count()==2
    assert await page.get_by_role('button',name='移除此行',exact=True).first.is_disabled()
    release.set();await page.wait_for_function("document.querySelectorAll('.detail-table article').length===1&&document.querySelector('input[aria-label=note]')?.value==='new-row'&&document.querySelector('input[aria-label=b_result]')?.value==='removed:0:row:4'",timeout=15000)
    await page.unroute('**/api/form-events/runtime',hold_row_event);checks.append(('H5' if mobile else 'PC')+' pending row script finishes before deletion and cannot write into shifted row')
    await page.get_by_role('button',name='＋ 添加明细',exact=True).click();await page.wait_for_function("document.querySelectorAll('input[aria-label=note]')[1]?.value==='new-row'")
    await page.get_by_role('button',name='移除此行',exact=True).first.click();await page.wait_for_function("document.querySelectorAll('.detail-table article').length===1&&document.querySelector('input[aria-label=b_result]')?.value==='removed:0:new-row'",timeout=15000);checks.append('identical rows retain exact removed index in lifecycle context')
    await page.screenshot(path=str(OUT/('form-tabs-h5.png' if mobile else 'form-tabs-pc.png')),full_page=False,animations='disabled');assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
    await page.get_by_role('button',name='基本信息',exact=True).click();await page.get_by_role('textbox',name='b',exact=True).fill('immediate-save');await page.get_by_role('button',name='保存记录',exact=True).click()
    if mobile:await page.get_by_role('heading',name='业务台账',exact=True).wait_for()
    else:await page.get_by_role('dialog').wait_for(state='hidden')
    checks.append('immediate save drains pending field events')
   e=login('employee')
   def request(method,path,body=None):
    r=call(e,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(r.status_code,r.text[:150]);return r.json()
   def start():
    rec=request('POST','/api/models/'+fixture['model']+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'按钮事件 '+fixture['tag'],'qty':2,'price':3,'payment':'cash'}})
    return request('POST','/api/flows/runs',{'workflowId':fixture['flow'],'workflowVersion':1,'recordId':rec['id'],'recordVersion':rec['version'],'requestId':str(uuid.uuid4())})
   admin=await sign(15176,'admin')
   for action,label in [('APPROVE','通过审批'),('RETURN','退回修改'),('REJECT','拒绝终结')]:
    run=start();await admin.goto('http://127.0.0.1:15176/requests/tasks?run='+run['id']);await admin.get_by_role('dialog',name='业务审批详情').wait_for();await admin.get_by_text('联动验收已就绪',exact=True).wait_for(timeout=15000)
    if action!='APPROVE':await admin.get_by_label('审批意见',exact=True).fill('本机生命周期验收')
    async with admin.expect_response(lambda r:'/api/flows/runs/'+run['id']+'/decision' in r.url and r.request.method=='POST') as decision:
     await admin.get_by_role('button',name=label,exact=True).click();await admin.get_by_role('button',name='确定',exact=True).click()
    response=await decision.value;assert response.status==200,await response.text();await admin.get_by_role('dialog',name='业务审批详情').wait_for(state='hidden');checks.append(action+' actual lifecycle and business command succeeds')
    if action=='APPROVE':assert request('GET','/api/flows/runs/'+run['id'])['data']['a_result']=='approved-by-script'
    if action=='RETURN':
     employee=await sign(15176,'employee');await employee.goto('http://127.0.0.1:15176/requests?run='+run['id']);await employee.get_by_role('dialog',name='业务审批详情').wait_for();await employee.get_by_role('button',name='重新提交',exact=True).click();await employee.get_by_role('button',name='确定',exact=True).click();await employee.get_by_role('dialog',name='业务审批详情').wait_for(state='hidden');checks.append('resubmit runs own lifecycle with preauthorized completion')
     fresh=request('GET','/api/flows/runs/'+run['id']);admin_session=login('admin');view=call(admin_session,'GET','/api/flows/runs/'+run['id']).json();result=call(admin_session,'POST','/api/flows/runs/'+run['id']+'/decision',json={'version':view['version'],'recordVersion':view['recordVersion'],'taskId':view['taskId'],'decision':'REJECT','comment':'验收收尾','patch':{}});assert result.status_code==200

   for event in ['BEFORE_APPROVE','AFTER_APPROVE','BEFORE_RETURN','AFTER_RETURN','BEFORE_REJECT','AFTER_REJECT','BEFORE_RESUBMIT','AFTER_RESUBMIT']:
    assert int(sql("SELECT count(*) FROM form_extension_execution WHERE extension_id="+literal(fixture['script'])+" AND event="+literal(event)+" AND outcome='CLIENT_SUCCESS'"))>0,event
   checks.append('eight distinct approval lifecycle events report success')
   assert not errors,errors
  except Exception:
   if 'page' in locals() and not page.is_closed():
    await page.screenshot(path=str(OUT/'deep-browser-failure.png'),full_page=True)
    print(await page.evaluate("({rows:[...document.querySelectorAll('.detail-table input')].map(e=>({field:e.getAttribute('aria-label'),value:e.value})),result:document.querySelector('input[aria-label=b_result]')?.value,alerts:[...document.querySelectorAll('[role=alert]')].map(e=>e.textContent)})"))
   raise
  finally:
   (OUT/'deep-browser.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
 print(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
