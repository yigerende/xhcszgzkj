"""Current-version editing, deliberate version creation and model upgrade; isolated records only."""
import json,sys,uuid
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup

OUT=ROOT/'docs/verification/flow-model-update-20261119';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

def main():
 a=login('admin');fx=FixtureCleanup();mid='sync_'+uuid.uuid4().hex[:8];fid=mid+'_flow';success=False
 def req(method,path,body=None,status=200):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:900]);return r.json() if r.content else None
 def current(f,definition=None,target=None,status=200):return req('POST','/admin/flow-designs/'+f['id']+'/current-config',dict(version=f['version'],targetVersion=target or f['published_version'],activeVersion=f['published_version'],name=f['name'],definition=definition or f['definition']),status)
 def model_publish(schema):
  m=req('GET','/admin/models/'+mid);m=req('PUT','/admin/models/'+mid,dict(name=m['name'],description=m['description'],version=m['version'],schema=schema));return req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 def node(n,rights):return dict(id=n,name=n,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields=rights,before=[],after=[])
 def start(f):
  active=req('GET',f'/admin/flow-designs/{fid}/versions/{f["published_version"]}');mv=active['definition']['modelVersion'];revision=active.get('revision',0)
  rec=req('POST','/models/'+mid+'/records',dict(schemaVersion=mv,requestId=str(uuid.uuid4()),data=dict(title='TEMP 模型同步验收',amount=5),workflow=dict(id=fid,version=f['published_version'],revision=revision)));fx.register('records',rec['id'])
  run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=f['published_version'],recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));fx.register('runs',run['id']);return run
 try:
  mc=req('GET','/admin/models/crm_approval')['category_id'];fc=req('GET','/admin/flow-designs/mk_trade_orders')['category_id']
  fields=[dict(key=k,label=label,type=t,required=k=='title',width=1,options=[]) for k,label,t in [('title','标题','text'),('amount','金额','money')]]
  schema=dict(titleField='title',columns=2,fields=fields,presentation=dict(columns=2,horizontalPadding=32,mobileHorizontalPadding=16))
  model=req('POST','/admin/models',dict(id=mid,name='TEMP 建模同步验证',description='可清理的隔离验证',categoryId=mc,schema=schema));fx.register('models',mid);model=req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
  app=node('napplication',dict(title='EDIT',amount='EDIT'));app['approver']=dict(type='EVERYONE',id='',includeDescendants=False)
  review=node('nreview',dict(title='READ',amount='READ'));review['formView']=dict(mode='CUSTOM',config=dict(columns=1,horizontalPadding=64,mobileHorizontalPadding=8))
  archive=node('narchive',dict(title='READ',amount='READ'));archive['approver']=dict(type='APPLICANT',id='',includeDescendants=False)
  definition=dict(modelId=mid,modelVersion=1,application=app,archive=archive,nodes=[review],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],formLogic=dict(rules=[],dataLinks=[]))
  definition['connections']=[dict(id='entry',name='进入审批',from_='napplication',to='nreview',condition=None),dict(id='exit',name='审批归档',from_='nreview',to='narchive',condition=None)]
  for edge in definition['connections']:edge['from']=edge.pop('from_')
  flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 版本同步验收',categoryId=fc,definition=definition));fx.register('flows',fid);flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
  done=start(flow);req('POST','/flows/runs/'+done['id']+'/decision',dict(version=done['version'],recordVersion=done['recordVersion'],taskId=done['taskId'],decision='APPROVE',patch={},comment='验收完成'))
  running=start(flow);completed=req('GET','/flows/runs/'+done['id'])
  changed=cp(flow['definition']);changed['nodes'][0]['name']='自动生效审批';flow=current(flow,changed)
  run=req('GET','/flows/runs/'+running['id']);check('Edit takes effect in V1 without creating V2',flow['published_version']==1 and run['nodeName']=='自动生效审批' and run['workflow_revision']==1)
  check('Completed run keeps original revision',req('GET','/flows/runs/'+done['id'])['workflow_revision']==completed['workflow_revision'])
  unchanged=current(flow);check('Identical update is idempotent',unchanged['version']==flow['version'])
  changed['nodes'][0]['name']='第二次调整';old=cp(flow);flow=current(flow,changed);current(old,changed,status=409);check('Stale editing session cannot overwrite',True)
  bad=cp(flow['definition']);bad['nodes'][0]['fields'].pop('amount');current(flow,bad,status=400);check('Invalid edit rolls back draft and effective config',req('GET','/admin/flow-designs/'+fid)==flow)
  changed=cp(flow['definition']);changed['connections'][1]['condition']=dict(field='amount',op='GE',value=10);flow=current(flow,changed)
  run=req('GET','/flows/runs/'+running['id'])
  req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',patch={},comment='测试更新后的出口条件'),400)
  check('Changed exit condition immediately blocks a running approval',req('GET','/flows/runs/'+run['id'])['version']==run['version'])
  changed=cp(flow['definition']);changed['connections'][1]['condition']['value']=0;flow=current(flow,changed)
  check('Exit condition changes keep current business version',flow['published_version']==1)
  schema2=cp(schema);schema2['presentation']['horizontalPadding']=120;schema2['presentation']['mobileHorizontalPadding']=0;model_publish(schema2)
  options=req('GET','/admin/flow-designs/'+fid+'/model-updates');check('Available model updates are published versions',options['currentVersion']==1 and options['versions'][0]['version']==2)
  body=dict(version=flow['version'],targetVersion=2,workflowVersion=1)
  plan=req('POST','/admin/flow-designs/'+fid+'/model-update-preview',body);check('Diff includes both PC and phone padding',plan['compatible'] and {'presentation.horizontalPadding','presentation.mobileHorizontalPadding'}.issubset({x['key'] for x in plan['changes']}))
  check('Preview writes no design changes',req('GET','/admin/flow-designs/'+fid)==flow)
  flow=req('POST','/admin/flow-designs/'+fid+'/model-update',body);run=req('GET','/flows/runs/'+running['id'])
  check('Model sync updates current V1 and running schema',flow['published_version']==1 and run['modelVersion']==2 and flow['definition']['modelVersion']==2)
  check('Independent node layout survives model sync',run['schema']['presentation']['horizontalPadding']==64 and run['schema']['presentation']['mobileHorizontalPadding']==8)
  preview=req('GET','/admin/flow-designs/'+fid+'/document-preview?source=active');check('Inherited application uses new PC and mobile layout',preview['schema']['presentation']['horizontalPadding']==120 and preview['schema']['presentation']['mobileHorizontalPadding']==0)
  check('Completed record stays on old model version',req('GET','/flows/runs/'+done['id'])['modelVersion']==1)
  schema3=cp(schema2);schema3['fields'].append(dict(key='note',label='新增备注',type='text',required=False,width=1,options=[]));model_publish(schema3)
  body=dict(version=flow['version'],targetVersion=3,workflowVersion=1);plan=req('POST','/admin/flow-designs/'+fid+'/model-update-preview',body)
  check('Structural upgrade with active runs requires deliberate new version',not plan['compatible'] and any('创建新' in b for b in plan['blockers']))
  req('POST','/admin/flow-designs/'+fid+'/model-update',body,400);check('Blocked sync is atomic',req('GET','/admin/flow-designs/'+fid)==flow)
  flow=req('POST','/admin/flow-designs/'+fid+'/new-version',dict(version=flow['version'],sourceVersion=1,activeVersion=1))
  check('Explicit create enters independent V2',flow['published_version']==2 and flow['definition']['modelVersion']==2)
  flow=req('POST','/admin/flow-designs/'+fid+'/model-update',dict(version=flow['version'],targetVersion=3,workflowVersion=2))
  check('New version can adopt added fields',flow['published_version']==2 and flow['definition']['modelVersion']==3 and flow['definition']['application']['fields']['note']=='EDIT' and flow['definition']['nodes'][0]['fields']['note']=='HIDDEN')
  check('New V2 changes do not move V1 runs',req('GET','/flows/runs/'+running['id'])['workflow_version']==1 and req('GET','/flows/runs/'+running['id'])['modelVersion']==2)
  changed=cp(flow['definition']);changed['nodes'][0]['name']='V2 独立调整';flow=current(flow,changed)
  check('New version edits become effective immediately',req('GET','/admin/flow-designs/'+fid+'/versions/2')['definition']['nodes'][0]['name']=='V2 独立调整')
  v1=req('GET','/admin/flow-designs/'+fid+'/versions/1')['definition'];v1['nodes'][0]['name']='V1 后续修订';flow=current(flow,v1,target=1)
  check('Historical selected version edits affect only its runs',req('GET','/flows/runs/'+running['id'])['nodeName']=='V1 后续修订' and req('GET','/admin/flow-designs/'+fid+'/versions/2')['definition']['nodes'][0]['name']=='V2 独立调整' and flow['published_version']==2)
  run=req('GET','/flows/runs/'+running['id']);req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',patch={},comment='同步后正常办理'))
  check('Migrated running approval still completes',req('GET','/flows/runs/'+run['id'])['status']=='APPROVED')
  oldpreview=req('GET','/admin/flow-designs/'+fid+'/document-preview?source=version:1');newpreview=req('GET','/admin/flow-designs/'+fid+'/document-preview?source=version:2')
  check('Preview selected historical version reads its own model',oldpreview['modelVersion']==2 and newpreview['modelVersion']==3)
  req('GET','/admin/flow-designs/'+fid+'/document-preview?source=version:99999999',status=404)
  check('Read-only version preview does not rewrite configuration',req('GET','/admin/flow-designs/'+fid)==flow)
  validation=req('POST','/admin/flow-designs/'+fid+'/validate?targetVersion=2')
  check('Selected release validation does not rewrite the draft',validation['valid'] and validation['version']==2 and req('GET','/admin/flow-designs/'+fid)==flow)
  # Browser fixture: inherited model V1 with V2/V3 updates available.
  uiid=mid+'_ui';uidef=cp(definition);uidef['nodes'][0].pop('formView')
  ui=req('POST','/admin/flow-designs',dict(id=uiid,name='TEMP 自动生效浏览器验收',categoryId=fc,definition=uidef));fx.register('flows',uiid);ui=req('POST','/admin/flow-designs/'+uiid+'/publish',dict(version=ui['version']))
  (ROOT/'.local/flow-model-update-ui.json').write_text(json.dumps(dict(flow=uiid,model=mid,fixtures=str(fx.path.with_suffix('.registered.json')))), 'utf8')
  success=True
 finally:
  if not(success and '--keep-ui' in sys.argv):fx.cleanup();check('Exact temporary data cleaned',True)
  call(a,'POST','/api/auth/logout')

if __name__=='__main__':main()
