"""Real database acceptance for structured routes, data links, files and location. Local only."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
 check('isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];saved={};runs=[]
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}))
  if r.status_code!=status:print(r.status_code,r.text[:500],flush=True)
  check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 def grant(id,enabled=True,preserve=False):
  path='/api/admin/access/resources/'+id;x=req('GET',path)
  if preserve:saved.setdefault(id,x)
  rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]
  if enabled:rules.append(dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False))
  req('PUT',path,{**x['resource'],'rules':rules})
 def field(key,t='text',**kw):return dict(key=key,label=key,type=t,width=1,required=key=='title',options=[],**kw)
 def model(prefix,schema):
  id=prefix+'_'+tag;req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=id,name='联动分支验收 '+id,description='隔离功能验收，非真实业务',schema=schema));req('POST','/api/admin/models/'+id+'/publish',{'version':1})
  for op in ['read','create','edit','delete']:grant('model:'+id+':'+op)
  return id
 def create(id,data,status=200,session=e,**kw):return req('POST','/api/models/'+id+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,**kw),session,status)
 def link(id,trigger,source,matches,mappings,**kw):return dict(id=id,name=id,trigger=trigger,source=source,matches=[dict(source=s,field=f) for s,f in matches],mappings=[dict(source=s,target=t) for s,t in mappings],conditions=[],match='ALL',empty='CLEAR',multiple='ERROR',**kw)
 def resolve(id,data,changed,status=200,session=e,**kw):return req('POST','/api/form-links/resolve',dict(modelId=id,modelVersion=1,data=data,changed=changed,**kw),session,status)
 def detail(run,task=None,session=a):return req('GET','/api/flows/runs/'+run['id']+('?taskId='+task if task else ''),session=session)
 def decide(run,decision='APPROVE',task=None,session=a,patch=None):
  r=detail(run,task,session);return req('POST','/api/flows/runs/'+r['id']+'/decision',dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision=decision,comment='隔离分支验收',patch=patch or {}),session)
 def branch(id,steps,conditions=None,default=False):return dict(id=id,name=id,steps=steps,conditions=conditions or [],default=default,match='ALL')
 try:
  grant('workflow:tasks',True,True);grant('workflow:approve',True,True)
  org=req('GET','/api/auth/me',session=e)['orgId']
  source=model('linksource',dict(titleField='title',fields=[field('title'),field('person','person'),field('code'),field('cost','money'),field('files','attachment')]))
  uploaded=call(e,'POST','/api/files',files={'file':('link-'+tag+'.txt',b'linked-file-fixture','text/plain')});check('attachment uploaded',uploaded.status_code==200);file=uploaded.json()
  src=create(source,dict(title='联动来源',person=dict(id='employee',label='employee'),code='A',cost=12.5,files=[dict(id=file['id'],label=file.get('label',file.get('name','file')))]))
  foreign=create(source,dict(title='无权访问的来源',code='PRIVATE',cost=900),session=a)
  directory=link('directory','person',{'type':'DIRECTORY'},[('id','person')],[('department','dept'),('position_names','positions')])
  lookup=link('lookup','code',dict(type='MODEL',modelId=source,version=1),[('code','code')],[('cost','cost'),('files','files')])
  schema=dict(titleField='title',fields=[field('title'),field('person','person'),field('dept','department'),field('positions'),field('code'),field('cost','money'),field('files','attachment'),field('place','location')],presentation={'dataLinks':[directory,lookup]})
  mid=model('linktarget',schema)
  base=dict(title='联动验收',person=dict(id='employee',label='伪造名称'),code='A')
  preview=resolve(mid,base,['person','code']);check('directory resolves department',preview['patch']['dept']['id']==org);check('ledger and attachment resolved',preview['patch']['cost']==12.5 and preview['fileRecords'][file['id']]==src['id'])
  loc=dict(latitude=22.543096,longitude=114.057865,accuracy=20,capturedAt='2026-10-22T10:00:00Z',address='模拟定位验收')
  r=create(mid,{**base,'cost':999,'place':loc});check('save rederives untrusted values',r['data']['cost']==12.5 and r['data']['dept']['id']==org);check('location stored',r['data']['place']==loc)
  check('linked file downloadable',call(e,'GET','/api/files/'+file['id']+'?record='+r['id']).content==b'linked-file-fixture')
  create(mid,{**base,'place':{**loc,'latitude':91}},400);create(mid,{**base,'place':{**loc,'capturedAt':'invalid'}},400)
  check('unknown record scope gives no data',resolve(mid,{'code':'PRIVATE'},['code'])['patch'].get('cost') is None)
  duplicate=create(source,dict(title='重复匹配',code='A',cost=25));resolve(mid,base,['code'],400);create(mid,base,400)
  req('POST','/api/models/'+source+'/records/'+duplicate['id']+'/archive',{'version':duplicate['version']},e)
  policy=req('POST','/api/admin/model-security/'+source+'/fields',{'field':'cost'});grant(policy['read_resource'],False);resolve(mid,base,['code'],403);grant(policy['read_resource'])
  target_policy=req('POST','/api/admin/model-security/'+mid+'/fields',{'field':'cost'});grant(target_policy['write_resource'],False);resolve(mid,base,['code'],403);create(mid,base,403);grant(target_policy['write_resource'])
  grant('model:'+source+':read',False);resolve(mid,base,['code'],403)
  r=req('PUT','/api/models/'+mid+'/records/'+r['id'],dict(version=r['version'],data={**r['data'],'title':'保留联动历史快照'}),e);check('unchanged lookup keeps snapshot after revoke',r['data']['cost']==12.5)
  grant('model:'+source+':read')
  r=req('PUT','/api/models/'+mid+'/records/'+r['id'],dict(version=r['version'],data={**r['data'],'person':None,'code':''}),e);check('clear trigger clears mapped fields',r['data']['dept'] is None and r['data']['files'] is None and r['data']['cost'] is None)
  cycle=deepcopy(schema);cycle['presentation']['dataLinks'].append(link('cycle','dept',{'type':'DIRECTORY'},[('id','dept')],[('id','code')]))
  # Explicit cycle code -> cost -> code (different sources) is rejected before publication.
  cycle['presentation']['dataLinks']=[link('one','code',dict(type='MODEL',modelId=source,version=1),[('code','code')],[('cost','cost')]),link('two','cost',dict(type='MODEL',modelId=source,version=1),[('cost','cost')],[('code','code')])]
  req('POST','/api/admin/models',dict(categoryId=category_id('models'),id='cycle_'+tag,name='无效循环',description='',schema=cycle),status=400)
  # Arbitrary fields, conditional mappings, multiple results and cross-owner attachments.
  person_schema=deepcopy(schema);person_schema['presentation']['dataLinks']=[link('personmatch','person',dict(type='MODEL',modelId=source,version=1),[('person','person')],[('cost','cost'),('files','files')])]
  person_model=model('personmatch',person_schema);person_record=create(person_model,dict(title='按任意人员列匹配台账',person=dict(id='employee',label='忽略标签')));check('person object matches ledger column by ID',person_record['data']['cost']==12.5 and person_record['data']['files'][0]['id']==file['id'])
  second=create(source,dict(title='编号最新',code='A',cost=25))
  generic=deepcopy(schema);generic['fields'] += [field('mirror'),field('gate','boolean')];generic['presentation']['dataLinks']=[deepcopy(lookup)]
  generic['presentation']['dataLinks'][0]['multiple']='FIRST';generic['presentation']['dataLinks'][0]['conditions']=[dict(field='gate',op='EQ',value=True)]
  generic['presentation']['dataLinks'].append(link('chain','cost',dict(type='MODEL',modelId=source,version=1),[('cost','cost')],[('title','mirror')]))
  gid=model('generic',generic);gr=create(gid,dict(title='任意字段链式',code='A',gate=True));check('FIRST and chained lookup',gr['data']['cost']==25 and gr['data']['mirror']=='编号最新')
  cleared=resolve(gid,dict(title='条件变化',code='A',gate=False,cost=25,mirror='编号最新'),['gate']);check('condition change propagates clearing',cleared['patch']['cost'] is None and cleared['patch']['mirror'] is None)
  alt=deepcopy(generic);alt['presentation']['dataLinks']=[]
  for name,expected,gate in [('rulea',12.5,True),('ruleb',25,False)]:
   l=link(name,'gate',dict(type='MODEL',modelId=source,version=1),[('code','code'),('cost','probe')],[('title','mirror')]);l['conditions']=[dict(field='gate',op='EQ',value=gate)];l['empty']='KEEP';alt['presentation']['dataLinks'].append(l)
  alt['fields'].append(field('probe','money'));aid=model('alternate',alt);ar=create(aid,dict(title='同一目标按条件带出',code='A',gate=True,probe=12.5));check('conditional arbitrary mappings',ar['data']['mirror']=='联动来源')
  ar=req('PUT','/api/models/'+aid+'/records/'+ar['id'],dict(version=ar['version'],data={**ar['data'],'gate':False,'probe':25}),e);check('second conditional rule same target',ar['data']['mirror']=='编号最新')
  req('POST','/api/models/'+source+'/records/'+second['id']+'/archive',{'version':second['version']},e)
  admin_upload=call(a,'POST','/api/files',files={'file':('shared-'+tag+'.txt',b'cross-owner-file','text/plain')});check('shared file uploaded',admin_upload.status_code==200);admin_file=admin_upload.json()
  shared=create(source,dict(title='共享来源',code='SHARED',cost=50,files=[admin_file]),session=a)
  scope=req('POST','/api/admin/model-security/'+source+'/scopes',dict(operation='read',scope='ALL'))['resourceId'];grant(scope)
  cross=create(mid,dict(title='跨人员文件带出',code='SHARED',files=[dict(id=admin_file['id'],label='伪造标签')]));check('cross-owner mapped attachment canonical',cross['data']['files']==[admin_file]);check('source and saved copy download',call(e,'GET','/api/files/'+admin_file['id']+'?record='+cross['id']).content==b'cross-owner-file')
  create(mid,dict(title='未经联动的文件引用',files=[admin_file]),400)
  grant(scope,False);resolve(mid,dict(code='SHARED'),['code']);check('saved attachment snapshot survives source scope revocation',call(e,'GET','/api/files/'+admin_file['id']+'?record='+cross['id']).status_code==200)
  # Structured Flowable routes and terminal templates.
  fschema=dict(titleField='title',fields=[field('title'),field('amount','money'),field('memo'),field('person','person'),field('dept','department'),field('positions')])
  fm=model('route',fschema)
  def node(id,kind='APPROVAL',user='admin'):return dict(id=id,name=id,kind=kind,approver=dict(type='USER',id=user,includeDescendants=False),fields={f['key']:'EDIT' for f in fschema['fields']},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
  def terminal(key):
   n=node('n'+key);n['approver']=dict(type='APPLICANT',id='',includeDescendants=False);n['formView']=dict(mode='CUSTOM',config={'title':'申请模板' if key=='application' else '归档模板','dataLinks':[directory] if key=='application' else []});return n
  nodes=[node('nhigh'),node('nlow'),node('nhandle','HANDLE'),node('ncopy','COPY','employee')]
  d=dict(modelId=fm,modelVersion=1,nodes=nodes,beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],application=terminal('application'),archive=terminal('archive'),routing=[dict(id='gchoose',type='CONDITION',branches=[branch('bhigh',[{'node':'nhigh'}],[dict(field='amount',op='GE',value=100)]),branch('blow',[{'node':'nlow'}],default=True)]),{'node':'nhandle'},{'node':'ncopy'}])
  fid='routing_'+tag;flow=req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='分支流程验收 '+tag,definition=d));flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']});grant('flow:'+fid+':start')
  check('application schema endpoint',req('GET',f'/api/flows/{fid}/start-schema?version=1',session=e)['presentation']['title']=='申请模板')
  check('application link context',resolve(fm,{'person':{'id':'employee','label':'employee'}},['person'],workflowId=fid,workflowVersion=1)['patch']['dept']['id']==org)
  application_record=create(fm,dict(title='申请上下文联动',person=dict(id='employee',label='employee')),workflow=dict(id=fid,version=1,revision=0))
  check('application rules used on save',application_record['data']['dept']['id']==org and application_record['schema']['presentation']['title']=='申请模板')
  def start(amount=200):
   record=create(fm,dict(title='分支验收 '+tag,amount=amount,memo='initial'))
   run=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=flow['published_version'],recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())),e);runs.append(run);return run
  def publish():
   nonlocal flow
   flow=req('PUT','/api/admin/flow-designs/'+fid,dict(version=flow['version'],name='分支流程验收 '+tag,definition=d));flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']})
  for amount,expected in [(200,'nhigh'),(10,'nlow')]:
   run=start(amount);check('condition picks '+expected,detail(run)['nodeName']==expected);decide(run);check('handler node is executable',detail(run)['nodeKind']=='HANDLE');decide(run);done=detail(run,session=e);check('archive template displayed',done['status']=='APPROVED' and done['schema']['presentation']['title']=='归档模板');check('copy node persisted',sql('SELECT count(*) FROM workflow_copy WHERE run_id='+literal(run['id']))=='1')
  d['nodes']=[node('nleft'),node('nright')];d['routing']=[dict(id='gparallel',type='PARALLEL',branches=[branch('bleft',[{'node':'nleft'}]),branch('bright',[{'node':'nright'}])])];publish()
  run=start();view=detail(run);check('parallel creates real sibling tasks',len(view['activeTasks'])==2);decide(run,task=view['activeTasks'][0]['taskId']);check('join waits for second branch',detail(run)['status']=='PENDING' and len(detail(run)['activeTasks'])==1);decide(run);check('join completes once',detail(run,session=e)['status']=='APPROVED')
  for partial in [False,True]:
   run=start()
   if partial:decide(run)
   decide(run,'RETURN');back=detail(run,session=e);check('parallel return cancels all including waiting join '+str(partial),back['status']=='RETURNED' and len(back['activeTasks'])==1)
   req('POST','/api/flows/runs/'+run['id']+'/resubmit',dict(version=back['version'],recordVersion=back['recordVersion']),e);check('resubmit rebuilds branches',len(detail(run)['activeTasks'])==2);decide(run,'REJECT')
  d['nodes'][0]['approvalMode']='ALL';d['nodes'][0]['approverPolicy']={'additionalSources':[dict(type='USER',id='employee',includeDescendants=False)],'self':'ALLOW'};publish()
  run=start();check('parallel and multi-instance coexist',len(detail(run)['activeTasks'])==3);decide(run,'RETURN');back=detail(run,session=e);check('MI parallel return leaves one revision',len(back['activeTasks'])==1);req('POST','/api/flows/runs/'+run['id']+'/resubmit',dict(version=back['version'],recordVersion=back['recordVersion']),e);check('MI branches resume',len(detail(run)['activeTasks'])==3);decide(run,'REJECT')
  run=start();old_version=flow['published_version'];old_definition=deepcopy(d)
  d['nodes'][1]['approver']=dict(type='FORM_PERSON',id='',field='person',includeDescendants=False)
  flow=req('PUT','/api/admin/flow-designs/'+fid,dict(version=flow['version'],name='分支无审批人预检',definition=d))
  impact=req('POST','/api/admin/flow-designs/'+fid+'/revision-preview',dict(version=flow['version'],targetVersion=old_version))
  check('revision checks empty candidates in every parallel branch',not impact['compatible'])
  req('POST','/api/admin/flow-designs/'+fid+'/revise',dict(version=flow['version'],targetVersion=old_version,token=impact['token'],reason='应拒绝无候选人的分支修订'),status=409)
  check('blocked revision preserves sibling tasks',len(detail(run)['activeTasks'])==3)
  d=deepcopy(old_definition);d['nodes'][1]['name']='修订节点';draft=req('PUT','/api/admin/flow-designs/'+fid,dict(version=flow['version'],name='分支修订',definition=d));impact=req('POST','/api/admin/flow-designs/'+fid+'/revision-preview',dict(version=draft['version'],targetVersion=old_version));check('parallel compatible revision',impact['compatible']);flow=req('POST','/api/admin/flow-designs/'+fid+'/revise',dict(version=draft['version'],targetVersion=old_version,token=impact['token'],reason='分支节点改名验收'));check('each task retains its own node',set(t['nodeName'] for t in detail(run)['activeTasks'])=={'nleft','修订节点'})
  d['routing'][0]['branches'].reverse();draft=req('PUT','/api/admin/flow-designs/'+fid,dict(version=flow['version'],name='分支结构变更',definition=d));impact=req('POST','/api/admin/flow-designs/'+fid+'/revision-preview',dict(version=draft['version'],targetVersion=old_version));check('incompatible route revision blocked',not impact['compatible']);flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':draft['version']});check('new version keeps running instance pinned',detail(run)['workflow_version']==old_version);decide(run,'REJECT')
  # Node hooks at all three core node types use actual versioned domain actions.
  def hook(name,value):
   id='hook_'+name+'_'+tag;action=req('POST','/api/admin/business-actions',dict(id=id,name='节点接口验收 '+name,modelId=fm,modelVersion=1,definition=dict(type='SET_FIELDS',placement='HOOK',fields={'memo':{'value':value}})));req('POST','/api/admin/business-actions/'+id+'/publish',dict(version=action['version']));grant('action:'+id+':execute');return dict(id=id,version=1)
  d['nodes']=[node('nordered')];d['routing']=[{'node':'nordered'}]
  d['application']['hooks']=dict(before=[hook('applicationpre','申请前')],after=[hook('applicationpost','申请后')]);d['nodes'][0]['hooks']=dict(before=[hook('nodepre','审批前')],after=[hook('nodepost','审批后')]);d['archive']['hooks']=dict(before=[hook('archivepre','归档前')],after=[hook('archivepost','归档后')]);publish()
  run=start();check('application hooks before approval entry',detail(run)['data']['memo']=='审批前');decide(run);completed=detail(run,session=e);check('archive hooks after approval completion',completed['data']['memo']=='归档后')
  action_order=json.loads(sql("SELECT json_agg(x.action_id ORDER BY x.created_at,x.id) FROM business_action_execution x WHERE x.record_id="+literal(run['record_id'])))
  check('all six hooks execute once',len(action_order)==6 and len(set(action_order))==6)
  check('application and archive internal actions retained',sql("SELECT count(*) FROM workflow_action_execution WHERE run_id="+literal(run['id'])+" AND node_id IN ('napplication','narchive')")=='4')
  check('route selection audited',int(sql("SELECT count(*) FROM audit_event WHERE action='flow:branch' AND stage='BUSINESS'"))>=2)
  (ROOT/'.local/routing-linkage-fixture.json').write_text(json.dumps(dict(model=mid,source=source,flow=fid,flowModel=fm,tag=tag)),encoding='utf-8')
 finally:
  for run in runs:
   response=call(a,'GET','/api/flows/runs/'+run['id'])
   if response.status_code==200 and response.json().get('canApprove'):decide(run,'REJECT')
  for id,x in saved.items():
   now=req('GET','/api/admin/access/resources/'+id);req('PUT','/api/admin/access/resources/'+id,{**now['resource'],'rules':x['rules']})
  out=ROOT/'docs/verification/routing-linkage';out.mkdir(parents=True,exist_ok=True);(out/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
