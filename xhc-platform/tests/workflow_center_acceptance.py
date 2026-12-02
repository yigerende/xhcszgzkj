"""V23: real PostgreSQL pagination, handled snapshots, previews and nested menus. Local only."""
import json,uuid,time
from category_fixtures import category_id
from smoke import ROOT,call,login,check,checks
from audit import sql,literal,events

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag='center_'+uuid.uuid4().hex[:8];saved={};menus=[];runs=[];timings=[]
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}))
  if r.status_code!=status:raise AssertionError((method,path,r.status_code,r.text[:300]))
  return r.json()
 def grant(id,employee=True,preserve=False):
  p='/api/admin/access/resources/'+id;x=req('GET',p)
  if preserve:saved.setdefault(id,x)
  rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]
  if employee:rules.append(dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False))
  req('PUT',p,{**x['resource'],'rules':rules})
 def paged(path,identity='id'):
  r=req('GET',path);assert len(r['items'])<=10
  if 'snapshot' in r:path+=('&' if '?' in path else '?')+'snapshot='+str(r['snapshot'])+'&from='+r['from']+'&to='+r['to']
  for size in [10,50,100,1000]:
   start=time.perf_counter();x=req('GET',path+('&' if '?' in path else '?')+'pageSize='+str(size));timings.append(dict(path=path,size=size,ms=round((time.perf_counter()-start)*1000,2)));assert len(x['items'])<=size and x['total']==r['total']
  for size in [0,20,1001]:req('GET',path+('&' if '?' in path else '?')+'pageSize='+str(size),status=400)
  req('GET',path+('&' if '?' in path else '?')+'page=0',status=400)
  if r['total']>10:
   x=req('GET',path+('&' if '?' in path else '?')+'page=2');assert not set(str(v.get(identity)) for v in r['items'])&set(str(v.get(identity)) for v in x['items'])
  check('Database pages and allowed sizes: '+path,True)
 try:
  for k,key in [('models','id'),('flows','id'),('browsers','id'),('users','username'),('access-users','username'),('positions','id'),('roles','code'),('relations-users','username'),('relations-departments','id'),('connectors','id'),('connector-jobs','id'),('extensions','id'),('message-rules','event'),('resources','id')]:paged('/api/admin/lists/'+k,key)
  for p,key in [('/api/admin/menus/page','id'),('/api/flows/inbox?mode=mine','id'),('/api/flows/inbox?mode=tasks','taskId'),('/api/flows/inbox?mode=handled','decisionId'),('/api/flows/inbox?mode=copies','id'),('/api/workflow/inbox','id'),('/api/messages','id'),('/api/admin/messages','id'),('/api/directory/page','id'),('/api/admin/audit/events','id')]:paged(p,key)
  check('Non-admin denied paged management data',call(e,'GET','/api/admin/lists/users').status_code==403)
  # Arbitrary depth, root/child moves, cycle detection, AND authorization and page ancestors.
  parent=None
  for depth in range(6):
   m=req('POST','/api/admin/menus',dict(name=tag+'层级'+str(depth),kind='SIDE_MENU' if parent else 'TOP_MENU',parentId=parent,pageKey='workspace',icon='grid',sortOrder=9000,enabled=True,minLevel=0,description='V23 隔离菜单验收'))
   menus.append(m['id']);grant(m['id']);parent=m['id'];m=req('GET','/api/admin/menus/'+m['id'])
  check('Six-level navigation resolves for existing session',call(e,'GET','/api/navigation/resolve',params={'path':m['path']}).status_code==200)
  result=req('GET','/api/admin/menus/page?q='+tag+'层级5');check('Menu pagination includes ancestor context',result['total']==1 and len(result['items'])==1 and len(result['ancestors'])==5)
  grant(menus[2],False);check('Intermediate ancestor revocation is immediate',call(e,'GET','/api/navigation/resolve',params={'path':m['path']}).status_code==403);grant(menus[2])
  def move(id,parent,status=200):
   snapshot=req('GET','/api/admin/menus');return req('POST','/api/admin/menus/move',dict(id=id,parentId=parent,beforeId=None,versions=[dict(id=m['id'],version=m['version']) for m in snapshot]),status=status)
  move(menus[0],menus[-1],400);move(menus[1],None);move(menus[1],menus[0]);check('Deep subtree moves preserve routes and reject cycles',call(e,'GET','/api/navigation/resolve',params={'path':m['path']}).status_code==200)
  # A model with real attachments and a condition/parallel approval graph.
  mid=tag;fid=tag;schema=dict(titleField='title',fields=[dict(key=k,label=k,type=t,required=k=='title',width=1,options=[]) for k,t in [('title','text'),('amount','money'),('secret','text'),('files','attachment')]])
  req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=mid,name='流程中心验收 '+tag,description='隔离验收数据，非真实业务',schema=schema));req('POST','/api/admin/models/'+mid+'/publish',dict(version=1))
  for op in ['read','create','edit']:grant('model:'+mid+':'+op)
  def node(id):return dict(id=id,name={'nreview':'部门审批','nhigh':'大额复核','nlow':'普通复核','nfinal':'最终审批'}[id],approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={'title':'READ','amount':'EDIT','secret':'HIDDEN','files':'READ'},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
  def branch(id,steps,conditions=None,default=False):return dict(id=id,name=id,steps=steps,conditions=conditions or [],default=default,match='ALL')
  d=dict(modelId=mid,modelVersion=1,nodes=[node(x) for x in ['nreview','nhigh','nlow','nfinal']],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],routing=[{'node':'nreview'},dict(id='gchoose',type='CONDITION',branches=[branch('bhigh',[{'node':'nhigh'}],[dict(field='amount',op='GE',value=100)]),branch('blow',[{'node':'nlow'}],default=True)]),{'node':'nfinal'}])
  flow=req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='审批流预览 '+tag,definition=d));req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']));grant('flow:'+fid+':start')
  before=sql('SELECT count(*) FROM workflow_run');preview=req('POST','/api/flows/'+fid+'/route-preview',dict(version=1,revision=0,data={'title':'测试','amount':200}),e)
  check('Preview resolves names and conditional path without starting a run',preview['steps'][0]['people'][0]['id']=='admin' and preview['steps'][1]['branches'][0]['state']=='EXPECTED' and before==sql('SELECT count(*) FROM workflow_run'))
  preview=req('POST','/api/flows/'+fid+'/route-preview',dict(version=1,revision=0,data={'title':'测试'}),e);check('Missing routing value remains unresolved',preview['steps'][1]['branches'][0]['state']=='UNRESOLVED')
  file=call(e,'POST','/api/files',files={'file':('v23.txt',b'handled attachment fixture','text/plain')}).json()
  record=req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':tag,'amount':200,'secret':'HIDDEN-'+tag,'files':[file]}),e)
  run=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())),e);runs.append(run['id']);path='/api/flows/runs/'+run['id']
  graph=req('GET',path+'/route-preview');check('Active graph uses actual task candidates',graph['steps'][0]['state']=='ACTIVE' and graph['steps'][0]['actual'])
  last=None
  for i in range(3):
   current=req('GET',path);last=current
   req('POST',path+'/decision',dict(version=current['version'],recordVersion=current['recordVersion'],taskId=current['taskId'],decision='APPROVE',comment='核查意见 '+tag,patch={}))
  req('GET',path,status=404)
  handled=req('GET','/api/flows/inbox?mode=handled&q='+tag);check('Handled is actual decisions only',handled['total']==3 and {x['nodeName'] for x in handled['items']}=={'部门审批','大额复核','最终审批'})
  hid=handled['items'][0]['decisionId'];snapshot=req('GET','/api/flows/handled/'+str(hid));check('Handled snapshot is readonly and hidden fields absent',not snapshot['canApprove'] and all(f.get('readOnly') for f in snapshot['schema']['fields']) and 'HIDDEN-'+tag not in json.dumps(snapshot) and snapshot.get('routeSnapshot'))
  check('Handled attachment downloads through its own authorization',call(a,'GET','/api/files/'+file['id'],params={'decisionId':hid}).content==b'handled attachment fixture')
  req('POST',path+'/decision',dict(version=last['version'],recordVersion=last['recordVersion'],taskId=last['taskId'],decision='APPROVE',comment='',patch={}),status=404)
  for resource in ['menu:handled','workflow:handled']:grant(resource,True,True)
  req('GET','/api/flows/handled/'+str(hid),session=e,status=404);check('Another employee cannot read handled snapshot',True)
  policy=req('POST','/api/admin/model-security/'+mid+'/fields',dict(field='files'))
  rr=req('GET','/api/admin/access/resources/'+policy['read_resource']);req('PUT','/api/admin/access/resources/'+policy['read_resource'],{**rr['resource'],'rules':[]})
  check('Current field revocation redacts old handled data','files' not in req('GET','/api/flows/handled/'+str(hid))['data'])
  check('Current field revocation denies handled file download',call(a,'GET','/api/files/'+file['id'],params={'decisionId':hid}).status_code==404)
  req('PUT','/api/admin/access/resources/'+policy['read_resource'],{**rr['resource'],'version':req('GET','/api/admin/access/resources/'+policy['read_resource'])['resource']['version'],'rules':rr['rules']})
  for kind in ['model-versions','flow-versions','flow-revisions','model-fields','model-scopes']:paged('/api/admin/lists/'+kind+'?id='+mid,'version' if 'version' in kind else 'field_key')
  paged('/api/models/'+mid+'/records')
  response=call(a,'GET','/api/workflow/inbox');check('New pagination routes have explicit audit',all(x['action']!='api:unmapped' for x in events(response)))
  (ROOT/'.local/v23-ui-fixture.json').write_text(json.dumps(dict(model=mid,flow=fid,run=run['id'],decision=hid),indent=2),encoding='utf-8')
 finally:
  for id,x in saved.items():
   current=req('GET','/api/admin/access/resources/'+id);req('PUT','/api/admin/access/resources/'+id,{**x['resource'],'version':current['resource']['version'],'rules':x['rules']})
  for id in reversed(menus):
   m=req('GET','/api/admin/menus/'+id);req('DELETE','/api/admin/menus/'+id+'?version='+str(m['version']))
  output=ROOT/'docs/verification/workflow-center';output.mkdir(parents=True,exist_ok=True)
  (output/'acceptance.json').write_text(json.dumps(dict(checks=checks,timings=timings,fixture=tag,runs=runs),ensure_ascii=False,indent=2),encoding='utf-8')
 print(str(len(checks))+' V23 checks passed',flush=True)

if __name__=='__main__':main()
