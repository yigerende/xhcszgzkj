"""Real isolated Flowable tests, version-pinned preview and browser workbench."""
import json,uuid
from copy import deepcopy as cp
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client
from fixture_cleanup import FixtureCleanup,rows
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-test-workbench-20261117';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
 a=login('admin');fx=FixtureCleanup();tag=uuid.uuid4().hex[:8];mid='testbench_'+tag;ids=[];sessions=[]
 def req(method,path,body=None,status=200):
  r=a.request(method,'http://127.0.0.1:18080/api'+path,json=body,timeout=90);assert r.status_code==status,(path,r.status_code,r.text[:1000]);return r.json() if r.content else None
 def command(t,action,data=None,status=200):return req('POST','/admin/flow-designs/tests/'+t['id']+'/commands',dict(version=t['version'],action=action,taskId=t['taskId'],actor=t['actor'],data=t['data'] if data is None else data,comment='测试意见'),status)
 def create_test(fid):
  t=req('POST','/admin/flow-designs/tests',dict(flow=fid,source='draft',applicant='admin'));sessions.append(t['id']);return t
 fields=[dict(key='title',label='申请标题',type='text',width=2,required=True,options=[]),dict(key='amount',label='申请金额',type='money',width=1,required=True,options=[]),dict(key='memo',label='办理备注',type='text',width=1,required=False,options=[])]
 fields.extend([dict(key='files',label='测试附件',type='attachment',width=2,required=False,options=[]),dict(key='lines',label='申请明细',type='subtable',width=2,required=False,options=[],config=dict(fields=[dict(key='qty',label='数量',type='number',width=1,required=False,options=[]),dict(key='note',label='说明',type='text',width=1,required=False,options=[])]))])
 schema=dict(titleField='title',columns=2,fields=fields,presentation=dict(title='测试申请单',styleTemplate='enterprise',columns=2,events=[],dataLinks=[],rules=[]))
 def node(id):return dict(id=id,name={'napplication':'申请','narchive':'归档'}.get(id,'审核 '+id),kind='APPROVAL',approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields={f['key']:'EDIT' for f in fields},before=[],after=[])
 def flow(suffix,definition):
  fid='testflow_'+tag+'_'+suffix;f=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 隔离流程 '+suffix,categoryId=fc,definition=definition));ids.append(fid);fx.register('flows',fid);return f
 try:
  formal=req('GET','/admin/flow-designs/rd_initiation');fc=formal['category_id'];mc=req('GET','/admin/models/rd_request')['category_id']
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 原表单名称',description='isolated acceptance',categoryId=mc,schema=schema));fx.register('models',mid);m=req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  base=dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=[node('none'),node('ntwo')],routing=[dict(node='none'),dict(node='ntwo')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  f=flow('serial',base);req('POST','/admin/flow-designs/'+f['id']+'/publish',dict(version=f['version']))
  m=req('PUT','/admin/models/'+mid,dict(version=m['version'],name='TEMP 新表单名称',description='isolated acceptance',schema=schema));req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  listing=req('GET','/admin/lists/flows?q='+f['id'])['items'][0]
  check('Flow list shows exact bound model name and version, not newest model',listing['model_name']=='TEMP 原表单名称' and listing['model_version']==1)
  preview=req('GET','/admin/flow-designs/'+f['id']+'/document-preview?source=active')
  check('Full document preview uses pinned form snapshot',preview['modelName']=='TEMP 原表单名称' and preview['schema']['fields'][0]['key']=='title')
  req('GET','/admin/flow-designs/'+f['id']+'/document-preview?source=invalid',status=400)
  check('Anonymous cannot access test APIs',call(client(),'GET','/api/admin/flow-designs/tests?flow='+f['id']).status_code==401)
  t=create_test(f['id']);check('Isolated engine initializes into application without official record',t['status']=='DRAFT' and not t['tasks'])
  command(t,'SUBMIT',{'title':'','amount':10},400);t=req('GET','/admin/flow-designs/tests/'+t['id']);check('Required fields block test submission',t['status']=='DRAFT' and t['log'][-1]['event']=='ERROR')
  t=command(t,'SUBMIT',{'title':'隔离测试单','amount':10});check('Submission creates sandbox task',t['status']=='RUNNING' and t['nodeId']=='none')
  with ThreadPoolExecutor(max_workers=2) as pool:
   def competing_save(_):return a.post('http://127.0.0.1:18080/api/admin/flow-designs/tests/'+t['id']+'/commands',json=dict(version=t['version'],action='SAVE',taskId=t['taskId'],actor=t['actor'],data=t['data'],comment='并发测试'),timeout=60).status_code
   codes=list(pool.map(competing_save,range(2)));check('Competing test commands allow exactly one save',sorted(codes)==[200,409]);t=req('GET','/admin/flow-designs/tests/'+t['id'])
  stale=cp(t);t=command(t,'SAVE');command(stale,'SAVE',status=409);check('Stale test commands rejected',True)
  t=command(t,'RETURN');check('Return reaches real revision activity',t['nodeId']=='revision' and t['status']=='RETURNED')
  t=command(t,'APPROVE');check('Resubmission restarts approval',t['nodeId']=='none')
  t=command(t,'APPROVE');check('Completion advances to next node',t['nodeId']=='ntwo')
  t=command(t,'APPROVE');check('Final approval archives isolated process',t['status']=='APPROVED' and not t['tasks'])
  t=command(t,'RESET');check('Reset clears test data and history',t['status']=='DRAFT' and not t['data'] and not t['history'])
  t=command(t,'SUBMIT',{'title':'拒绝测试','amount':10});t=command(t,'REJECT');check('Reject ends only sandbox process',t['status']=='REJECTED')
  d=cp(base);d.pop('routing');d['connections']=[dict(id='eone',name='金额大于 10',**{'from':'napplication','to':'none'},condition=dict(field='amount',op='GT',value=10)),dict(id='etwo',name='金额小于 20',**{'from':'napplication','to':'ntwo'},condition=dict(field='amount',op='LT',value=20)),dict(id='edone',name='归档',**{'from':'none','to':'narchive'},condition=None),dict(id='edtwo',name='归档',**{'from':'ntwo','to':'narchive'},condition=None)]
  b=flow('branch',d);bt=create_test(b['id']);command(bt,'SUBMIT',{'title':'多出口测试','amount':15},400);bt=req('GET','/admin/flow-designs/tests/'+bt['id']);check('Multiple matching outlets reject without partial advancement',bt['status']=='DRAFT' and not bt['tasks']);bt=command(bt,'SUBMIT',{'title':'唯一出口测试','amount':25});check('Explicit condition chooses matching task',bt['nodeId']=='none');bt=command(bt,'APPROVE');check('Explicit path reaches archive',bt['status']=='APPROVED')
  d=cp(base);d['routing']=[dict(id='gparallel_test',type='PARALLEL',branches=[dict(id='branch_one',name='并行一',conditions=[],match='ALL',default=False,steps=[dict(node='none')]),dict(id='branch_two',name='并行二',conditions=[],match='ALL',default=False,steps=[dict(node='ntwo')])])]
  parallel=flow('parallel',d);pt=create_test(parallel['id']);pt=command(pt,'SUBMIT',{'title':'并行测试','amount':1});check('Parallel split creates two isolated tasks',len(pt['tasks'])==2);pt=command(pt,'APPROVE');check('Parallel waits for all branches',len(pt['tasks'])==1 and pt['status']=='RUNNING');pt=command(pt,'APPROVE');check('Parallel join archives after both branches',pt['status']=='APPROVED')
  pt=command(pt,'RESET');pt=command(pt,'SUBMIT',{'title':'并行退回测试','amount':1});pt=command(pt,'APPROVE');pt=command(pt,'RETURN');check('Parallel return also removes waiting join token',pt['nodeId']=='revision' and len(pt['tasks'])==1);pt=command(pt,'APPROVE');check('Parallel resubmit recreates both branches',len(pt['tasks'])==2);pt=command(pt,'APPROVE');pt=command(pt,'APPROVE');check('Parallel return and resubmit can still archive',pt['status']=='APPROVED')
  d=cp(base);d['nodes'][0]['approver']['processingMode']='ALL';d['nodes'][0]['approver']['batch']=0;d['nodes'][0]['approverPolicy']=dict(additionalSources=[dict(type='APPLICANT',id='',includeDescendants=False,processingMode='ALL',batch=1)]);d['nodes'][1]['approver']=dict(type='PREVIOUS_HANDLER',id='none',includeDescendants=False)
  grouped=flow('groups',d);gt=create_test(grouped['id']);gt=command(gt,'SUBMIT',{'title':'批次测试','amount':1});gt=command(gt,'APPROVE');check('Same actor must submit again for later batch',gt['nodeId']=='none');gt=command(gt,'APPROVE');check('Historical handler comes from test history',gt['nodeId']=='ntwo' and gt['actor']=='admin');gt=command(gt,'APPROVE');check('Operator-rule test archives',gt['status']=='APPROVED')
  d=cp(base);d['features']=dict(reject=False,resubmit=False);d['nodes'][0]['assignments']=dict(before=[dict(target='memo',value='进入节点自动赋值')],after=[dict(target='memo',value='离开节点自动赋值')])
  strict=flow('features',d);st=create_test(strict['id']);st=command(st,'SUBMIT',{'title':'功能设置测试','amount':1});check('Node assignments execute only in test data',st['data']['memo']=='进入节点自动赋值');command(st,'REJECT',status=400);st=req('GET','/admin/flow-designs/tests/'+st['id']);check('Disabled reject preserves task and data',st['status']=='RUNNING' and st['nodeId']=='none');st=command(st,'RETURN');command(st,'APPROVE',status=400);check('Disabled resubmit enforced by sandbox backend',req('GET','/admin/flow-designs/tests/'+st['id'])['status']=='RETURNED')
  d=cp(base);d['nodes'][0]['kind']='COPY_ACK';d['nodes'][0]['approvalMode']='ALL';d['nodes'][0]['fields']={f['key']:'READ' for f in fields}
  ack=flow('ack',d);at=create_test(ack['id']);at=command(at,'SUBMIT',{'title':'抄送确认测试','amount':1});check('Acknowledgement renders all fields read-only',at['acknowledgement'] and all(f['readOnly'] for f in at['schema']['fields']));command(at,'RETURN',status=400);command(at,'REJECT',status=400);command(at,'APPROVE',{**at['data'],'memo':'非法修改'},400);at=command(at,'APPROVE');check('Acknowledgement can only confirm without edits',at['nodeId']=='ntwo')
  d=cp(base);d['formLogic']=dict(rules=[dict(id='rrequired',name='金额超过100必须说明',match='ALL',conditions=[dict(field='amount',op='GT',value=100)],effects=[dict(type='REQUIRED',field='memo')]),dict(id='rdetail',name='有数量必须说明',match='ALL',conditions=[dict(field='lines.qty',op='GT',value=0)],effects=[dict(type='REQUIRED',field='lines.note')])],dataLinks=[])
  rules=flow('rules',d);rt=create_test(rules['id']);command(rt,'SUBMIT',dict(title='条件必填测试',amount=150),400);rt=req('GET','/admin/flow-designs/tests/'+rt['id']);check('Conditional required validation leaves application intact',rt['status']=='DRAFT');rt=command(rt,'SUBMIT',dict(title='条件必填测试',amount=150,memo='补充说明'));check('Conditional required resolves after input',rt['nodeId']=='none')
  rt=command(rt,'RESET');command(rt,'SUBMIT',dict(title='明细条件测试',amount=1,lines=[dict(qty=1,note='')]),400);rt=req('GET','/admin/flow-designs/tests/'+rt['id']);rt=command(rt,'SUBMIT',dict(title='明细条件测试',amount=1,lines=[dict(qty=1,note='明细说明')]));check('Subtable conditional required is validated on backend',rt['nodeId']=='none' and len(rt['data']['lines'])==1)
  d=cp(base);d['nodes'][1]['approver']=dict(type='UNASSIGNED',id='',includeDescendants=False)
  broken=flow('rollback',d);kt=create_test(broken['id']);kt=command(kt,'SUBMIT',dict(title='下游失败回滚',amount=1));command(kt,'APPROVE',status=400);kt2=req('GET','/admin/flow-designs/tests/'+kt['id']);check('Downstream failure rolls back engine task, form and history together',kt2['taskId']==kt['taskId'] and kt2['version']==kt['version'] and kt2['history']==kt['history'])
  with employee_identity(a,roles=['ADMIN']) as (_,other):
   response=other.get('http://127.0.0.1:18080/api/admin/flow-designs/tests/'+gt['id']);check('Other administrator cannot read someone else test',response.status_code==404)
  with employee_identity(a) as (_,employee):
   response=employee.get('http://127.0.0.1:18080/api/admin/flow-designs/tests?flow='+f['id']);check('Ordinary employee cannot access workflow tests',response.status_code==403)
  page=req('GET','/admin/flow-designs/tests?flow='+f['id']+'&pageSize=10');check('Test sessions have scoped backend pagination',page['total']==1 and len(page['items'])==1)
  with sync_playwright() as pw:
   browser=pw.chromium.launch();c=browser.new_context(viewport=dict(width=1600,height=1000),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(18000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   try:
    p.goto('http://127.0.0.1:15174/workflows?flow='+f['id']);expect(p.locator('.bound-model-preview')).to_contain_text('TEMP 原表单名称')
    with p.expect_popup() as popup:p.get_by_role('button',name='预览流程 ↗',exact=True).click()
    view=popup.value;expect(view.locator('.workflow-document')).to_be_visible();expect(view.locator('.app-shell')).to_have_count(0);expect(view.get_by_role('button',name='提交审批',exact=True)).to_be_disabled();view.screenshot(path=str(OUT/'preview-form.png'));view.get_by_role('tab',name='流程图',exact=True).click();expect(view.locator('.route-preview')).to_be_visible();view.screenshot(path=str(OUT/'preview-route.png'));check('Designer opens full employee-style document in new window',True);view.close()
    with p.expect_popup() as popup:p.get_by_role('button',name='流程测试',exact=True).click()
    ui=popup.value;ui.on('pageerror',lambda e:errors.append(str(e)));expect(ui.get_by_role('button',name='新建测试流程',exact=True)).to_be_visible();ui.get_by_label('模拟发起人',exact=True).select_option('admin')
    with ui.expect_response(lambda r:r.url.endswith('/api/admin/flow-designs/tests') and r.request.method=='POST') as response:ui.get_by_role('button',name='新建测试流程',exact=True).click()
    sessions.append(response.value.json()['id']);expect(ui.get_by_label('申请标题',exact=True)).to_be_visible();ui.get_by_label('申请标题',exact=True).fill('页面模拟测试');ui.get_by_label('申请金额',exact=True).fill('99')
    uploads=[];ui.on('request',lambda r:uploads.append(r.url) if '/api/files' in r.url and r.method=='POST' else None);ui.get_by_label('上传测试附件',exact=True).set_input_files(dict(name='sandbox-only.txt',mimeType='text/plain',buffer=b'isolated file'))
    ui.get_by_role('button',name='提交测试申请',exact=True).click();expect(ui.locator('.wd-status')).to_have_text('测试运行中');ui.screenshot(path=str(OUT/'test-workbench.png'));check('Test attachment name can travel without real upload',not uploads and ui.get_by_role('button',name='sandbox-only.txt',exact=True).count()==1)
    ui.get_by_role('button',name='手机视图',exact=True).click();expect(ui.locator('.test-document.phone')).to_be_visible();check('Test form fits mobile preview width',ui.locator('.test-document').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1'));ui.screenshot(path=str(OUT/'test-mobile.png'));ui.get_by_role('button',name='电脑视图',exact=True).click();ui.get_by_role('button',name='自动测试',exact=True).click();expect(ui.locator('.wd-status')).to_have_text('测试已归档');check('Browser fills, submits and automatically completes real sandbox flow',True);check('No browser runtime exceptions',not errors)
   finally:c.close();browser.close()
  check('No formal workflow instances created',not rows('SELECT id FROM workflow_run WHERE workflow_id IN ('+','.join("'"+x+"'" for x in ids)+')'))
  check('No business records created',not rows("SELECT id FROM model_record WHERE model_id='"+mid+"'"))
  check('No test deployments in production Flowable tables',not rows("SELECT id_ FROM act_re_procdef WHERE key_ LIKE 'test_%'"))
  check('Formal R&D configuration preserved',req('GET','/admin/flow-designs/rd_initiation')==formal)
 finally:
  for sid in sessions:req('DELETE','/admin/flow-designs/tests/'+sid)
  fx.cleanup()
 check('Test sessions and temporary fixtures deleted',True)
if __name__=='__main__':main()
