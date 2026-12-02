"""Isolated HTTP and browser acceptance for application/archive operator scopes."""
import json,uuid
from copy import deepcopy as cp
from contextlib import ExitStack
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup,rows
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect

OUT=ROOT/'docs/verification/flow-terminal-groups-20261117';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

def main():
 a=login('admin');fx=FixtureCleanup();prefix='terms_'+uuid.uuid4().hex[:7];role=prefix.upper();grants=[];cleaned=False;role_created=False
 def req(method,path,body=None,session=None,status=200):
  r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:900]);return r.json() if r.content else None
 def grant(resource,who,enabled=True):
  v=req('GET','/admin/access/resources/'+resource)
  if enabled and v['resource'].get('parentId') and (v['resource']['parentId'],who) not in grants:grant(v['resource']['parentId'],who)
  rules=[r for r in v['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]
  if enabled:rules.append(dict(subjectType='USER',subjectId=who,minLevel=0,maxLevel=100,includeDescendants=False));grants.append((resource,who))
  req('PUT','/admin/access/resources/'+resource,{**v['resource'],'rules':rules})
 def toggle_role(enabled):
  v=next(x for x in req('GET','/admin/roles') if x['code']==role);req('PUT','/admin/roles/'+role,dict(version=v['version'],name='TEMP terminal scope',description='Isolated test',enabled=enabled))
 def cleanup():
  nonlocal cleaned
  if cleaned:return
  for resource,who in set(grants):grant(resource,who,False)
  fx.cleanup()
  if role_created:toggle_role(False)
  cleaned=True
 def source(kind='EVERYONE',id=''):return dict(type=kind,id=id,includeDescendants=False)
 def node(id):return dict(id=id,name={'napplication':'发起申请','narchive':'流程归档'}.get(id,'审核'),kind='APPROVAL',approver=source('APPLICANT' if id=='narchive' else 'EVERYONE') if id!='nreview' else source('USER','admin'),condition=None,fields=dict(title='READ' if id=='narchive' else 'EDIT',amount='READ' if id=='narchive' else 'EDIT'),before=[],after=[])
 def group(id,src,condition=None):return dict(id=id,name=id,condition=condition,sources=src)
 try:
  formal=req('GET','/admin/flow-designs/rd_initiation');mid=prefix;schema=dict(titleField='title',fields=[dict(key='title',label='申请标题',type='text',required=True,width=1,options=[]),dict(key='amount',label='金额',type='number',required=False,width=1,options=[])])
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 申请归档操作组验证',description='Isolated scope acceptance',categoryId=req('GET','/admin/models/rd_request')['category_id'],schema=schema));fx.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  req('POST','/admin/roles',dict(code=role,name='TEMP terminal scope',description='Isolated test'));role_created=True
  with ExitStack() as stack:
   who,e=stack.enter_context(employee_identity(a,[role]));who2,e2=stack.enter_context(employee_identity(a,[role]));stack.callback(cleanup)
   for user in [who,who2]:
    for resource in ['workflow:read','workflow:start','records:read','records:write','model:'+mid+':read','model:'+mid+':create','model:'+mid+':edit']:grant(resource,user)
   check('Test employee has no approval authority', 'workflow:approve' not in req('GET','/admin/access/preview/'+who)['permissions'])
   def flow(suffix,app=None,archive=None):
    d=dict(modelId=mid,modelVersion=1,application=app or node('napplication'),archive=archive or node('narchive'),nodes=[node('nreview')],routing=[dict(node='nreview')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
    fid=prefix+'_'+suffix;r=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP '+suffix,categoryId=formal['category_id'],definition=d));fx.register('flows',fid);r=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=r['version']))
    for user in [who,who2]:grant('flow:'+fid+':start',user)
    return r
   def start(f,session,amount=150,status=200):
    rec=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP scope verification',amount=amount)),session);fx.register('records',rec['id']);r=req('POST','/flows/runs',dict(workflowId=f['id'],workflowVersion=f['published_version'],recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())),session,status)
    if status==200:fx.register('runs',r['id'])
    else:check('Rejected start leaves no run and record remains draft',not rows("SELECT id FROM workflow_run WHERE record_id='"+rec['id']+"'") and rows("SELECT approval_status FROM model_record WHERE id='"+rec['id']+"'")[0]['approval_status']=='DRAFT')
    return r
   def detail(r,session=e,status=200):return req('GET','/flows/runs/'+r['id'],session=session,status=status)
   def approve(r):
    d=detail(r,a);req('POST','/flows/runs/'+r['id']+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',patch={},comment=''),a)
   def directory(f,session):return req('GET','/flows/start-options/page?q='+f['name'].replace(' ','%20'),session=session)
   f=flow('everyone');check('Everyone scope allows employee directory without approval role',directory(f,e)['total']==1);req('GET','/flows/'+f['id']+'/start-schema?version=1',session=e)
   p=req('POST','/admin/flow-designs/participant-preview',dict(definition=f['definition'],nodeId='napplication',applicant=who,data={}));check('Application preview includes non-approvers',who in p['users'] and who2 in p['users']);p=req('POST','/admin/flow-designs/participant-preview',dict(definition=f['definition'],nodeId='narchive',applicant=who,data={}));check('Archive defaults to applicant only',p['users']==[who])
   r=start(f,e);approve(r);check('Default archive completes automatically for applicant',detail(r)['status']=='APPROVED' and not detail(r)['canApprove']);detail(r,e2,404)
   app=node('napplication');app['approverPolicy']=dict(groups=[group('oguser',[source('USER',who)])]);restricted=flow('restricted',app)
   check('Static start range filters before pagination',directory(restricted,e)['total']==1 and directory(restricted,e2)['total']==0)
   check('Static start range filters category cards',req('GET','/flows/start-category-cards?q=TEMP%20restricted',session=e2)['total']==0)
   req('GET','/flows/'+restricted['id']+'/start-schema?version=1',session=e2,status=403);req('GET','/flows/start-options/'+restricted['id'],session=e2,status=404);start(restricted,e2,status=403)
   condition=dict(field='amount',op='GE',value=100);app=node('napplication');app['approverPolicy']=dict(groups=[group('ogamount',[source()],condition)]);dynamic=flow('dynamic',app)
   check('Form-dependent start condition remains discoverable before input',directory(dynamic,e)['total']==1);start(dynamic,e,50,403);dr=start(dynamic,e,150);approve(dr);check('Form-dependent scope is checked during real submission',detail(dr)['status']=='APPROVED')
   # These tests never assign EVERYONE to a live approval task.
   pd=cp(f['definition']);pd['nodes'][0]['approver']=source();pv=req('POST','/admin/flow-designs/participant-preview',dict(definition=pd,nodeId='nreview',applicant=who,data={}));check('Everyone approval preview retains actual approval permissions','admin' in pv['users'] and who not in pv['users'])
   archive=node('narchive');archive['approverPolicy']=dict(groups=[group('ogowner',[source('APPLICANT')]),group('ogreaders',[source('ROLE',role)])]);shared=flow('shared',archive=archive);r=start(shared,e);detail(r,e2,404);approve(r);detail(r,e2,404);check('Archive group cannot bypass model row access',True)
   scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'],who2)
   check('Custom archive group grants read after automatic completion',detail(r,e2)['status']=='APPROVED' and not detail(r,e2)['canApprove']);check('Archive is reachable from authorized ledger record',req('GET','/flows/records/'+r['record_id'],session=e2)['id']==r['id'])
   field=req('POST','/admin/model-security/'+mid+'/fields',dict(field='amount'));v=req('GET','/admin/access/resources/'+field['read_resource']);req('PUT','/admin/access/resources/'+field['read_resource'],{**v['resource'],'rules':[dict(subjectType='USER',subjectId=who,minLevel=0,maxLevel=100,includeDescendants=False)]})
   check('Archive access still removes hidden fields','amount' not in detail(r,e2)['data'] and all(x['key']!='amount' for x in detail(r,e2)['schema']['fields']))
   grant(scope['resourceId'],who2,False);detail(r,e2,404);grant(scope['resourceId'],who2);grant('model:'+mid+':read',who2,False);detail(r,e2,404);grant('model:'+mid+':read',who2);check('Row and model revocation apply immediately in same session',True)
   toggle_role(False);detail(r,e2,404);toggle_role(True);check('Archive role membership is checked live',detail(r,e2)['status']=='APPROVED')
   with sync_playwright() as pw:
    b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1680,height=1050),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(15000);errors=[];p.on('pageerror',lambda x:errors.append(str(x)))
    try:
     before=req('GET','/admin/flow-designs/'+f['id']);p.goto('http://127.0.0.1:15174/workflows?flow='+f['id']);p.get_by_role('button',name='节点信息',exact=True).click()
     def open_node(name):
      p.locator('.workflow-node-table tbody tr').filter(has_text=name).locator('td').nth(2).get_by_role('button').click();return p.get_by_role('dialog',name='操作人设置 · '+name,exact=True)
     for name,default in [('发起申请','所有人'),('流程归档','发起人')]:
      dialog=open_node(name);expect(dialog.locator('.sources-table')).to_contain_text(default);expect(dialog.get_by_role('radio',name='所有人',exact=True)).to_be_visible();expect(dialog.get_by_label('操作人处理方式',exact=True)).to_have_count(0);expect(dialog.get_by_label('操作人批次',exact=True)).to_have_count(0);dialog.screenshot(path=str(OUT/('application.png' if name=='发起申请' else 'archive.png')));dialog.get_by_role('button',name='取消',exact=True).click()
     check('Both terminal editors show groups and correct defaults; cancel does not save',req('GET','/admin/flow-designs/'+f['id'])==before)
     dialog=open_node('流程归档');dialog.get_by_role('button',name='＋ 操作组',exact=True).click();dialog.get_by_role('radio',name='所有人',exact=True).check();dialog.get_by_role('button',name='添加操作人设置',exact=True).click();dialog.get_by_role('button',name='应用设置',exact=True).click()
     with p.expect_response(lambda r:r.url.endswith('/api/admin/flow-designs/'+f['id']) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
     assert response.value.status==200
     saved=req('GET','/admin/flow-designs/'+f['id']);check('Archive group changes persist without changing published version',len(saved['definition']['archive']['approverPolicy']['groups'])==2 and req('GET','/admin/flow-designs/'+f['id']+'/versions/1')['definition']==before['definition'])
     p.reload();p.get_by_role('button',name='节点信息',exact=True).click();dialog=open_node('流程归档');expect(dialog.get_by_role('tab',name='操作组 2')).to_be_visible();dialog.get_by_role('button',name='取消',exact=True).click();dialog=open_node('审核');expect(dialog.get_by_label('操作人处理方式',exact=True)).to_be_visible();dialog.get_by_role('button',name='取消',exact=True).click();check('Saved groups reload and ordinary approval retains processing modes',not errors)
    finally:c.close();b.close()
   check('Formal R&D configuration unchanged',req('GET','/admin/flow-designs/rd_initiation')==formal)
 finally:cleanup();check('Exact fixtures cleaned; temporary accounts disabled',True)
if __name__=='__main__':main()
