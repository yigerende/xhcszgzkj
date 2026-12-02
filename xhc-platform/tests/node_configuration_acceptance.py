"""Node opinions, assignments and version/permission boundaries against isolated PostgreSQL."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='nodecfg_'+tag;fid='nodeflow_'+tag;saved={};runs=[]
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}))
  if r.status_code!=status:print(path,r.status_code,r.text[:400],flush=True)
  check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 def grant(id,keep=False):
  p='/api/admin/access/resources/'+id;x=req('GET',p)
  if keep:saved[id]=x
  req('PUT',p,{**x['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False),dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
 def field(k,t='text',options=None):return dict(key=k,label=k,type=t,width=1,required=k=='title',options=options or [])
 schema=dict(titleField='title',columns=2,fields=[field('title'),field('state','select',['待审','审核中','已通过']),field('memo'),field('amount','money')])
 def opinion(**kw):return dict(required='ALL',hideHistory=False,visibleNodes=[],hidePeer=False,placeholder='请输入核查意见',phrases=['核查无误','请补充说明'],**kw)
 def node(id,user='admin'):return dict(id=id,name=id,approver=dict(type='USER',id=user,includeDescendants=False),condition=None,fields={f['key']:'EDIT' for f in schema['fields']},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
 app=node('napplication');app['approver']=dict(type='APPLICANT',id='',includeDescendants=False);app['opinion']=opinion()
 archive=deepcopy(app);archive['id']='narchive';archive['name']='归档';archive['opinion']['hideHistory']=True
 first=node('nreview');first['approvalMode']='ALL';first['approverPolicy']={'additionalSources':[dict(type='USER',id='employee',includeDescendants=False)],'self':'ALLOW'};first['opinion']=opinion();first['opinion']['hidePeer']=True
 first['assignments']={'before':[dict(target='state',value='审核中'),dict(target='memo',source='title')],'after':[dict(target='state',value='已通过')]}
 last=node('nfinal');last['opinion']=opinion();last['opinion']['visibleNodes']=['napplication']
 d=dict(modelId=mid,modelVersion=1,nodes=[first,last],application=app,archive=archive,routing=[{'node':'nreview'},{'node':'nfinal'}],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 def detail(run,session=a,task=None):return req('GET','/api/flows/runs/'+run['id']+('?taskId='+task if task else ''),session=session)
 def decide(run,user=a,decision='APPROVE',comment='核查无误',status=200):
  v=detail(run,user);return req('POST','/api/flows/runs/'+run['id']+'/decision',dict(version=v['version'],recordVersion=v['recordVersion'],taskId=v['taskId'],decision=decision,comment=comment,patch={}),user,status)
 def create():return req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':'节点配置验收 '+tag,'state':'待审','amount':30}),e)
 def start(record,comment='申请说明',status=200,version=1):
  r=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=version,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4()),comment=comment),e,status)
  if status==200:runs.append(r)
  return r
 try:
  for id in ['workflow:tasks','workflow:approve']:grant(id,True)
  req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=mid,name='节点配置验收 '+tag,description='隔离验收非真实业务',schema=schema));req('POST','/api/admin/models/'+mid+'/publish',dict(version=1))
  for op in ['read','create','edit']:grant('model:'+mid+':'+op)
  flow=req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='节点配置验收 '+tag,definition=d));flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']));grant('flow:'+fid+':start')
  check('start schema exposes opinion config',req('GET',f'/api/flows/{fid}/start-schema?version=1',session=e)['workflowOpinion']['required']=='ALL')
  record=create();start(record,'',400);check('missing submission opinion leaves no workflow',sql('SELECT count(*) FROM workflow_run WHERE record_id='+literal(record['id']))=='0')
  run=start(record);v=detail(run);check('node pre assignments run before tasks',v['data']['state']=='审核中' and v['data']['memo']=='节点配置验收 '+tag)
  check('submission opinion persisted and not an approval decision',v['history'][0]['decision']=='SUBMIT' and v['history'][0]['comment']=='申请说明' and detail(run,e)['canWithdraw'])
  decide(run,comment='',status=400);decide(run,comment='管理员私密意见');peer=detail(run,e)
  check('peer opinion redacted in API',all(x['comment']=='' and x.get('commentHidden') for x in peer['history'] if x['actor']=='admin'))
  forged=detail(run,e,'nonexistent-task');check('applicant cannot bypass peer rule with task ID',all(not x['comment'] for x in forged['history'] if x['actor']=='admin'))
  printed=req('GET','/api/flows/runs/'+run['id']+'/print',session=e);check('print redacts same opinions',all(not x['comment'] for x in printed['history'] if x['actor']=='admin'))
  decide(run,e,comment='员工私密意见');final=detail(run)
  check('post assignments wait for all approvers',final['data']['state']=='已通过' and final['nodeName']=='nfinal')
  check('node history selection keeps only configured comments',all(not x['comment'] for x in final['history'] if x['node_id']=='nreview') and final['history'][0]['comment']=='申请说明')
  decide(run);arch=detail(run,e);check('archive hides historical opinion bodies',arch['status']=='APPROVED' and all(not h['comment'] for h in arch['history']))
  check('raw opinion evidence retained',int(sql('SELECT count(*) FROM workflow_decision WHERE run_id='+literal(run['id'])+" AND comment<>''"))==4)
  # Snapshot copies cannot re-expose a participant's hidden peer opinion.
  rec=req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':'抄送意见隔离 '+tag,'state':'待审'}))
  copied=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4()),comment='管理员发起'));runs.append(copied)
  decide(copied,comment='抄送不能泄露的同节点意见');sender=detail(copied)
  req('POST','/api/flows/runs/'+copied['id']+'/copy',dict(version=sender['version'],recordVersion=sender['recordVersion'],taskId=sender['taskId'],recipient='employee',reason='意见隔离验收'))
  decide(copied,e);snapshot=detail(copied,e)
  check('copy recipient cannot bypass peer privacy',snapshot.get('copied') and all(not h['comment'] for h in snapshot['history'] if h['node_id']=='nreview' and h['actor']=='admin'))
  decide(copied,decision='REJECT')
  badscope=deepcopy(d);badscope['nodes'][0]['opinion']['visibleNodes']=['nmissing']
  req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id='badscope_'+tag,name='非法意见范围验收',definition=badscope),status=400)
  # Invalid fixed dropdown value is rejected when validating configuration.
  bad=deepcopy(d);bad['nodes'][0]['assignments']['before'][0]['value']='伪造选项'
  req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id='badnode_'+tag,name='非法选项验收',definition=bad),status=400)
  # Required resubmission, return and all-or-nothing node assignment permissions.
  run=start(create());decide(run,decision='RETURN',comment='请补充');returned=detail(run,e)
  req('POST','/api/flows/runs/'+run['id']+'/resubmit',dict(version=returned['version'],recordVersion=returned['recordVersion'],comment=''),e,400)
  req('POST','/api/flows/runs/'+run['id']+'/resubmit',dict(version=returned['version'],recordVersion=returned['recordVersion'],comment='已补充说明'),e);decide(run,decision='REJECT')
  changed=deepcopy(d);changed['nodes'][0]['fields']['state']='READ';draft=req('PUT','/api/admin/flow-designs/'+fid,dict(version=flow['version'],name='只读字段赋值拦截',definition=changed));flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=draft['version']))
  record=create();start(record,status=403,version=flow['published_version']);check('assignment denial rolls back workflow and data',sql('SELECT count(*) FROM workflow_run WHERE record_id='+literal(record['id']))=='0' and req('GET','/api/models/'+mid+'/records/'+record['id'],session=e)['data']['state']=='待审')
  check('assignment audit omits field values',int(sql("SELECT count(*) FROM audit_event WHERE action='flow:assign' AND stage='BUSINESS'"))>=2)
 finally:
  for run in runs:
   v=call(a,'GET','/api/flows/runs/'+run['id'])
   if v.status_code==200 and v.json().get('canApprove'):decide(run,decision='REJECT')
  for id,old in saved.items():now=req('GET','/api/admin/access/resources/'+id);req('PUT','/api/admin/access/resources/'+id,{**now['resource'],'rules':old['rules']})
  out=ROOT/'docs/verification/node-configuration';out.mkdir(parents=True,exist_ok=True);(out/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
