"""Real node-template editor regression: sparse defaults, async versions, save/cancel and shared model editor."""
import argparse,asyncio,json,time,uuid
from copy import deepcopy
from pathlib import Path
from playwright.async_api import async_playwright
from category_fixtures import category_id
from smoke import ROOT,credentials,login,call
from audit import sql

OUT=ROOT/'docs/verification/node-form-editor'

async def main(port):
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 OUT.mkdir(parents=True,exist_ok=True)
 admin=login('admin');tag=uuid.uuid4().hex[:8];mid='editor_'+tag;fid='editorflow_'+tag;tid='editorview_'+tag
 def req(method,path,body=None):
  r=call(admin,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
 fields=[dict(key=k,label=label,type='text',required=k=='title',width=1,options=[]) for k,label in [('title','申请标题'),('customer','客户名称'),('memo','审核说明')]]
 schema={'titleField':'title','columns':2,'fields':fields}
 req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'节点编辑器回归 '+tag,'description':'隔离回归配置，无实际单据','schema':schema})
 req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
 # Both completely absent and sparse field options are valid published contracts.
 view=req('POST','/api/admin/form-views',{'id':tid,'name':'稀疏模板 '+tag,'modelId':mid,'modelVersion':1,'definition':{'title':'历史模板一','columns':1}})
 view=req('POST','/api/admin/form-views/'+tid+'/publish',{'version':view['version']})
 view=req('PUT','/api/admin/form-views/'+tid,{'name':view['name'],'version':view['version'],'definition':{'title':'历史模板二','columns':2,'fields':{'memo':{'label':'财务意见'}}}})
 req('POST','/api/admin/form-views/'+tid+'/publish',{'version':view['version']})
 base={'id':'nfirst','name':'业务核实','approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{f['key']:('EDIT' if f['key']=='customer' else 'READ') for f in fields},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}
 second={**deepcopy(base),'id':'nsecond','name':'财务核实','formView':{'mode':'TEMPLATE','id':tid,'version':1}}
 req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'节点编辑器回归 '+tag,'definition':{'modelId':mid,'modelVersion':1,'nodes':[base,second],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}})
 checks=[];errors=[];timings=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  page=await browser.new_page(viewport={'width':1366,'height':900});page.set_default_timeout(12000)
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.on('console',lambda m:errors.append(m.text[:300]) if m.type=='warning' and 'Unhandled error' in m.text else None)
  url=f'http://127.0.0.1:{port}'
  try:
   await page.goto(url+'/workflows');await page.locator('#username').fill('admin');await page.locator('#password').fill(credentials['admin']);await page.locator('button[type=submit]').click();await page.locator('#username').wait_for(state='hidden');await page.goto(url+'/workflows')
   await page.get_by_role('row').filter(has_text=fid).get_by_role('button',name='设计流程',exact=False).click();await page.get_by_role('button',name='表单模板',exact=True).click()
   dialog=page.get_by_role('dialog',name='节点表单工作台')
   async def open_editor():
    start=time.monotonic();await page.get_by_role('button',name='设计节点表单',exact=True).click();await dialog.get_by_label('表单标题',exact=True).wait_for();timings.append(round((time.monotonic()-start)*1000))
    assert await dialog.locator('[data-view-field]').count()==3
    await dialog.get_by_role('button',name='应用为本节点独立配置',exact=True).wait_for()
   async def cancel():await dialog.get_by_role('button',name='取消',exact=True).click();await dialog.wait_for(state='hidden')
   for _ in range(3):
    await open_editor();await dialog.get_by_label('表单标题',exact=True).fill('取消不应保存');await cancel()
   assert 'formView' not in req('GET','/api/admin/flow-designs/'+fid)['definition']['nodes'][0]
   checks.append('inherited view with no field options opens/edits/closes three times without dirtying flow')
   await open_editor();await dialog.get_by_label('表单标题',exact=True).fill('业务节点独立表单')
   await dialog.get_by_role('button',name='选择字段：客户名称',exact=True).click()
   await dialog.get_by_label('节点字段显示名称',exact=True).fill('客户全称');await dialog.get_by_role('tab',name='条件联动',exact=True).click();await dialog.get_by_role('tab',name='JS 代码块与事件',exact=True).click();await dialog.get_by_role('tab',name='交互预览',exact=True).click();await dialog.get_by_role('textbox',name='客户全称',exact=True).fill('预览客户')
   await dialog.get_by_role('tab',name='布局与字段',exact=True).click()
   await dialog.get_by_label('画布每行列数',exact=True).fill('4');await dialog.get_by_label('画布每行列数',exact=True).press('Tab')
   await dialog.get_by_role('button',name='选择字段：审核说明',exact=True).click();await dialog.get_by_role('button',name='从当前模板隐藏',exact=True).click()
   assert await dialog.locator('[data-view-field]').count()==2
   await dialog.locator('[data-palette-field=memo]').drag_to(dialog.locator('[data-view-field=title]'),target_position={'x':3,'y':25})
   assert await dialog.locator('[data-view-field]').evaluate_all('(xs)=>xs.map(x=>x.dataset.viewField)')==['memo','title','customer']
   handle=dialog.get_by_role('slider',name='调整审核说明宽度',exact=True);await handle.press('End')
   assert await handle.get_attribute('aria-valuenow')=='4'
   box=await handle.bounding_box();grid=await dialog.locator('.view-field-grid').bounding_box()
   await page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);await page.mouse.down();await page.mouse.move(box['x']+box['width']/2-(grid['width']+8)/4,box['y']+box['height']/2,steps=8);await page.mouse.up()
   assert await handle.get_attribute('aria-valuenow')=='3'
   await handle.press('ArrowLeft');assert await handle.get_attribute('aria-valuenow')=='2'
   await dialog.get_by_label('节点字段展示模式',exact=True).select_option('READ')
   await dialog.screenshot(path=str(OUT/f'node-editor-{port}.png'))
   await page.set_viewport_size({'width':1920,'height':1080});await dialog.screenshot(path=str(OUT/f'node-editor-wide-{port}.png'));await page.set_viewport_size({'width':1366,'height':900})
   await dialog.get_by_role('button',name='手机布局',exact=True).click();assert await dialog.get_by_label('画布每行列数',exact=True).input_value()=='1';await dialog.get_by_role('button',name='电脑布局',exact=True).click()
   checks.append('visual drag insertion, hide/restore, pointer and keyboard resize, mobile layout and 1366/1920 screenshots')
   await dialog.get_by_role('button',name='应用为本节点独立配置',exact=True).click();await dialog.wait_for(state='hidden')
   async with page.expect_response(lambda r:r.url.endswith('/api/admin/flow-designs/'+fid) and r.request.method=='PUT') as saved:
    await page.get_by_role('button',name='保存草稿',exact=True).click()
   assert (await saved.value).status==200
   data=req('GET','/api/admin/flow-designs/'+fid)['definition'];assert data['nodes'][0]['formView']['config']['fields']['customer']['label']=='客户全称';assert data['nodes'][1]['formView']['mode']=='TEMPLATE';assert data['nodes'][0]['formView']['config']['order']==['memo','title','customer'];assert data['nodes'][0]['formView']['config']['fields']['memo']['width']==2
   assert req('GET','/api/admin/models/'+mid)['schema']==schema
   checks.append('independent node edits and preview apply/save without changing the next node')
   await open_editor();assert await dialog.get_by_label('表单标题',exact=True).input_value()=='业务节点独立表单';await cancel()
   await page.locator('.wfd-node').nth(1).click();await open_editor()
   await page.wait_for_function("document.querySelector('.presentation-editor input[placeholder=留空沿用业务标题]')?.value==='历史模板一'")
   await dialog.get_by_role('button',name='公共模板库',exact=True).click()
   await dialog.locator('.template-item').filter(has_text='稀疏模板 '+tag).click()
   await page.wait_for_function("document.querySelector('.presentation-editor input[placeholder=留空沿用业务标题]')?.value==='历史模板二'")
   await dialog.locator('.template-history select').select_option('1')
   await page.wait_for_function("document.querySelector('.presentation-editor input[placeholder=留空沿用业务标题]')?.value==='历史模板一'")
   await dialog.locator('.template-history select').select_option('2')
   await page.wait_for_function("document.querySelector('.presentation-editor input[placeholder=留空沿用业务标题]')?.value==='历史模板二'")
   assert await dialog.locator('[data-view-field]').count()==3
   await dialog.get_by_label('表单标题',exact=True).fill('恢复后的模板草稿')
   async with page.expect_response(lambda r:r.url.endswith('/api/admin/form-views/'+tid) and r.request.method=='PUT') as saved:
    await dialog.get_by_role('button',name='保存模板草稿',exact=True).click()
   assert (await saved.value).status==200
   assert req('GET','/api/admin/form-views/'+tid)['definition']['title']=='恢复后的模板草稿'
   assert req('GET','/api/admin/form-views/'+tid+'/versions/1')['definition']['title']=='历史模板一'
   await cancel();checks.append('pinned template, sparse draft and historical versions all load/edit/save; published history retained')
   await page.goto(url+'/models');await page.get_by_role('row').filter(has_text=mid).get_by_role('button',name='进入设计',exact=True).click();await page.get_by_role('button',name='表单联动',exact=True).click();await page.get_by_label('表单标题',exact=True).fill('建模共享编辑器')
   async with page.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as saved:
    await page.get_by_role('button',name='保存草稿',exact=True).click()
   assert (await saved.value).status==200
   assert req('GET','/api/admin/models/'+mid)['schema']['presentation']['title']=='建模共享编辑器'
   checks.append('shared model presentation editor edits and persists normally')
   assert not errors,errors
  finally:
   (OUT/f'browser-{port}.json').write_text(json.dumps({'port':port,'checks':checks,'pageErrors':errors,'openMs':timings,'fixture':{'model':mid,'flow':fid,'template':tid}},ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
 print(json.dumps({'checks':checks,'pageErrors':errors,'openMs':timings},ensure_ascii=False))

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=15177);args=parser.parse_args();asyncio.run(main(args.port))
