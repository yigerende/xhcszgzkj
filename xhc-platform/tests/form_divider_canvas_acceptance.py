"""Isolated divider persistence and authorized workflow diagram layout contract."""
import json,uuid,sys
from copy import deepcopy
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
OUT=ROOT/'docs/verification/form-dividers-canvas-20261119';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
 a=login('admin');fx=FixtureCleanup();mid='div_'+uuid.uuid4().hex[:8];fid=mid+'_flow';ok=False
 def req(method,path,body=None,status=200):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:600]);return r.json() if r.content else None
 def field(key,label,typ='text',width=1):return dict(key=key,label=label,type=typ,width=width,required=key=='title',options=[])
 try:
  fields=[field('title','申请标题'),field('amount','金额','money'),field('notes','业务说明','textarea',2),field('items','明细表','subtable',2)]
  fields[-1]['config']=dict(fields=[field('item','项目名称'),field('qty','数量','number'),field('price','单价','money')])
  dividers=[dict(id='d1',title='基本信息',style='tab',tone='blue',before='title'),dict(id='d2',title='业务信息',description='请填写申请内容与明细',style='bar',tone='teal',before='notes'),dict(id='d3',title='申请明细',style='line',tone='blue',before='items')]
  schema=dict(titleField='title',columns=2,fields=fields,presentation=dict(columns=2,horizontalPadding=24,mobileHorizontalPadding=12,dividers=dividers))
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 分隔标题验收',description='隔离验证',categoryId=req('GET','/admin/models/crm_approval')['category_id'],schema=schema));fx.register('models',mid)
  m=req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']));check('Published model preserves divider metadata without creating data fields',m['schema']['presentation']['dividers']==dividers and len(m['schema']['fields'])==4)
  invalid=deepcopy(schema);invalid['presentation']['dividers'][0]['before']='missing'
  req('PUT','/admin/models/'+mid,dict(name=m['name'],description=m['description'],version=m['version'],schema=invalid),400)
  check('Invalid divider anchor rejected atomically',req('GET','/admin/models/'+mid)['version']==m['version'])
  def node(id,name):return dict(id=id,name=name,kind='APPROVAL',approver=dict(type='EVERYONE' if id=='napplication' else 'APPLICANT',id='',includeDescendants=False),fields={f['key']:'EDIT' for f in fields},condition=None,before=[],after=[])
  layout=dict(nodes=dict(napplication=dict(x=40,y=60),nreview=dict(x=380,y=60),narchive=dict(x=720,y=60)),edges={'route_napplication_nreview':dict(x=330,y=105)},anchors={'route_napplication_nreview':dict(from_=dict(side='right',offset=.5),to=dict(side='left',offset=.5))})
  layout['anchors']['route_napplication_nreview']['from']=layout['anchors']['route_napplication_nreview'].pop('from_')
  definition=dict(modelId=mid,modelVersion=1,application=node('napplication','发起申请'),archive=node('narchive','归档'),nodes=[node('nreview','业务审核')],routing=[dict(node='nreview')],layout=layout,beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 隔断与横向流程图',categoryId=req('GET','/admin/flow-designs/mk_trade_orders')['category_id'],definition=definition));fx.register('flows',fid);flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
  preview=req('GET','/admin/flow-designs/'+fid+'/document-preview?source=active');check('Inherited workflow form includes model dividers',preview['schema']['presentation']['dividers']==dividers)
  check('Structured design preview returns node bend and anchor positions',preview['graph']['layout']==layout)
  employee=req('POST','/flows/'+fid+'/route-preview',dict(version=1,revision=0,data={}));check('Employee application diagram receives same saved layout',employee['layout']==layout and employee['steps'][0]['id']=='nreview')
  data=dict(title='TEMP 隔断验收',amount=5,notes='样式不改变业务数据',items=[])
  rec=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,workflow=dict(id=fid,version=1,revision=0)));fx.register('records',rec['id'])
  run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));fx.register('runs',run['id'])
  check('Record contains only real data fields',set(req('GET','/flows/runs/'+run['id'])['data'])==set(data))
  actual=req('GET','/flows/runs/'+run['id']+'/route-preview');check('In-flight diagram keeps layout and actual approvers',actual['layout']==layout and actual['steps'][0]['state']=='ACTIVE' and bool(actual['steps'][0]['people']))
  config=deepcopy(schema['presentation']);config['dividers'][0]['title']='审核信息';config['mobileLayout']=dict(dividers=[dict(id='dmobile',title='手机审核',style='band',tone='violet',before='title')])
  d=deepcopy(flow['definition']);d['nodes'][0]['formView']=dict(mode='CUSTOM',config=config)
  flow=req('POST','/admin/flow-designs/'+fid+'/current-config',dict(version=flow['version'],targetVersion=1,activeVersion=1,name=flow['name'],definition=d))
  detail=req('GET','/flows/runs/'+run['id']);check('Node divider changes apply to current running version with separate mobile layout',detail['schema']['presentation']['dividers'][0]['title']=='审核信息' and detail['schema']['presentation']['mobileLayout']['dividers'][0]['title']=='手机审核' and flow['published_version']==1)
  req('POST','/flows/runs/'+run['id']+'/decision',dict(version=detail['version'],recordVersion=detail['recordVersion'],taskId=detail['taskId'],decision='APPROVE',patch={},comment='隔断展示不影响审批'))
  check('Workflow still completes with visual dividers',req('GET','/flows/runs/'+run['id'])['status']=='APPROVED')
  (ROOT/'.local/form-divider-ui.json').write_text(json.dumps(dict(model=mid,flow=fid,fixtures=str(fx.path.with_suffix('.registered.json')))), 'utf8');ok=True
 finally:
  if not(ok and '--keep-ui' in sys.argv):fx.cleanup();check('Temporary fixtures cleaned',True)
  call(a,'POST','/api/auth/logout')
if __name__=='__main__':main()
