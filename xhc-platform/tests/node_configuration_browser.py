"""Production UI verification for direct node settings, field modes, scripts and signatures."""
import asyncio,json,uuid
from copy import deepcopy
from playwright.async_api import async_playwright,expect
from category_fixtures import category_id
from smoke import ROOT,credentials,login,call
from audit import sql
OUT=ROOT/'docs/verification/node-configuration'
async def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 OUT.mkdir(parents=True,exist_ok=True);a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='nodeui_'+tag;fid='nodeflowui_'+tag;checks=[];errors=[];runs=[]
 def req(method,path,body=None,session=a):
  r=call(session,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
 def grant(id):
  p='/api/admin/access/resources/'+id;x=req('GET',p);req('PUT',p,{**x['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False),dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
 schema=dict(titleField='title',columns=2,fields=[dict(key=k,label=l,type=t,required=k=='title',width=1,options=['待审','审核中','已通过'] if k=='state' else []) for k,l,t in [('title','业务标题','text'),('state','审核状态','select'),('memo','审批说明','textarea')]])
 req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=mid,name='节点界面验收 '+tag,description='隔离界面验收，非实际业务',schema=schema));req('POST','/api/admin/models/'+mid+'/publish',dict(version=1))
 for op in ['read','create','edit']:grant('model:'+mid+':'+op)
 def node(id,name):return dict(id=id,name=name,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={f['key']:'EDIT' for f in schema['fields']},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
 app=node('napplication','发起申请');app['approver']=dict(type='APPLICANT',id='',includeDescendants=False)
 archive=deepcopy(app);archive['id']='narchive';archive['name']='归档'
 req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='节点界面验收 '+tag,definition=dict(modelId=mid,modelVersion=1,nodes=[node('nreview','业务核实')],application=app,archive=archive,routing=[{'node':'nreview'}],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])))
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  async def sign(port,user,mobile=False):
   pg=await browser.new_page(viewport=dict(width=390 if mobile else 1366,height=844 if mobile else 900));pg.set_default_timeout(15000);pg.on('pageerror',lambda x:errors.append(str(x)));await pg.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'));await pg.locator('#username').fill(user);await pg.locator('#password').fill(credentials[user]);await pg.locator('button[type=submit]').click();await pg.locator('#username').wait_for(state='hidden');return pg
  async def capture(pg,name):
   await pg.screenshot(path=str(OUT/(name+'.png')),animations='disabled');assert await pg.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name+' overflow'
  admin=await sign(15177,'admin')
  try:
   await admin.goto('http://127.0.0.1:15177/workflows');await admin.get_by_role('row').filter(has_text=fid).get_by_role('button',name='设计流程',exact=False).click();await admin.get_by_role('button',name='节点信息',exact=True).click()
   row=admin.locator('.workflow-node-table tbody tr').filter(has_text='业务核实')
   async def quick(index,title):
    await row.locator('td').nth(index).get_by_role('button').click();d=admin.get_by_role('dialog',name=title+' · 业务核实',exact=True);await d.wait_for();return d
   async def apply(d):await d.get_by_role('button',name='应用设置',exact=True).click();await d.wait_for(state='hidden')
   d=await quick(2,'操作人设置');await d.get_by_label('审批人来源',exact=True).select_option('ROLE');await d.get_by_role('button',name='取消',exact=True).click();await d.wait_for(state='hidden');d=await quick(2,'操作人设置');assert await d.get_by_label('审批人来源',exact=True).input_value()=='USER';await d.get_by_label('多人办理方式',exact=True).select_option('ALL');await apply(d)
   checks.append('operator direct entry edits and cancels independently')
   for index,phase,value in [(4,'节点前设置','审核中'),(5,'节点后设置','已通过')]:
    d=await quick(index,phase);await d.get_by_role('button',name='＋ 添加赋值',exact=True).click();await d.get_by_role('combobox',name='赋值目标字段',exact=True).click();await admin.get_by_role('option',name='审核状态',exact=True).click();assert await d.get_by_label('赋值下拉选项',exact=True).locator('option').all_text_contents()==['请选择选项','待审','审核中','已通过'];await d.get_by_label('赋值下拉选项',exact=True).select_option(value)
    if index==4:await capture(admin,'before-settings-1366')
    await apply(d)
   checks.append('before/after inline entry offers actual dropdown values and saves separate phases')
   d=await quick(6,'签字意见设置');await d.get_by_label('意见必填',exact=True).select_option('ALL');await d.get_by_label('签字意见输入提示',exact=True).fill('请填写业务核查结果');await d.get_by_label('常用签字意见',exact=True).fill('核查无误\n同意办理');await d.get_by_label('应用时同步到全部节点',exact=True).check();await capture(admin,'opinion-settings-1366');await apply(d)
   await row.locator('td').nth(3).get_by_role('button').click();form=admin.get_by_role('dialog',name='节点表单工作台',exact=True);await form.wait_for()
   async def mode(key,label):
    await form.locator('[data-view-field='+key+']').click(button='right');await admin.get_by_role('menuitem',name=label,exact=True).click()
   await mode('memo','隐藏');assert await form.locator('[data-view-field=memo]').count()==0;await form.get_by_role('button',name='取消',exact=True).click();await form.wait_for(state='hidden')
   await row.locator('td').nth(3).get_by_role('button').click();await form.wait_for();assert await form.locator('[data-view-field=memo]').count()==1
   await mode('title','查看 · 只读');await mode('memo','编辑 · 必填');await mode('state','编辑')
   await form.locator('[data-view-field=memo]').click(button='right');await capture(admin,'field-context-1366');await admin.keyboard.press('Escape');await form.get_by_role('button',name='插入 JS 代码块',exact=False).first.click()
   script=admin.get_by_role('dialog',name='表单脚本工作台',exact=True);await script.wait_for();await script.get_by_placeholder('脚本名称',exact=True).fill('节点载入脚本 '+tag);await script.get_by_label('JavaScript 脚本',exact=True).fill('sdk.setValue("memo", "脚本初始化说明");');await script.get_by_label('脚本调试数据',exact=True).fill('{"memo":""}');await script.get_by_role('button',name='运行调试',exact=True).click();await script.get_by_text('执行成功',exact=False).wait_for();await capture(admin,'template-code-1366')
   await script.get_by_role('button',name='发布并插入当前模板',exact=True).click();await script.wait_for(state='hidden');assert await form.get_by_label('触发事件',exact=True).input_value()=='LOAD'
   await admin.set_viewport_size(dict(width=1920,height=1080));await capture(admin,'template-code-bound-1920');await admin.set_viewport_size(dict(width=1366,height=900));await form.get_by_role('button',name='应用为本节点独立配置',exact=True).click();await form.wait_for(state='hidden')
   async with admin.expect_response(lambda r:r.url.endswith('/api/admin/flow-designs/'+fid) and r.request.method=='PUT') as saved:await admin.get_by_role('button',name='保存草稿',exact=True).click()
   response=await saved.value;assert response.status==200,(response.status,await response.text())
   design=req('GET','/api/admin/flow-designs/'+fid);definition=design['definition'];n=definition['nodes'][0];assert n['fields']['title']=='READ' and n['fields']['memo']=='REQUIRED' and n['approvalMode']=='ALL';assert n['assignments']['before'][0]['value']=='审核中' and n['assignments']['after'][0]['value']=='已通过';assert all(x['opinion']['required']=='ALL' for x in [n,definition['application'],definition['archive']]);assert len(n['formView']['config']['events'])==1;assert req('GET','/api/admin/models/'+mid)['schema']==schema
   req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=design['version']));grant('flow:'+fid+':start');checks.append('signature sync, right-click access modes, isolated JS debug/publish/bind persist without changing model schema')
   for mobile,port in [(False,15176),(True,15178)]:
    page=await sign(port,'employee',mobile);await page.goto(f'http://127.0.0.1:{port}'+('/m' if mobile else '')+'/requests/new');await page.get_by_label('审批流程').select_option(fid);await page.get_by_label('业务标题',exact=True).fill('签字验收 '+tag);await page.get_by_role('button',name='提交审批',exact=True).click();await page.get_by_role('alert').filter(has_text='请填写签字意见').wait_for();await page.get_by_role('button',name='核查无误',exact=True).click();await expect(page.get_by_label('签字意见',exact=True)).to_have_value('核查无误');await capture(page,'signature-'+('390' if mobile else '1366'));await page.close(run_before_unload=False)
   checks.append('PC and H5 start forms enforce configured signature and offer phrases without horizontal overflow')
   record=req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':'JS 实际节点验收 '+tag,'state':'待审'}),e)
   run=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4()),comment='实际节点验收'),e);runs.append(run)
   detail=req('GET','/api/flows/runs/'+run['id']);assert detail['data']['state']=='审核中';blocked=call(a,'POST','/api/flows/runs/'+run['id']+'/decision',json=dict(version=detail['version'],recordVersion=detail['recordVersion'],taskId=detail['taskId'],decision='APPROVE',comment='仍须校验必填字段',patch={}));assert blocked.status_code==400
   portal=await sign(15176,'admin');await portal.goto('http://127.0.0.1:15176/requests/tasks?run='+run['id']);await expect(portal.get_by_label('审批说明',exact=True)).to_have_value('脚本初始化说明');await expect(portal.get_by_label('业务标题',exact=True)).to_be_disabled();await capture(portal,'live-node-template-1366');checks.append('published script runs in actual approval task with required/edit/read field modes')
   assert not errors,errors
  except Exception:
   for pg in browser.contexts:
    for openpage in pg.pages:
     if '/requests' in openpage.url:await openpage.screenshot(path=str(OUT/'employee-failure.png'),full_page=True)
   await admin.screenshot(path=str(OUT/'browser-failure.png'),full_page=True);raise
  finally:
   for run in runs:
    v=req('GET','/api/flows/runs/'+run['id'])
    if v['canApprove']:req('POST','/api/flows/runs/'+run['id']+'/decision',dict(version=v['version'],recordVersion=v['recordVersion'],taskId=v['taskId'],decision='REJECT',comment='界面验收清理',patch={}))
   (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,pageErrors=errors,fixture=dict(model=mid,flow=fid)),ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
 print(json.dumps(dict(checks=checks,pageErrors=errors),ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
