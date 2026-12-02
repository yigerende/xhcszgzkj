"""Real monitor interventions and immutable field history using disposable identities."""
import json,uuid
from copy import deepcopy as cp
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,call,client
from audit import sql,literal
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/engines-full-regression-20261117/monitor-history'


def main():
 with EngineCase(OUT) as t:
  who,e=t.employee();fs=[field('title'),field('memo'),field('secret')]
  m=t.model('monitor',dict(titleField='title',fields=fs));mid=m['id']
  for res in ['workflow:read','workflow:tasks','workflow:approve','workflow:start','records:read','records:write','model:'+mid+':read','model:'+mid+':create','model:'+mid+':edit']:t.grant(res,who)
  def node(id,mode='ANY'):
   return dict(id=id,name=id,approver=dict(type='USER',id='admin',includeDescendants=False),fields=dict(title='READ',memo='EDIT',secret='HIDDEN'),condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],approvalMode=mode)
  nodes=[node('nfirst'),node('nsecond','ALL'),node('nlast')];nodes[1]['assignments']=dict(before=[dict(target='memo',value='进入会签')],after=[])
  definition=dict(modelId=mid,modelVersion=1,nodes=nodes,routing=[dict(node=n['id']) for n in nodes],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  f=t.flow('monitor',definition);t.grant('flow:'+f['id']+':start',who)
  base='/admin/flow-operations/monitor'
  def detail(r):return t.req('GET',base+'/'+r['id'])
  def body(r,action,**extra):return dict(version=r['version'],recordVersion=r['recordVersion'],action=action,reason='TEMP '+t.tag,requestId=str(uuid.uuid4()),**extra)
  def act(r,action,status=200,**extra):return t.req('POST',base+'/'+r['id']+'/interventions',body(r,action,**extra),status=status)
  def start(flow=f,session=e):
   rec=t.record(mid,dict(title='TEMP '+t.tag,memo='初始值',secret='PRIVATE-'+t.tag),session)
   r=t.req('POST','/flows/runs',dict(workflowId=flow['id'],workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())),session);t.fx.register('runs',r['id']);return detail(r)
  def decision(r,session=None,status=200):
   v=t.req('GET','/flows/runs/'+r['id'],session=session)
   return t.req('POST','/flows/runs/'+r['id']+'/decision',dict(version=v['version'],recordVersion=v['recordVersion'],taskId=v['taskId'],decision='APPROVE',comment='TEMP 验收',patch={}),session,status=status)
  r=start();path=base+'/'+r['id']
  t.req('GET',base,session=e,status=403)
  for size in [10,50,100,1000]:
   p=t.req('GET',base+'?workflowId='+f['id']+'&pageSize='+str(size));t.check('Monitor backend pagination '+str(size),p['total']==1 and len(p['items'])==1 and p['pageSize']==size)
  t.req('GET',base+'?pageSize=20',status=400)
  t.check('Monitor metadata cannot bypass form access',not r['formReadable'] and 'PRIVATE-' not in json.dumps(r));t.req('GET',path+'/form',status=404)
  pause=body(r,'PAUSE');t.req('POST',path+'/interventions',pause);replay=t.req('POST',path+'/interventions',pause)
  t.check('Repeated pause is idempotent',replay['duplicate']);t.req('POST',path+'/interventions',{**pause,'reason':'different'},status=409)
  paused=detail(r);t.check('Pause suspends real engine task',paused['paused_at'] and sql('SELECT suspension_state_ FROM act_ru_task WHERE id_='+literal(r['tasks'][0]['id']))=='2')
  decision(r,status=409);act(paused,'URGE',status=409,taskId=r['tasks'][0]['id']);act(paused,'RESUME');r=detail(r)
  t.check('Resume restores real running task',not r['paused_at']);act(r,'REASSIGN',taskId=r['tasks'][0]['id'],target=who);r=detail(r)
  t.check('Reassign changes real assignee',r['tasks'][0]['assignee']==who);act(r,'URGE',taskId=r['tasks'][0]['id']);act(r,'URGE',status=400,taskId=r['tasks'][0]['id'])
  jump=dict(targetNode='nsecond',operators=['admin',who],executeBefore=False)
  preview=t.req('POST',path+'/preview',{**body(r,'JUMP'),**jump});t.check('Preview has no business side effect',len(preview['affectedTasks'])==1 and detail(r)['tasks'][0]['assignee']==who)
  act(r,'JUMP',**jump);r=detail(r);t.check('Jump creates real all-sign tasks',len(r['tasks'])==2 and {x['assignee'] for x in r['tasks']}=={'admin',who})
  t.check('Skip-before respects assignment switch',sql('SELECT data->>\'memo\' FROM model_record WHERE id='+literal(r['record_id']))=='初始值')
  t.check('Intervention cannot manufacture approval history',sql('SELECT count(*) FROM workflow_decision WHERE run_id='+literal(r['id'])+" AND decision IN ('APPROVE','RETURN','REJECT')")=='0')
  decision(r);r=detail(r);t.check('All-sign waits for other operator',len(r['tasks'])==1 and r['tasks'][0]['assignee']==who);decision(r,e);r=detail(r)
  t.check('Real approvals proceed to configured next node',r['tasks'][0]['nodeId']=='nlast')
  act(r,'JUMP',targetNode='nsecond',operators=['admin',who],executeBefore=True);r=detail(r)
  t.check('Enabled node-before assignment executes',sql('SELECT data->>\'memo\' FROM model_record WHERE id='+literal(r['record_id']))=='进入会签')
  act(r,'RETURN');r=detail(r);t.check('Return converges tasks on applicant',r['status']=='RETURNED' and len(r['tasks'])==1 and r['tasks'][0]['nodeId']=='revision')
  v=t.req('GET','/flows/runs/'+r['id'],session=e);t.req('POST','/flows/runs/'+r['id']+'/resubmit',dict(version=v['version'],recordVersion=v['recordVersion'],comment='TEMP 重提'),e);r=detail(r)
  t.check('Resubmit re-enters original first node',r['tasks'][0]['nodeId']=='nfirst')
  act(r,'JUMP',status=400,targetNode='unknown',operators=['admin'],executeBefore=True);act(r,'JUMP',status=400,targetNode='nlast',operators=['nobody'],executeBefore=True)
  t.req('POST',path+'/interventions',{**body(r,'PAUSE'),'reason':''},status=400)
  t.check('Invalid target users and empty reasons rejected',True)
  commands=[body(r,'PAUSE'),body(r,'TERMINATE')];sessions=[]
  for _ in commands:
   s=client();s.cookies.update(t.a.cookies);s.headers.update(t.a.headers);sessions.append(s)
  with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(lambda pair:call(pair[0],'POST','/api'+path+'/interventions',json=pair[1]).status_code,zip(sessions,commands)))
  for s in sessions:s.close()
  t.check('Concurrent conflicting interventions commit exactly once',sorted(codes)==[200,409]);r=detail(r)
  if r['status']!='TERMINATED':act(r,'TERMINATE')
  r=detail(r);t.check('Termination ends engine and business approval status',r['status']=='TERMINATED' and not r['tasks'] and sql('SELECT approval_status FROM model_record WHERE id='+literal(r['record_id']))=='TERMINATED')
  for kind in ['operations','decisions','activities','events']:t.req('GET',path+'/history?kind='+kind)
  ops=t.req('GET',path+'/history?pageSize=100');t.check('Interventions retain reason and before-after evidence',all(x['reason'] and x['before_state'] and x['after_state'] for x in ops['items']))
  try:sql('UPDATE workflow_intervention SET reason=reason WHERE run_id='+literal(r['id']));immutable=False
  except RuntimeError:immutable=True
  t.check('Intervention evidence is append-only',immutable)
  # A new disposable flow exercises field evidence, attachments and current authorization.
  script=t.script('sdk.notify("trace");')
  fields=[field('title'),field('memo'),{**field('state','select'),'options':['draft','review','changed','done']},field('person','person'),field('dept','department'),field('secret'),field('files','attachment'),field('lines','subtable',config=dict(fields=[field('item'),field('qty','number')]))]
  presentation=dict(rules=[dict(id='setmemo',name='状态带出说明',conditions=[dict(field='state',op='EQ',value='changed')],match='ALL',effects=[dict(type='SET',field='memo',value='SERVER-'+t.tag)])],dataLinks=[dict(id='persondept',name='人员带出部门',trigger='person',source=dict(type='DIRECTORY'),matches=[dict(source='id',field='person')],mappings=[dict(source='department',target='dept')],conditions=[],match='ALL',empty='CLEAR',multiple='ERROR')],events=[dict(event='LOAD',scriptId=script['id'],version=1)])
  trace=t.model('history',dict(titleField='title',fields=fields,presentation=presentation));tid=trace['id']
  def tn(id):return dict(id=id,name=id,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={x['key']:'HIDDEN' if x['key']=='secret' else 'EDIT' for x in fields},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
  first=tn('nfirst');first['assignments']=dict(before=[dict(target='state',value='review')],after=[dict(target='state',value='done')]);app=tn('napplication');app['fields']['secret']='EDIT';app['approver']=dict(type='APPLICANT',id='',includeDescendants=False);archive=cp(app);archive.update(id='narchive',name='归档')
  tf=t.flow('history',dict(modelId=tid,modelVersion=1,nodes=[first,tn('nlast')],application=app,archive=archive,routing=[dict(node='nfirst'),dict(node='nlast')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS']))
  upload=call(t.a,'POST','/api/files',files={'file':('trace.txt',b'temporary form trace','text/plain')});assert upload.status_code==200;attachment=upload.json()
  rec=t.record(tid,dict(title='TEMP trace',memo='INITIAL-'+t.tag,state='draft',person=dict(id='admin',label='admin'),secret='PRIVATE-'+t.tag,files=[attachment],lines=[dict(item='A',qty=1),dict(item='B',qty=2)]))
  rec=t.req('PUT','/models/'+tid+'/records/'+rec['id'],dict(version=rec['version'],data={**rec['data'],'memo':None,'files':[],'lines':[dict(item='A',qty=3)]}))
  run=t.req('POST','/flows/runs',dict(workflowId=tf['id'],workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));t.fx.register('runs',run['id']);history=base+'/'+run['id']+'/form-history'
  def events(query=''):return t.req('GET',history+'?pageSize=1000'+query)
  def ev(row):return t.req('GET',history+'/'+str(row['id']))
  def count():return int(sql('SELECT count(*) FROM workflow_form_event WHERE record_id='+literal(rec['id'])))
  rows=events();t.check('Creation edits start entry and data linkage all traced',rows['completeFromStart'] and {'CREATE','CHANGE','START','NODE_ENTER','DATA_LINK'}<={x['kind'] for x in rows['items']})
  changed=next(ev(x) for x in rows['items'] if x['kind']=='CHANGE' and x['node_name']=='申请修改');changes={x['key']:x for x in changed['changes']}
  t.check('Cleared text retains old value',changes['memo']['before']=='INITIAL-'+t.tag and changes['memo']['after'] is None)
  t.check('Deleted detail row and edited cell retained',len(changes['lines']['before'])==2 and changes['lines']['after']==[dict(item='A',qty=3)])
  t.check('Removed attachment retains historical reference',changes['files']['before'][0]['id']==attachment['id'] and changes['files']['after']==[])
  entry=ev(next(x for x in rows['items'] if x['kind']=='NODE_ENTER' and x['node_id']=='nfirst'));t.check('Node-hidden field absent from historical snapshot','PRIVATE-' not in json.dumps(entry) and 'secret' not in {x['key'] for x in entry['fields']})
  cur=t.req('GET','/flows/runs/'+run['id']);t.req('POST','/form-links/resolve',dict(modelId=tid,modelVersion=1,runId=run['id'],taskId=cur['taskId'],changed=['person'],data={**cur['data'],'person':dict(id=who,label=who)}))
  previews=events('&trust=PREVIEW');t.check('Linkage previews are distinct and cannot change committed person',previews['total']>0 and all(x['trust']=='PREVIEW' for x in previews['items']) and sql('SELECT data->\'person\'->>\'id\' FROM model_record WHERE id='+literal(rec['id']))=='admin')
  scripts=t.req('POST','/form-events/runtime',dict(modelId=tid,modelVersion=1,runId=run['id'],taskId=cur['taskId'],event='LOAD'));report=dict(id=scripts[0]['executionId'],outcome='ERROR',durationMs=3,commandCount=0);t.req('POST','/form-events/report',report);n=count();t.req('POST','/form-events/report',report)
  reported=ev(events('&trust=CLIENT_REPORTED')['items'][0]);t.check('Client report is deduplicated and never claims saved values',count()==n and reported['trust']=='CLIENT_REPORTED' and reported['fields']==[])
  payload=dict(version=cur['version'],recordVersion=cur['recordVersion'],taskId=cur['taskId'],decision='APPROVE',comment='TEMP OPINION '+t.tag,patch=dict(state='changed',memo='UNTRUSTED-'+t.tag));before=count();fn='trace_'+t.tag
  try:
   sql('CREATE FUNCTION '+fn+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:approve' AND NEW.stage='BUSINESS' AND NEW.resource_id="+literal(run['id'])+" THEN RAISE EXCEPTION 'isolated trace audit test'; END IF; RETURN NEW; END $$; CREATE TRIGGER "+fn+' BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION '+fn+'();')
   t.req('POST','/flows/runs/'+run['id']+'/decision',payload,status=503)
  finally:sql('DROP TRIGGER IF EXISTS '+fn+' ON audit_event; DROP FUNCTION IF EXISTS '+fn+'();')
  t.check('Audit failure atomically rolls back form history and Flowable',count()==before and t.req('GET','/flows/runs/'+run['id'])['taskId']==cur['taskId'])
  t.req('POST','/flows/runs/'+run['id']+'/decision',payload);n=count();t.req('POST','/flows/runs/'+run['id']+'/decision',payload,status=404);t.check('Repeated decision cannot duplicate history',count()==n)
  rows=events();t.check('Node exit and next entry traced',any(x['kind']=='NODE_EXIT' and x['node_id']=='nfirst' for x in rows['items']) and any(x['kind']=='NODE_ENTER' and x['node_id']=='nlast' for x in rows['items']))
  rules=[ev(x) for x in rows['items'] if x['kind']=='RULE'];t.check('Server rule records actual before-after values',any(x['metadata'].get('outcome')=='MATCHED' and any(c['key']=='memo' and c['after']=='SERVER-'+t.tag for c in x['changes']) for x in rules))
  dec=next(x for x in rows['items'] if x['kind']=='DECISION');snapshot=ev(dec);t.check('Decision snapshot pins true task without opinion text',snapshot['task_id']==cur['taskId'] and 'TEMP OPINION' not in json.dumps(snapshot))
  policy=t.req('POST','/admin/model-security/'+tid+'/fields',dict(field='memo'));path='/admin/access/resources/'+policy['read_resource'];old=t.req('GET',path);t.req('PUT',path,{**old['resource'],'rules':[]})
  try:
   t.check('Revoking field permission redacts old snapshot','memo' not in {x['key'] for x in ev(dec)['fields']});hidden=ev(next(x for x in rows['items'] if x['kind']=='RULE'));t.check('Hidden dependencies redact rule results',hidden['restricted'] and hidden['fields']==[] and 'SERVER-' not in json.dumps(hidden))
  finally:latest=t.req('GET',path);t.req('PUT',path,{**latest['resource'],'rules':old['rules']})
  t.req('GET',history,session=e,status=403)
  for size in [10,50,100,1000]:t.check('History backend pagination '+str(size),t.req('GET',history+'?pageSize='+str(size))['pageSize']==size)
  one=t.req('GET',history);two=t.req('GET',history+'?page=2');t.check('History uses distinct real database pages',one['total']>10 and not({x['id'] for x in one['items']}&{x['id'] for x in two['items']}))
  try:sql('UPDATE workflow_form_event SET kind=kind WHERE record_id='+literal(rec['id']));immutable=False
  except RuntimeError:immutable=True
  t.check('Form evidence is append-only',immutable)
  t.check('Generic audit excludes raw secret business values',sql("SELECT count(*) FROM audit_event WHERE details::text LIKE "+literal('%PRIVATE-'+t.tag+'%')+' OR details::text LIKE '+literal('%SERVER-'+t.tag+'%'))=='0')


if __name__=='__main__':main()
