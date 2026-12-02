"""Real Flowable monitor/intervention acceptance, isolated local PostgreSQL only."""
import json,uuid,time
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
from category_fixtures import category_id
from access_fixtures import revoked_role_permission

OUT=ROOT/'docs/verification/workflow-monitoring';OUT.mkdir(parents=True,exist_ok=True)
tag='MON-'+uuid.uuid4().hex[:8];mid='monitor_'+tag[4:].lower();fid='monitorflow_'+tag[4:].lower();a=None;e=None;saved={};runs=[]
base='/api/admin/flow-operations/monitor'
def req(method,path,body=None,session=None,status=200):
 r=call(session or a,method,path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:print('Unexpected',method,path,r.status_code,r.text[:260],flush=True)
 check(method+' '+path+' '+str(status),r.status_code==status);return r.json() if r.content else None
def grant(id,keep=False):
 path='/api/admin/access/resources/'+id;x=req('GET',path)
 if keep:saved.setdefault(id,x)
 req('PUT',path,{**x['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False),dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
def detail(r):return req('GET',base+'/'+r['id'])
def body(r,action,**extra):return dict(version=r['version'],recordVersion=r['recordVersion'],action=action,reason='隔离验收 '+tag,requestId=str(uuid.uuid4()),**extra)
def act(r,action,status=200,**extra):return req('POST',base+'/'+r['id']+'/interventions',body(r,action,**extra),status=status)
def record(owner=None):return req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title=tag+' 验收申请',memo='初始值',secret='PRIVATE-'+tag)),session=owner or e)
def start(flow=fid,owner=None):
 rec=record(owner);r=req('POST','/api/flows/runs',dict(workflowId=flow,workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())),session=owner or e);runs.append(r);return detail(r)
def decision(r,user=None,kind='APPROVE',status=200):
 v=req('GET','/api/flows/runs/'+r['id'],session=user or a)
 return req('POST','/api/flows/runs/'+r['id']+'/decision',dict(version=v['version'],recordVersion=v['recordVersion'],taskId=v['taskId'],decision=kind,comment='真实办理验收',patch={}),session=user or a,status=status)
def field(k):return dict(key=k,label=k,type='text',required=k=='title',width=1,options=[])
def node(id,name,mode='ANY'):return dict(id=id,name=name,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields=dict(title='READ',memo='EDIT',secret='HIDDEN'),before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],approvalMode=mode)

def main():
 global a,e
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee')
 for key in ['workflow:tasks','workflow:approve']:grant(key,True)
 req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=mid,name=tag+' 监控验收表',description='隔离验收，非实际业务',schema=dict(titleField='title',fields=[field('title'),field('memo'),field('secret')])));req('POST','/api/admin/models/'+mid+'/publish',dict(version=1))
 for op in ['read','create','edit']:grant('model:'+mid+':'+op)
 nodes=[node('nfirst','部门审核'),node('nsecond','联合会签','ALL'),node('nlast','最终审批')]
 nodes[1]['assignments']=dict(before=[dict(target='memo',value='进入联合会签')],after=[])
 definition=dict(modelId=mid,modelVersion=1,nodes=nodes,routing=[dict(node=n['id']) for n in nodes],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name=tag+' 流程监控验收',definition=definition));req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=1));grant('flow:'+fid+':start')
 req('PUT','/api/admin/flow-operations/rules',dict(workflowId=fid,nodeId='nfirst',version=0,dueMinutes=60,remindMinutes=10,supervisor='admin',enabled=True))
 r=start();rid=r['id'];path=base+'/'+rid
 req('GET',base,session=e,status=403)
 for size in [10,50,100,1000]:
  x=req('GET',base+'?workflowId='+fid+'&pageSize='+str(size));check('Real monitor page '+str(size),x['total']==1 and x['pageSize']==size and len(x['items'])==1)
 req('GET',base+'?pageSize=20',status=400)
 first=req('GET',base+'?page=1');second=req('GET',base+'?page=2');check('Distinct real database pages and exact total',first['total']==second['total'] and first['total']>10 and not ({x['id'] for x in first['items']}&{x['id'] for x in second['items']}))
 x=req('GET',base+'/summary?workflowId='+fid);check('Scoped database summary',x['total']==1 and x['pending']==1)
 check('Metadata excludes field values and definitions','PRIVATE-' not in json.dumps(r) and 'definition' not in r)
 check('ADMIN not automatically allowed applicant form',not r['formReadable']);req('GET',path+'/form',status=404)
 for kind in ['operations','decisions','activities','events']:req('GET',path+'/history?kind='+kind)
 req('GET',path+'/people?pageSize=10')
 with revoked_role_permission(sql,'ADMIN','flow:'+fid+':monitor'):
  check('Flow scope removed from list',req('GET',base+'?workflowId='+fid)['total']==0)
  req('GET',path,status=404);req('GET',path+'/history',status=404)
  check('Legacy task route respects monitoring scope',req('GET','/api/admin/flow-operations/tasks?q='+tag)['total']==0)
 with revoked_role_permission(sql,'ADMIN','flows:operate'):
  nav=req('GET','/api/auth/navigation?path=/flow-operations&admin=true');check('Monitor read grant has independent admin navigation',nav.get('target','/flow-operations')!='/no-access')
 with revoked_role_permission(sql,'ADMIN','flows:intervene'):
  check('Read only monitor',not detail(r)['canIntervene']);act(r,'PAUSE',status=403)
 # Pause is native, retry-safe and atomic with audit.
 pause=body(r,'PAUSE');req('POST',path+'/interventions',pause)
 replay=req('POST',path+'/interventions',pause);check('Identical old-version retry returns prior success',replay['duplicate'])
 req('POST',path+'/interventions',{**pause,'reason':'different'},status=409)
 paused=detail(r);check('Native process and task suspended',paused['paused_at'] is not None and sql('SELECT suspension_state_ FROM act_ru_task WHERE id_='+literal(r['tasks'][0]['id']))=='2')
 me=req('GET','/api/flows/runs/'+rid,session=e);check('Employee sees paused, no withdrawal',me['paused_at'] and not me['canWithdraw'])
 check('Paused task absent from real paginated inbox',not any(x['id']==rid for x in req('GET','/api/flows/inbox?mode=tasks&q='+tag)['items']))
 decision(paused,status=409);act(paused,'URGE',status=409,taskId=r['tasks'][0]['id'])
 req('POST','/api/flows/runs/'+rid+'/transfer',dict(version=paused['version'],recordVersion=paused['recordVersion'],taskId=r['tasks'][0]['id'],recipient='employee',reason='test'),status=409)
 before=sql('SELECT extract(epoch FROM due_at) FROM workflow_task_clock WHERE task_id='+literal(r['tasks'][0]['id']));time.sleep(.1)
 act(paused,'RESUME');resumed=detail(r);after=sql('SELECT extract(epoch FROM due_at) FROM workflow_task_clock WHERE task_id='+literal(r['tasks'][0]['id']));check('Resume shifts deadline',float(after)>float(before) and not resumed['paused_at'])
 act(r,'PAUSE',status=409)
 # One current task reassignment; no fake approvals.
 act(resumed,'REASSIGN',taskId=resumed['tasks'][0]['id'],target='employee');r=detail(r)
 check('Assigned to chosen employee',r['tasks'][0]['assignee']=='employee')
 req('GET','/api/flows/runs/'+rid,status=404)
 act(r,'URGE',taskId=r['tasks'][0]['id']);act(r,'URGE',status=400,taskId=r['tasks'][0]['id'])
 # Jump to real multi-instance node, specifying operators; skip before assignments.
 jump=dict(targetNode='nsecond',operators=['admin','employee'],executeBefore=False)
 preview=req('POST',path+'/preview',{**body(r,'JUMP'),**jump});check('Preview does not move task',len(preview['affectedTasks'])==1 and detail(r)['tasks'][0]['assignee']=='employee')
 act(r,'JUMP',**jump);r=detail(r);check('Real parallel multi-instance tasks',len(r['tasks'])==2 and {t['assignee'] for t in r['tasks']}=={'admin','employee'})
 check('Before assignments skipped',sql('SELECT data->>\'memo\' FROM model_record WHERE id='+literal(r['record_id']))=='初始值')
 check('Intervention creates no fake approvals',sql('SELECT count(*) FROM workflow_decision WHERE run_id='+literal(rid)+" AND decision IN ('APPROVE','RETURN','REJECT')")=='0')
 decision(r);r=detail(r);check('All-sign waits for second person',len(r['tasks'])==1 and r['tasks'][0]['assignee']=='employee')
 decision(r,e);r=detail(r);check('Actual approvers continue after intervention',r['tasks'][0]['nodeId']=='nlast')
 # Default hooks execute on new entry, overrides are consumed once.
 act(r,'JUMP',targetNode='nsecond',operators=['admin','employee'],executeBefore=True);r=detail(r)
 check('Enabled before assignments executed',sql('SELECT data->>\'memo\' FROM model_record WHERE id='+literal(r['record_id']))=='进入联合会签')
 check('Temporary intervention variables consumed',sql("SELECT count(*) FROM act_ru_variable WHERE proc_inst_id_=(SELECT process_id FROM workflow_run WHERE id="+literal(rid)+") AND name_ LIKE 'monitor_jump_%'")=='0')
 act(r,'RETURN');r=detail(r);check('All multi-instance tasks converge on applicant',r['status']=='RETURNED' and len(r['tasks'])==1 and r['tasks'][0]['nodeId']=='revision')
 app=req('GET','/api/flows/runs/'+rid,session=e);req('POST','/api/flows/runs/'+rid+'/resubmit',dict(version=app['version'],recordVersion=app['recordVersion'],comment='重新提交'),session=e);r=detail(r)
 check('Resubmission uses original first node',r['tasks'][0]['nodeId']=='nfirst')
 # Arbitrary target / invalid users / blank reason / stale data never changes engine.
 act(r,'JUMP',status=400,targetNode='unknown',operators=['admin'],executeBefore=True)
 act(r,'JUMP',status=400,targetNode='nlast',operators=['nobody'],executeBefore=True)
 req('POST',path+'/interventions',{**body(r,'PAUSE'),'reason':''},status=400)
 try:
  sql("CREATE FUNCTION monitor_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:monitor-terminate' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated test'; END IF; RETURN NEW; END $$; CREATE TRIGGER monitor_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION monitor_test_audit_fail();")
  act(r,'TERMINATE',status=503)
 finally:sql('DROP TRIGGER IF EXISTS monitor_test_audit_fail ON audit_event; DROP FUNCTION IF EXISTS monitor_test_audit_fail();')
 check('Audit failure rolls back real task and version',detail(r)['version']==r['version'] and detail(r)['tasks'][0]['id']==r['tasks'][0]['id'])
 # Concurrent commands serialize on run and reject stale alternate decisions.
 p1=body(r,'PAUSE');p2=body(r,'TERMINATE')
 with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda b:call(a,'POST',path+'/interventions',json=b).status_code,[p1,p2]))
 check('Competing management changes cannot both commit',sorted(responses)==[200,409])
 r=detail(r)
 if r['status']!='TERMINATED':act(r,'TERMINATE')
 r=detail(r);check('Termination distinctly ends engine and ledger',r['status']=='TERMINATED' and not r['tasks'] and sql('SELECT approval_status FROM model_record WHERE id='+literal(r['record_id']))=='TERMINATED')
 act(r,'RESUME',status=409)
 op=req('GET',path+'/history');check('Before/after and reason persisted',op['total']==8+int(responses[0]==200) and all(x['reason'] and x['before_state'] and x['after_state'] for x in op['items']))
 try:sql('UPDATE workflow_intervention SET reason=reason WHERE run_id='+literal(rid));immutable=False
 except RuntimeError:immutable=True
 check('Append-only intervention evidence',immutable)
 # Parallel split: reject unsafe isolated entry; all branches return/terminate together.
 parallel=deepcopy(definition);parallel['routing']=[dict(id='gparallel',type='PARALLEL',branches=[dict(id='bleft',name='分支一',conditions=[],match='ALL',default=False,steps=[dict(node='nfirst')]),dict(id='bright',name='分支二',conditions=[],match='ALL',default=False,steps=[dict(node='nsecond')])]),dict(node='nlast')]
 pfid=fid+'_p';req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=pfid,name=tag+' 并行分支验收',definition=parallel));req('POST','/api/admin/flow-designs/'+pfid+'/publish',dict(version=1));grant('flow:'+pfid+':start')
 parallel_run=start(pfid);check('Two real parallel nodes',len(parallel_run['tasks'])==2)
 act(parallel_run,'RETURN');parallel_run=detail(parallel_run);check('Parallel branches return together',parallel_run['status']=='RETURNED' and len(parallel_run['tasks'])==1)
 v=req('GET','/api/flows/runs/'+parallel_run['id'],session=e);req('POST','/api/flows/runs/'+v['id']+'/resubmit',dict(version=v['version'],recordVersion=v['recordVersion']),session=e);parallel_run=detail(parallel_run);check('Root parallel re-entry creates both branches',len(parallel_run['tasks'])==2)
 act(parallel_run,'JUMP',status=400,targetNode='nsecond',operators=['admin'],executeBefore=True)
 act(parallel_run,'JUMP',targetNode='nlast',operators=['employee'],executeBefore=False);parallel_run=detail(parallel_run)
 check('Collapse parallel executions to safe target',len(parallel_run['tasks'])==1 and parallel_run['tasks'][0]['nodeId']=='nlast')
 check('Override candidate appears in true paged inbox',any(x['id']==parallel_run['id'] for x in req('GET','/api/flows/inbox?mode=tasks&q='+tag,session=e)['items']))
 decision(parallel_run,e);check('Jumped parallel flow genuinely finishes',detail(parallel_run)['status']=='APPROVED')
 own=start(owner=a);check('Own model form remains readable',own['formReadable']);form=req('GET',base+'/'+own['id']+'/form');check('Read-only authorized form',form['readOnly'] and any(f['key']=='title' for f in form['fields']))
 dupe=body(own,'PAUSE')
 with ThreadPoolExecutor(max_workers=2) as pool:replies=list(pool.map(lambda _:call(a,'POST',base+'/'+own['id']+'/interventions',json=dupe),[1,2]))
 check('Concurrent identical command executes exactly once',all(r.status_code==200 for r in replies) and sorted(r.json()['duplicate'] for r in replies)==[False,True])
 act(detail(own),'TERMINATE')
 check('Audit omits reasons and secret form values',sql("SELECT count(*) FROM audit_event WHERE action LIKE 'flow:monitor-%' AND stage='BUSINESS' AND (details::text LIKE '%PRIVATE-%' OR jsonb_exists(details,'reason'))")=='0')
 (OUT/'fixtures.json').write_text(json.dumps(dict(tag=tag,model=mid,workflow=fid,parallelWorkflow=pfid,run=rid,runs=[r['id'] for r in runs]),ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
 try:main()
 finally:
  if a:
   for r in runs:
    try:
     d=call(a,'GET',base+'/'+r['id']).json()
     if d.get('status') in ['PENDING','RETURNED']:call(a,'POST',base+'/'+r['id']+'/interventions',json=body(d,'TERMINATE'))
    except Exception:pass
   for key,x in saved.items():
    path='/api/admin/access/resources/'+key;current=call(a,'GET',path).json();call(a,'PUT',path,json={**current['resource'],'rules':x['rules']})
  (OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
  print(str(len(checks))+' checks recorded')
