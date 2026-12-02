"""Production-build UI acceptance: generic linkage config, graph drag/drop, PC/H5 and mocked location."""
import argparse,asyncio,json,uuid
from playwright.async_api import async_playwright,expect
from category_fixtures import category_id
from smoke import ROOT,credentials,login,call
from audit import sql
OUT=ROOT/'docs/verification/routing-linkage'
async def main(admin_port,portal_port,mobile_port):
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 OUT.mkdir(parents=True,exist_ok=True);a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];checks=[];errors=[]
 def req(method,path,body=None,session=a):
  r=call(session,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
 def grant(id):
  path='/api/admin/access/resources/'+id;x=req('GET',path);req('PUT',path,{**x['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False),dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
 def field(key,label,t='text'):return dict(key=key,label=label,type=t,width=1,required=key=='title',options=[])
 def model(id,schema):
  req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=id,name='页面联动验收 '+id,description='界面验收配置，非真实业务',schema=schema))
  return req('GET','/api/admin/models/'+id)
 source='uisrc_'+tag;mid='uitarget_'+tag;fid='uiflow_'+tag;visual='uigraph_'+tag
 model(source,dict(titleField='title',fields=[field('title','物料名称'),field('sku','物料编号'),field('price','参考单价','money'),field('note','供货说明'),field('docs','资料附件','attachment')]))
 req('POST','/api/admin/models/'+source+'/publish',dict(version=1))
 for op in ['read','create','edit','delete']:grant('model:'+source+':'+op)
 uploaded=call(e,'POST','/api/files',files={'file':('spec-'+tag+'.txt',b'UI data-link fixture','text/plain')});assert uploaded.status_code==200;attachment=uploaded.json()
 for sku,price in [('A',12.5),('B',29.8)]:req('POST','/api/models/'+source+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='测试物料 '+sku,sku=sku,price=price,note='型号 '+sku+' 的供货说明',docs=[attachment])),e)
 schema=dict(titleField='title',columns=2,fields=[field('title','业务主题'),field('code','物料编号'),field('amount','参考金额','money'),field('memo','带出说明'),field('files','技术附件','attachment'),field('place','现场位置','location')])
 model(mid,schema)
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  async def sign(port,user,mobile=False):
   ctx=await browser.new_context(viewport=dict(width=390 if mobile else 1366,height=844 if mobile else 900),permissions=['geolocation'],geolocation=dict(latitude=22.543096,longitude=114.057865,accuracy=15))
   page=await ctx.new_page();page.set_default_timeout(15000);page.on('pageerror',lambda x:errors.append(str(x)))
   await page.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'))
   await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user]);await page.locator('button[type=submit]').click();await page.locator('#username').wait_for(state='hidden');return page
  async def capture(page,name):
   await page.screenshot(path=str(OUT/name),animations='disabled');assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name+' overflow'
  try:
   admin=await sign(admin_port,'admin');base=f'http://127.0.0.1:{admin_port}'
   await admin.goto(base+'/models');await admin.get_by_role('row').filter(has_text=mid).get_by_role('button',name='进入设计',exact=True).click();await admin.get_by_role('button',name='表单联动',exact=True).click();await admin.get_by_role('tab',name='数据联动',exact=True).click();await admin.get_by_role('button',name='＋ 新增联动',exact=True).click()
   async def pick(label,value):
    await admin.get_by_role('combobox',name=label,exact=True).click();await admin.get_by_role('option',name=value,exact=True).click()
   await admin.get_by_label('数据联动名称',exact=True).fill('按物料编号带出价格、说明和附件');await pick('数据联动触发字段','物料编号 · code');await admin.get_by_role('tab',name='来源匹配 / 带出赋值',exact=True).click();await pick('联动来源台账','页面联动验收 '+source)
   await pick('来源匹配字段 0','物料编号 · sku');await pick('当前匹配字段 0','物料编号 · code')
   for i,(source_key,target_key) in enumerate([('price','amount'),('note','memo'),('docs','files')]):
    await admin.get_by_role('button',name='＋ 添加带出字段',exact=True).click();await pick('带出来源字段 '+str(i),{'price':'参考单价 · money','note':'供货说明 · text','docs':'资料附件 · attachment'}[source_key]);await pick('带出目标字段 '+str(i),{'amount':'参考金额 · money','memo':'带出说明 · text','files':'技术附件 · attachment'}[target_key])
   await capture(admin,'data-link-config-1366.png')
   async with admin.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as saved:await admin.get_by_role('button',name='保存草稿',exact=True).click()
   assert (await saved.value).status==200
   m=req('GET','/api/admin/models/'+mid);link=m['schema']['presentation']['dataLinks'][0];assert link['trigger']=='code' and len(link['mappings'])==3 and link['source']['modelId']==source
   req('POST','/api/admin/models/'+mid+'/publish',dict(version=m['version']))
   for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op)
   checks.append('generic UI rule selects arbitrary trigger, source model, match fields and three mapped targets including attachment')
   def node(id,name):return dict(id=id,name=name,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={f['key']:'READ' for f in schema['fields']},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
   definition=dict(modelId=mid,modelVersion=1,nodes=[node('nreview','业务审核')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
   for id in [fid,visual]:req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=id,name='流程页面验收 '+id,definition=definition))
   req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=1));grant('flow:'+fid+':start')
   await admin.goto(base+'/workflows');await admin.get_by_role('row').filter(has_text=visual).get_by_role('button',name='设计流程',exact=False).click()
   root=admin.locator('[data-route-container=root][data-route-index="0"]')
   await root.get_by_role('button').click();menu=admin.locator('.route-add-menu:visible')
   for name in ['审批人','抄送人','办理人','条件分支','并行分支']:assert await menu.get_by_role('button',name=name,exact=True).count()==1
   await menu.get_by_role('button',name='条件分支',exact=True).click();await admin.get_by_label('分支名称',exact=True).fill('金额达到审批门槛');await admin.get_by_label('分支条件字段',exact=True).select_option('amount');await admin.get_by_label('分支比较方式',exact=True).select_option('GE');await admin.get_by_label('分支比较值',exact=True).fill('100')
   branches=admin.locator('.route-branch');first_drop=branches.nth(0).locator('.route-insertion').first
   await admin.locator('[data-node-id=nreview]').drag_to(first_drop)
   assert await branches.nth(0).locator('[data-node-id=nreview]').count()==1
   await branches.nth(1).locator('.route-plus').first.click();await admin.locator('.route-add-menu:visible').get_by_role('button',name='办理人',exact=True).click();await admin.get_by_label('节点名称',exact=True).fill('业务办理确认')
   await admin.locator('[data-node-type=COPY]').drag_to(admin.locator('[data-route-container=root]').last)
   await admin.get_by_label('节点名称',exact=True).fill('归档前抄送')
   await admin.locator('[data-route-container=root]').last.get_by_role('button').click();await admin.locator('.route-add-menu:visible').get_by_role('button',name='并行分支',exact=True).click()
   await admin.get_by_role('button',name='节点信息',exact=True).click();table=admin.locator('.workflow-node-table');assert '申请' in await table.inner_text() and '归档' in await table.inner_text() and '办理' in await table.inner_text() and '抄送' in await table.inner_text()
   await capture(admin,'workflow-node-table-1366.png')
   await table.get_by_role('row').filter(has_text='发起申请').get_by_role('button',name='配置节点',exact=True).click();await admin.get_by_role('button',name='设计节点表单',exact=True).click();dlg=admin.get_by_role('dialog',name='节点表单工作台');await dlg.get_by_label('表单标题',exact=True).fill('独立申请表单');await dlg.get_by_role('button',name='应用为本节点独立配置',exact=True).click()
   await admin.get_by_role('button',name='流程设计',exact=True).click();await admin.locator('.workflow-graph-scroll').evaluate('(e)=>{e.scrollTop=0;e.scrollLeft=0}')
   await capture(admin,'workflow-graph-1366.png');await admin.set_viewport_size(dict(width=1920,height=1080));await capture(admin,'workflow-graph-1920.png')
   async with admin.expect_response(lambda r:r.url.endswith('/api/admin/flow-designs/'+visual) and r.request.method=='PUT') as saved:await admin.get_by_role('button',name='保存草稿',exact=True).click()
   response=await saved.value;assert response.status==200,(response.status,await response.text())
   d=req('GET','/api/admin/flow-designs/'+visual)['definition'];assert d['routing'][0]['branches'][0]['steps']==[{'node':'nreview'}] and d['application']['formView']['config']['title']=='独立申请表单'
   checks.append('five insert choices, palette drag to exact position, cross-branch move, node information and independent application template persisted')
   # Real frontend resolves actual API data; only browser positioning is simulated.
   for mobile,port in [(False,portal_port),(True,mobile_port)]:
    page=await sign(port,'employee',mobile);url=f'http://127.0.0.1:{port}'+('/m' if mobile else '')
    await page.goto(url+'/requests/new');await page.get_by_label('审批流程').select_option(fid)
    await page.get_by_label('业务主题',exact=True).fill('页面验收 '+tag+str(mobile));await page.get_by_label('物料编号',exact=True).fill('A')
    await expect(page.get_by_label('参考金额',exact=True)).to_have_value('12.5');await expect(page.get_by_label('带出说明',exact=True)).to_have_value('型号 A 的供货说明');await page.get_by_role('button',name=attachment['label'],exact=True).wait_for()
    await page.get_by_role('button',name='获取现场位置',exact=True).click();await page.get_by_text('22.543096, 114.057865',exact=False).wait_for();await page.get_by_label('现场位置地点地址',exact=True).fill('测试环境模拟位置')
    if not mobile:
     pending=asyncio.Event()
     async def delay_link(route):
      if route.request.post_data_json.get('data',{}).get('code')=='B':pending.set();await asyncio.sleep(.6)
      await route.continue_()
     await page.route('**/api/form-links/resolve',delay_link)
     await page.get_by_label('物料编号',exact=True).fill('B');await asyncio.wait_for(pending.wait(),5);await page.get_by_label('物料编号',exact=True).fill('A')
     await expect(page.get_by_label('参考金额',exact=True)).to_have_value('12.5');await asyncio.sleep(.9);await expect(page.get_by_label('参考金额',exact=True)).to_have_value('12.5');await page.unroute('**/api/form-links/resolve',delay_link)
     checks.append('late linkage response does not overwrite newer field input')
    await page.get_by_label('物料编号',exact=True).fill('B')
    async with page.expect_response(lambda r:'/api/models/'+mid+'/records' in r.url and r.request.method=='POST') as saved:await page.get_by_role('button',name='暂存草稿',exact=True).click()
    response=await saved.value;assert response.status==200,(response.status,await response.text());rec=await response.json();assert rec['data']['amount']==29.8 and rec['data']['files'][0]['id']==attachment['id'] and rec['data']['place']['latitude']==22.543096
    await page.locator('.start-success').wait_for();await page.get_by_label('物料编号',exact=True).fill('');await expect(page.get_by_label('参考金额',exact=True)).to_have_value('');assert await page.get_by_role('button',name=attachment['label'],exact=True).count()==0
    await page.get_by_label('物料编号',exact=True).fill('A');await expect(page.get_by_label('参考金额',exact=True)).to_have_value('12.5')
    await capture(page,'linkage-location-'+('390' if mobile else '1366')+'.png')
    if not mobile:
     await page.context.clear_permissions();await page.get_by_role('button',name='获取现场位置',exact=True).click();await page.get_by_text('位置权限被拒绝',exact=False).wait_for();await page.context.grant_permissions(['geolocation']);await page.get_by_role('button',name='获取现场位置',exact=True).click();await page.get_by_text('22.543096, 114.057865',exact=False).wait_for()
    checks.append(('H5' if mobile else 'PC')+' real linkage, attachment fill/clear, immediate-save flush and mocked geolocation persisted')
   assert not errors,errors
  finally:
   (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,pageErrors=errors,fixture=dict(model=mid,source=source,flow=fid,visual=visual),ports=[admin_port,portal_port,mobile_port]),ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
 print(json.dumps(dict(checks=checks,pageErrors=errors),ensure_ascii=False))
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--admin-port',type=int,default=15177);parser.add_argument('--portal-port',type=int,default=15176);parser.add_argument('--mobile-port',type=int,default=15178);args=parser.parse_args();asyncio.run(main(args.admin_port,args.portal_port,args.mobile_port))
