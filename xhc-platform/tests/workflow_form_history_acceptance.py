"""Committed form evidence, node snapshots, preview trust and current authorization. Local DB only."""
import json,uuid
from copy import deepcopy
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
from category_fixtures import category_id
from access_fixtures import revoked_role_permission

OUT=ROOT/'docs/verification/workflow-form-history';OUT.mkdir(parents=True,exist_ok=True)
def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='trace_'+tag;fid='traceflow_'+tag;sid='tracescript_'+tag;run=None
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}));check(method+' '+path+' '+str(status),r.status_code==status)
  if r.status_code!=status:raise AssertionError(r.text[:500])
  return r.json()
 def field(key,type='text',**kw):return dict(key=key,label=key,type=type,required=key=='title',width=1,options=[],**kw)
 def event_list(**filters):return req('GET',history+'?pageSize=1000'+''.join('&'+k+'='+str(v) for k,v in filters.items()))
 def event_detail(event):return req('GET',history+'/'+str(event['id']))
 def count():return int(sql('SELECT count(*) FROM workflow_form_event WHERE record_id='+literal(record['id'])))
 try:
  script=req('POST','/api/admin/form-extensions',dict(id=sid,name='追溯脚本验收 '+tag,code='sdk.notify("trace");'))
  req('POST','/api/admin/form-extensions/'+sid+'/publish',dict(version=script['version']))
  fields=[field('title'),field('memo'),field('state','select'),field('person','person'),field('dept','department'),field('secret'),field('files','attachment'),field('lines','subtable',config={'fields':[field('item'),field('qty','number')]})]
  fields[2]['options']=['draft','review','changed','done']
  schema=dict(titleField='title',fields=fields,presentation={'rules':[dict(id='setmemo',name='状态带出说明',conditions=[dict(field='state',op='EQ',value='changed')],match='ALL',effects=[dict(type='SET',field='memo',value='SERVER-'+tag)])],'dataLinks':[dict(id='persondept',name='人员带出部门',trigger='person',source={'type':'DIRECTORY'},matches=[dict(source='id',field='person')],mappings=[dict(source='department',target='dept')],conditions=[],match='ALL',empty='CLEAR',multiple='ERROR')],'events':[dict(event='LOAD',scriptId=sid,version=1)]})
  req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=mid,name='节点表单追溯验收 '+tag,description='隔离验收，非业务',schema=schema));req('POST','/api/admin/models/'+mid+'/publish',dict(version=1))
  def node(id,name):return dict(id=id,name=name,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={f['key']:'HIDDEN' if f['key']=='secret' else 'EDIT' for f in fields},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
  first=node('nfirst','部门审核');first['assignments']=dict(before=[dict(target='state',value='review')],after=[dict(target='state',value='done')]);last=node('nlast','财务复核')
  app=node('napplication','申请');app['fields']['secret']='EDIT';app['approver']=dict(type='APPLICANT',id='',includeDescendants=False)
  archive=deepcopy(app);archive.update(id='narchive',name='归档')
  definition=dict(modelId=mid,modelVersion=1,nodes=[first,last],application=app,archive=archive,routing=[dict(node='nfirst'),dict(node='nlast')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='流程表单留痕 '+tag,definition=definition));req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=1))
  upload=call(a,'POST','/api/files',files={'file':('trace-'+tag+'.txt',b'form trace fixture','text/plain')});assert upload.status_code==200
  attachment=upload.json();record=req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TRACE-'+tag,memo='INITIAL-'+tag,state='draft',person=dict(id='admin',label='ignored'),secret='PRIVATE-'+tag,files=[attachment],lines=[dict(item='A',qty=1),dict(item='B',qty=2)])))
  original=deepcopy(record['data']);record=req('PUT','/api/models/'+mid+'/records/'+record['id'],dict(version=record['version'],data={**record['data'],'memo':None,'files':[],'lines':[dict(item='A',qty=3)]}))
  run=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())))
  history='/api/admin/flow-operations/monitor/'+run['id']+'/form-history'
  rows=event_list();check('Complete since start; node and creation events retained',rows['completeFromStart'] and {'CREATE','CHANGE','START','NODE_ENTER','DATA_LINK'}<={r['kind'] for r in rows['items']})
  clearing=next(event_detail(r) for r in rows['items'] if r['kind']=='CHANGE' and r['node_id']=='napplication' and r['run_id'] is None) if any('run_id' in r for r in rows['items']) else next(event_detail(r) for r in rows['items'] if r['kind']=='CHANGE' and r['node_name']=='申请修改')
  c={f['key']:f for f in clearing['changes']};check('Clear text preserves prior value',c['memo']['before']=='INITIAL-'+tag and c['memo']['after'] is None);check('Deleted rows and edited cells retained',len(c['lines']['before'])==2 and c['lines']['after']==[dict(item='A',qty=3)]);check('Removed attachment reference remains in old snapshot',c['files']['before'][0]['id']==attachment['id'] and c['files']['after']==[])
  entry=event_detail(next(r for r in rows['items'] if r['kind']=='NODE_ENTER' and r['node_id']=='nfirst'));check('Historical node hidden field never returned','secret' not in {f['key'] for f in entry['fields']} and 'PRIVATE-' not in json.dumps(entry))
  # Live lookup is a server-computed preview, never a committed business edit.
  current=req('GET','/api/flows/runs/'+run['id']);before=count();data={**current['data'],'person':dict(id='employee',label='employee')}
  req('POST','/api/form-links/resolve',dict(modelId=mid,modelVersion=1,runId=run['id'],taskId=current['taskId'],changed=['person'],data=data))
  preview=event_list(trust='PREVIEW');check('Lookup preview retained with distinct trust',preview['total']>0 and all(x['trust']=='PREVIEW' for x in preview['items']));check('Preview never changes the stored applicant',sql('SELECT data->\'person\'->>\'id\' FROM model_record WHERE id='+literal(record['id']))=='admin')
  scripts=req('POST','/api/form-events/runtime',dict(modelId=mid,modelVersion=1,runId=run['id'],taskId=current['taskId'],event='LOAD'));assert scripts
  report=dict(id=scripts[0]['executionId'],outcome='ERROR',durationMs=3,commandCount=0);req('POST','/api/form-events/report',report);n=count();req('POST','/api/form-events/report',report);check('Duplicate client report adds no duplicate evidence',count()==n)
  client=event_detail(event_list(trust='CLIENT_REPORTED')['items'][0]);check('Client script report has no claimed saved field values',client['trust']=='CLIENT_REPORTED' and client['metadata']['outcome']=='ERROR' and client['fields']==[])
  current=req('GET','/api/flows/runs/'+run['id']);payload=dict(version=current['version'],recordVersion=current['recordVersion'],taskId=current['taskId'],decision='APPROVE',comment='TRACE OPINION '+tag,patch=dict(state='changed',memo='UNTRUSTED-'+tag))
  before=count()
  try:
   sql("CREATE FUNCTION trace_test_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:approve' AND NEW.stage='BUSINESS' AND NEW.resource_id="+literal(run['id'])+" THEN RAISE EXCEPTION 'trace audit test'; END IF; RETURN NEW; END $$; CREATE TRIGGER trace_test_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION trace_test_fail();")
   req('POST','/api/flows/runs/'+run['id']+'/decision',payload,status=503)
  finally:sql('DROP TRIGGER IF EXISTS trace_test_fail ON audit_event; DROP FUNCTION IF EXISTS trace_test_fail();')
  check('Failed audit rolls back changes, node evidence and engine transition',count()==before and req('GET','/api/flows/runs/'+run['id'])['taskId']==current['taskId'])
  req('POST','/api/flows/runs/'+run['id']+'/decision',payload);n=count();req('POST','/api/flows/runs/'+run['id']+'/decision',payload,status=404);check('Duplicate decision creates no new history',count()==n)
  rows=event_list();check('Node exit and next entry retained',any(r['kind']=='NODE_EXIT' and r['node_id']=='nfirst' for r in rows['items']) and any(r['kind']=='NODE_ENTER' and r['node_id']=='nlast' for r in rows['items']))
  rule=[event_detail(r) for r in rows['items'] if r['kind']=='RULE'];check('Server rule execution explains actual before/after values',any(r['metadata'].get('outcome')=='MATCHED' and any(c['key']=='memo' and c['after']=='SERVER-'+tag for c in r['changes']) for r in rule))
  decision=event_detail(next(r for r in rows['items'] if r['kind']=='DECISION'));check('Snapshot pins completed task and hides opinion正文',decision['task_id']==current['taskId'] and 'TRACE OPINION' not in json.dumps(decision))
  # New reads re-evaluate field/resource/instance scopes, including administrators.
  policy=req('POST','/api/admin/model-security/'+mid+'/fields',dict(field='memo'))
  policyPath='/api/admin/access/resources/'+policy['read_resource'];originalPolicy=req('GET',policyPath)
  req('PUT',policyPath,{**originalPolicy['resource'],'rules':[]})
  try:
   safe=event_detail(next(r for r in rows['items'] if r['kind']=='DECISION'));check('Current field revocation redacts old snapshot','memo' not in {f['key'] for f in safe['fields']})
   hidden=event_detail(next(r for r in rows['items'] if r['kind']=='RULE'));check('Hidden rule dependencies redact result and values',hidden['restricted'] and hidden['fields']==[] and 'SERVER-' not in json.dumps(hidden))
  finally:
   latest=req('GET',policyPath);req('PUT',policyPath,{**latest['resource'],'rules':originalPolicy['rules']})
  with revoked_role_permission(sql,'ADMIN','flow:'+fid+':monitor'):req('GET',history,status=404)
  req('GET',history,session=e,status=403)
  for size in [10,50,100,1000]:check('Real history page '+str(size),req('GET',history+'?pageSize='+str(size))['pageSize']==size)
  one=req('GET',history);two=req('GET',history+'?page=2');check('Distinct database pages',one['total']>10 and not ({r['id'] for r in one['items']}&{r['id'] for r in two['items']}));req('GET',history+'?pageSize=20',status=400)
  legacy=json.loads((ROOT/'docs/verification/workflow-monitoring/fixtures.json').read_text('utf8'))
  old_id=sql("SELECT r.id FROM workflow_run r JOIN model_record m ON m.id=r.record_id WHERE m.owner='admin' AND NOT EXISTS(SELECT 1 FROM workflow_form_event e WHERE e.run_id=r.id) ORDER BY r.created_at DESC LIMIT 1")
  if old_id:check('Legacy run explicitly incomplete',not req('GET','/api/admin/flow-operations/monitor/'+old_id+'/form-history')['completeFromStart'])
  try:sql('UPDATE workflow_form_event SET kind=kind WHERE record_id='+literal(record['id']));immutable=False
  except RuntimeError:immutable=True
  check('Form evidence append-only',immutable)
  check('Raw historical business values absent from generic audit',sql("SELECT count(*) FROM audit_event WHERE details::text LIKE "+literal('%PRIVATE-'+tag+'%')+" OR details::text LIKE "+literal('%SERVER-'+tag+'%'))=='0')
  (OUT/'fixtures.json').write_text(json.dumps(dict(model=mid,workflow=fid,run=run['id'],record=record['id'],tag=tag),ensure_ascii=False,indent=2),encoding='utf8')
 finally:
  if run:
   path='/api/admin/flow-operations/monitor/'+run['id'];r=call(a,'GET',path).json()
   if r.get('status') in ['PENDING','RETURNED']:req('POST',path+'/interventions',dict(version=r['version'],recordVersion=r['recordVersion'],action='TERMINATE',reason='表单追溯验收结束，保留历史',requestId=str(uuid.uuid4())))
  (OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
 print(str(len(checks))+' form history checks passed')

if __name__=='__main__':main()
