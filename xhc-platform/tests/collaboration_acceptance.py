"""V28 collaboration acceptance. Isolated PostgreSQL only; retained labelled fixtures, policy restored."""
import json,uuid,time,base64
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,call,login,check,checks
from audit import sql,literal
from category_fixtures import category_id
from access_fixtures import revoked_role_permission

OUT=ROOT/'docs/verification/collaboration';OUT.mkdir(parents=True,exist_ok=True)
TAG='CW-'+uuid.uuid4().hex[:8];admin=None;employee=None;portals=[];notices=[];events=[];delegations=[];policies={};fixtures={}
def now(minutes=0):return (datetime.now(timezone.utc)+timedelta(minutes=minutes)).isoformat().replace('+00:00','Z')
def req(s,m,p,b=None,**kw):return call(s,m,p,**({'json':b} if b is not None else {}),**kw)
def expect(name,r,status=200):
 if r.status_code!=status:print('Unexpected response',r.status_code,r.text[:250],flush=True)
 check(name,r.status_code==status);return r.json() if r.content else None
def grant(resource,who):
 path='/api/admin/access/resources/'+resource;current=expect('Read fixture grant',req(admin,'GET',path))
 policies.setdefault(resource,current);r=current['resource'];rules=current['rules']
 expect('Grant fixture rights',req(admin,'PUT',path,{'name':r['name'],'enabled':True,'minLevel':r['minLevel'],'version':r['version'],'rules':[{'subjectType':x.get('subjectType',x.get('subject_type')),'subjectId':x.get('subjectId',x.get('subject_id')),'minLevel':x.get('minLevel',x.get('min_level')),'maxLevel':x.get('maxLevel',x.get('max_level')),'includeDescendants':x.get('includeDescendants',x.get('include_descendants'))} for x in rules]+[{'subjectType':'USER','subjectId':who,'minLevel':0,'maxLevel':100,'includeDescendants':False}]}))
def poll(name,condition,seconds=40):
 until=time.monotonic()+seconds
 while time.monotonic()<until:
  if condition():check(name,True);return
  time.sleep(1)
 check(name,False)
def scope(user=None):return [{'type':'USER' if user else 'ALL','id':user or '*','descendants':False,'minLevel':0,'maxLevel':100}]
def main():
 global admin,employee
 check('Isolated development database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 admin=login('admin');employee=login('employee')
 for p in ['/api/portal/layout','/api/admin/portals','/api/admin/notices','/api/calendar','/api/calendar/days?from=2026-10-01&to=2026-11-01','/api/delegations','/api/admin/flow-operations/tasks','/api/admin/flow-operations/rules','/api/admin/flow-operations/flows','/api/admin/flow-operations/history','/api/messages/summary']:
  expect('Endpoint '+p,req(admin,'GET',p))
 for p in ['/api/admin/portals','/api/admin/notices','/api/admin/flow-operations/tasks','/api/admin/message-templates','/api/admin/collaboration/subjects?kind=USER']:
  expect('Employee management denied '+p,req(employee,'GET',p),403)
 for size in [10,50,100,1000]:
  r=expect('Real calendar paging '+str(size),req(employee,'GET','/api/calendar?pageSize='+str(size)));check('Page envelope '+str(size),r['pageSize']==size and len(r['items'])<=size)
 expect('Unsupported page size denied',req(admin,'GET','/api/admin/portals?pageSize=20'),400)
 baseline=req(employee,'GET','/api/portal/layout').json();config=deepcopy(baseline['configuration']);config.update(name=TAG+' portal',priority=999,isDefault=False,audience=scope('employee'))
 portal_category=fixtures['portalCategory']=expect('Create portal category',req(admin,'POST','/api/admin/engine-categories/portals',{'name':TAG,'description':'Collaboration fixture','sortOrder':100}))['id'];p=expect('Create portal draft',req(admin,'POST','/api/admin/portals',{**config,'categoryId':portal_category}));pid=p['id'];portals.append(pid)
 check('Draft not assigned',req(employee,'GET','/api/portal/layout').json()['id']==baseline['id'])
 p=expect('Publish portal',req(admin,'POST','/api/admin/portals/'+pid+'/publish',{'version':p['version']}))
 check('Employee assignment',req(employee,'GET','/api/portal/layout').json()['id']==pid)
 check('Other audience excluded',req(admin,'GET','/api/portal/layout').json()['id']!=pid)
 config['name']=TAG+' draft only';p=expect('Edit published portal draft',req(admin,'PUT','/api/admin/portals/'+pid,{'version':p['version'],'configuration':config}))
 check('Published layout stable',req(employee,'GET','/api/portal/layout').json()['configuration']['name']!=config['name'])
 expect('Stale portal save denied',req(admin,'PUT','/api/admin/portals/'+pid,{'version':1,'configuration':config}),409)
 p=expect('Second portal publication',req(admin,'POST','/api/admin/portals/'+pid+'/publish',{'version':p['version']}))
 p=expect('Restore release into draft',req(admin,'POST','/api/admin/portals/'+pid+'/restore',{'version':p['version'],'releaseVersion':1}))
 check('Restore does not publish',req(employee,'GET','/api/portal/layout').json()['configuration']['name']==config['name'])
 check('History is paginated',req(admin,'GET','/api/admin/portals/'+pid+'/history').json()['total']==2)
 try:sql('UPDATE portal_release SET actor=actor WHERE template_id='+literal(pid));immutable=False
 except RuntimeError:immutable=True
 check('Portal releases immutable',immutable)
 if sql("SELECT count(*) FROM portal_template WHERE is_default AND enabled AND deleted_at IS NULL")=='0':
  defaults=[]
  for index in range(2):
   c={**config,'name':TAG+' default '+str(index),'isDefault':True,'priority':0,'audience':scope()};p2=expect('Create default portal',req(admin,'POST','/api/admin/portals',{**c,'categoryId':portal_category}));portals.append(p2['id']);defaults.append(p2['id']);expect('Publish default portal',req(admin,'POST','/api/admin/portals/'+p2['id']+'/publish',{'version':p2['version']}))
  check('Replacing default actually changes fallback',req(admin,'GET','/api/portal/layout').json()['id']==defaults[1]);check('Previous default no longer matches as targeted portal',sql('SELECT enabled FROM portal_template WHERE id='+literal(defaults[0]))=='f')
 cat=expect('Notice category create',req(admin,'POST','/api/admin/notice-categories',{'name':TAG}))
 expect('Category search',req(admin,'GET','/api/admin/notice-categories?q='+TAG))
 body={'title':TAG+' notice','categoryId':cat['id'],'content':[{'type':'heading','text':'Acceptance fixture'},{'type':'paragraph','text':'<script>window.bad=true</script> is text only'}],'attachments':[],'audience':scope('employee'),'pinned':True,'requireAck':True,'publishAt':None,'expiresAt':now(120)}
 image=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRMsAAAAASUVORK5CYII=')
 upload=expect('Upload announcement image',req(admin,'POST','/api/files',files={'file':('fixture.png',image,'image/png')}));body['attachments']=[{'id':upload['id']}];body['content'].append({'type':'image','fileId':upload['id'],'text':'Fixture image'})
 n=expect('Create announcement draft',req(admin,'POST','/api/admin/notices',body));nid=n['id'];notices.append(nid)
 expect('Draft private to management',req(employee,'GET','/api/notices/'+nid),404)
 expect('Nonempty category protection',req(admin,'DELETE','/api/admin/notice-categories/'+cat['id']+'?version=1'),400)
 expect('Unknown content block denied',req(admin,'POST','/api/admin/notices',{**body,'content':[{'type':'html','text':'<script>x</script>'}]}),400)
 n=expect('Publish announcement',req(admin,'POST','/api/admin/notices/'+nid+'/publish',{'version':n['version']}))
 expect('Current audience detail',req(employee,'GET','/api/notices/'+nid));expect('Admin no audience bypass',req(admin,'GET','/api/notices/'+nid),404)
 expect('Authorized image',req(employee,'GET','/api/notices/'+nid+'/files/'+upload['id'])) if False else check('Authorized image',req(employee,'GET','/api/notices/'+nid+'/files/'+upload['id']).status_code==200)
 expect('Outsider cannot download',req(admin,'GET','/api/notices/'+nid+'/files/'+upload['id']),404)
 expect('Acknowledge release',req(employee,'POST','/api/notices/'+nid+'/read',{'releaseVersion':n['release_version'],'acknowledge':True}))
 receipts=expect('Acknowledgment report',req(admin,'GET','/api/admin/notices/'+nid+'/receipts?state=ACK'));check('Own receipt only',receipts['total']==1 and receipts['items'][0]['username']=='employee')
 expect('Stale acknowledgment denied',req(employee,'POST','/api/notices/'+nid+'/read',{'releaseVersion':1,'acknowledge':True}),409)
 expect('Published edit requires withdraw',req(admin,'PUT','/api/admin/notices/'+nid,{**body,'version':n['version']}),400)
 poll('Announcement delivered with precise target',lambda:sql("SELECT count(*) FROM notification_job WHERE target_id="+literal(nid)+" AND recipient='employee' AND target_type='NOTICE' AND status='SENT'")=='1')
 n=expect('Withdraw announcement',req(admin,'POST','/api/admin/notices/'+nid+'/withdraw',{'version':n['version']}))
 expect('Withdrawal removes access',req(employee,'GET','/api/notices/'+nid),404)
 expect('Withdrawal removes file access',req(employee,'GET','/api/notices/'+nid+'/files/'+upload['id']),404)
 pref=req(employee,'GET','/api/messages/preferences?pageSize=100').json()['items'];noticepref=next(x for x in pref if x['event']=='NOTICE')
 expect('Optional notification preference',req(employee,'PUT','/api/messages/preferences/NOTICE',{'version':noticepref['version'],'enabled':False}))
 try:
  n=expect('Re-edit withdrawn announcement',req(admin,'PUT','/api/admin/notices/'+nid,{**body,'version':n['version']}));n=expect('Republish announcement',req(admin,'POST','/api/admin/notices/'+nid+'/publish',{'version':n['version']}))
  check('New release has no old receipt',not req(employee,'GET','/api/notices/'+nid).json()['receipt'])
  poll('Required acknowledgment ignores optional preference',lambda:sql("SELECT count(*) FROM notification_job WHERE target_id="+literal(nid)+" AND recipient='employee' AND status='SENT'")=='2')
 finally:
  pr=next(x for x in req(employee,'GET','/api/messages/preferences?pageSize=100').json()['items'] if x['event']=='NOTICE');expect('Restore notice preference',req(employee,'PUT','/api/messages/preferences/NOTICE',{'version':pr['version'],'enabled':noticepref['enabled']}))
 n2=expect('Create scheduled notice',req(admin,'POST','/api/admin/notices',{**body,'title':TAG+' scheduled','publishAt':now(.04),'requireAck':False}));notices.append(n2['id']);n2=expect('Schedule publication',req(admin,'POST','/api/admin/notices/'+n2['id']+'/publish',{'version':n2['version']}));check('Scheduled state persisted',n2['status']=='SCHEDULED')
 poll('Scheduled notice publishes',lambda:req(employee,'GET','/api/notices/'+n2['id']).status_code==200)
 cancelled=expect('Create scheduled permission fixture',req(admin,'POST','/api/admin/notices',{**body,'title':TAG+' cancelled schedule','publishAt':now(.04)}));notices.append(cancelled['id']);expect('Schedule permission fixture',req(admin,'POST','/api/admin/notices/'+cancelled['id']+'/publish',{'version':cancelled['version']}))
 with revoked_role_permission(sql,'ADMIN','notices:manage'):
  poll('Scheduled publisher revocation cancels stale job',lambda:sql('SELECT status FROM collaboration_notice WHERE id='+literal(cancelled['id']))=='WITHDRAWN')
 check('Revoked scheduled publisher sent no message',sql('SELECT count(*) FROM notification_job WHERE target_id='+literal(cancelled['id']))=='0')
 solo={'title':TAG+' private','startsAt':now(10),'endsAt':now(70),'participants':[],'remindMinutes':15,'requestId':str(uuid.uuid4()),'targetType':None}
 e=expect('Personal calendar create',req(employee,'POST','/api/calendar',solo));events.append((employee,e['id']))
 expect('Admin cannot see private calendar',req(admin,'GET','/api/calendar/'+e['id']),404)
 same=expect('Calendar retry idempotent',req(employee,'POST','/api/calendar',solo));check('Same calendar id',same['id']==e['id'])
 expect('Changed idempotency payload conflict',req(employee,'POST','/api/calendar',{**solo,'title':'changed'}),409)
 shared={**solo,'title':TAG+' shared','participants':['employee'],'requestId':str(uuid.uuid4())}
 e2=expect('Shared calendar create',req(admin,'POST','/api/calendar',shared));events.append((admin,e2['id']));fixtures['event']=e2['id']
 check('Participant can read but not edit',req(employee,'GET','/api/calendar/'+e2['id']).json()['canEdit'] is False)
 expect('Participant cannot change plan',req(employee,'PUT','/api/calendar/'+e2['id'],{**shared,'version':e2['version']}),404)
 expect('Participant cannot cancel',req(employee,'POST','/api/calendar/'+e2['id']+'/status',{'version':1,'status':'CANCELLED'}),400)
 expect('Participant completes self',req(employee,'POST','/api/calendar/'+e2['id']+'/status',{'version':1,'status':'MY_COMPLETED'}))
 check('Personal completion leaves plan active',req(admin,'GET','/api/calendar/'+e2['id']).json()['status']=='ACTIVE')
 e2=expect('Owner edits with version',req(admin,'PUT','/api/calendar/'+e2['id'],{**shared,'version':1,'title':TAG+' revised'}))
 expect('Calendar stale edit rejected',req(admin,'PUT','/api/calendar/'+e2['id'],{**shared,'version':1}),409)
 day=datetime.now().strftime('%Y-%m-%d');tom=(datetime.now()+timedelta(days=1)).strftime('%Y-%m-%d');counts=expect('Calendar day aggregation',req(employee,'GET','/api/calendar/days?from='+day+'&to='+tom));check('Calendar totals include shared and private',counts[0]['total']>=2)
 poll('Calendar reminder persisted',lambda:int(sql("SELECT count(*) FROM notification_job WHERE dedup_key LIKE 'calendar-due:"+e['id']+":%'"))==1)
 e2=expect('Owner cancels plan',req(admin,'POST','/api/calendar/'+e2['id']+'/status',{'version':e2['version'],'status':'CANCELLED'}))
 check('Cancelled still visible historically',req(employee,'GET','/api/calendar/'+e2['id']).json()['status']=='CANCELLED')
 pref=next(x for x in req(employee,'GET','/api/messages/preferences?pageSize=100').json()['items'] if x['event']=='TASK');expect('Required workflow notification cannot suppress',req(employee,'PUT','/api/messages/preferences/TASK',{'version':pref['version'],'enabled':False}),400)
 template=next(x for x in req(admin,'GET','/api/admin/message-templates?pageSize=100').json()['items'] if x['event']=='CALENDAR')
 expect('Template expressions rejected',req(admin,'PUT','/api/admin/message-templates/CALENDAR',{'version':template['version'],'titleTemplate':'{eval}','bodyTemplate':''}),400)
 expect('Template save',req(admin,'PUT','/api/admin/message-templates/CALENDAR',{'version':template['version'],'titleTemplate':'[安排] {title}','bodyTemplate':'{body}'}))
 current=next(x for x in req(admin,'GET','/api/admin/message-templates?pageSize=100').json()['items'] if x['event']=='CALENDAR');expect('Restore template',req(admin,'PUT','/api/admin/message-templates/CALENDAR',{'version':current['version'],'titleTemplate':template['title_template'],'bodyTemplate':template['body_template']}))
 ms=expect('Messages category filter',req(employee,'GET','/api/messages?category=NOTICE'));check('Category is server filtered',all(x['event']=='NOTICE' for x in ms['items']))
 if ms['items']:
  first=ms['items'][0];expect('Message ownership enforced',req(admin,'POST','/api/messages/'+first['id']+'/read'),404);expect('Mark own message read',req(employee,'POST','/api/messages/'+first['id']+'/read'))
 for permission in ['portals:read','notices:read','calendar:read']:
  with revoked_role_permission(sql,'EMPLOYEE',permission):
   expect('Live revoke '+permission,req(employee,'GET',{'portals:read':'/api/portal/layout','notices:read':'/api/notices','calendar:read':'/api/calendar'}[permission]),403)
   if permission=='notices:read':check('Receipt audience follows current grants',req(admin,'GET','/api/admin/notices/'+nid+'/receipts').json()['total']==0)
 # Business success and audit must commit atomically.
 try:
  sql("CREATE FUNCTION cw_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='calendar:create' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'fixture'; END IF; RETURN NEW; END $$; CREATE TRIGGER cw_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION cw_audit_fail();")
  before=sql('SELECT count(*) FROM calendar_event');expect('Audit failure rejects calendar create',req(employee,'POST','/api/calendar',{**solo,'requestId':str(uuid.uuid4())}),503);check('Calendar rolled back with audit',sql('SELECT count(*) FROM calendar_event')==before)
 finally:sql('DROP TRIGGER IF EXISTS cw_audit_fail ON audit_event; DROP FUNCTION IF EXISTS cw_audit_fail();')
 workflow()
 fixtures.update(tag=TAG,notice=nid,portal=pid);print(str(len(checks))+' collaboration checks passed',flush=True)

def workflow():
 mid='cwmodel_'+uuid.uuid4().hex[:8];fid='cwflow_'+uuid.uuid4().hex[:8];fixtures.update(model=mid,flow=fid)
 schema={'titleField':'title','fields':[{'key':'title','label':'标题','type':'text','required':True,'width':1,'options':[]},{'key':'secret','label':'保密内容','type':'text','required':False,'width':1,'options':[]}]}
 expect('Create workflow fixture model',req(admin,'POST','/api/admin/models',{'id':mid,'name':TAG,'categoryId':category_id('models'),'description':'Collaboration acceptance','schema':schema}));expect('Publish workflow model',req(admin,'POST','/api/admin/models/'+mid+'/publish',{'version':1}))
 for action in ['read','create','edit']:grant('model:'+mid+':'+action,'employee')
 node={'id':'napproval','name':'审批办理','approver':{'type':'USER','id':'admin','includeDescendants':False},'fields':{'title':'READ','secret':'HIDDEN'},'condition':None,'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}
 definition={'modelId':mid,'modelVersion':1,'nodes':[node],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
 expect('Create workflow',req(admin,'POST','/api/admin/flow-designs',{'id':fid,'name':TAG+' approval','categoryId':category_id('flows'),'definition':definition}));expect('Publish workflow',req(admin,'POST','/api/admin/flow-designs/'+fid+'/publish',{'version':1}));grant('flow:'+fid+':start','employee')
 grant('workflow:tasks','employee');grant('workflow:approve','employee')
 rule={'workflowId':fid,'nodeId':'napproval','dueMinutes':1,'remindMinutes':1,'supervisor':'admin','enabled':True,'version':0}
 expect('Set node timer',req(admin,'PUT','/api/admin/flow-operations/rules',rule));expect('Stale timer rule denied',req(admin,'PUT','/api/admin/flow-operations/rules',rule),409)
 rec=expect('Create flow record',req(employee,'POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':TAG,'secret':'PRIVATE-CW'}}))
 r=expect('Start real Flowable task',req(employee,'POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'recordId':rec['id'],'recordVersion':rec['version'],'requestId':str(uuid.uuid4())}));rid=r['id'];fixtures['run']=rid;path='/api/flows/runs/'+rid
 a=expect('Direct approver detail',req(admin,'GET',path));check('Timer frozen atomically at entry',sql('SELECT rule_version FROM workflow_task_clock WHERE run_id='+literal(rid))=='1')
 expect('Cannot delegate to self',req(admin,'POST','/api/delegations',{'delegate':'admin','startsAt':now(-1),'endsAt':now(60),'reason':'fixture','workflowIds':[fid]}),400)
 d=expect('Create direct scoped delegation',req(admin,'POST','/api/delegations',{'delegate':'employee','startsAt':now(-1),'endsAt':now(60),'reason':TAG,'workflowIds':[fid]}));delegations.append(d['id'])
 expect('Overlapping delegation rejected',req(admin,'POST','/api/delegations',{'delegate':'employee','startsAt':now(-1),'endsAt':now(60),'reason':TAG,'workflowIds':[fid]}),400)
 delegated=expect('Delegate sees current task',req(employee,'GET',path));check('Actual actor fields restricted',delegated['canApprove'] and delegated['delegation']['principal']=='admin' and 'secret' not in delegated['data'])
 inbox=expect('Delegate paginated inbox',req(employee,'GET','/api/flows/inbox?mode=tasks&q='+TAG));check('Delegate task listed exactly once',sum(x['id']==rid for x in inbox['items'])==1)
 expect('Receiver cannot revoke principal delegation',req(employee,'POST','/api/delegations/'+d['id']+'/revoke',{'version':1}),404)
 with revoked_role_permission(sql,'ADMIN','workflow:approve'):
  check('Principal revocation removes delegation',not req(employee,'GET',path).json()['canApprove']);check('Revoked principal not in inbox',req(employee,'GET','/api/flows/inbox?mode=tasks&q='+TAG).json()['total']==0)
 urge={'version':r['version'],'taskId':a['taskId'],'reason':TAG,'requestId':str(uuid.uuid4())}
 expect('Applicant urges active node',req(employee,'POST','/api/flow-operations/runs/'+rid+'/urge',urge));expect('Urge retry is idempotent',req(employee,'POST','/api/flow-operations/runs/'+rid+'/urge',urge));expect('Urge rate limit',req(employee,'POST','/api/flow-operations/runs/'+rid+'/urge',{**urge,'requestId':str(uuid.uuid4())}),400)
 expect('Operator task list',req(admin,'GET','/api/admin/flow-operations/tasks?q='+TAG))
 poll('Node due notification delivered',lambda:int(sql("SELECT count(*) FROM notification_job WHERE target_id="+literal(rid)+" AND event='FLOW_DUE' AND status='SENT'"))>=1)
 # Advance only our fixture clock, then exercise actual scheduled worker, not a simulated delivery.
 sql('UPDATE workflow_task_clock SET due_at=now()-interval \'1 minute\' WHERE run_id='+literal(rid))
 poll('Overdue worker escalation',lambda:sql('SELECT escalated FROM workflow_task_clock WHERE run_id='+literal(rid))=='t')
 count=sql("SELECT count(*) FROM notification_job WHERE target_id="+literal(rid)+" AND event='FLOW_OVERDUE'");time.sleep(1);check('Timer delivery dedup',sql("SELECT count(*) FROM notification_job WHERE target_id="+literal(rid)+" AND event='FLOW_OVERDUE'")==count)
 expect('Revoke live delegation',req(admin,'POST','/api/delegations/'+d['id']+'/revoke',{'version':1}));check('Revocation immediate for delegate',not req(employee,'GET',path).json()['canApprove'])
 d=expect('New delegation after revoke',req(admin,'POST','/api/delegations',{'delegate':'employee','startsAt':now(-1),'endsAt':now(60),'reason':TAG,'workflowIds':[fid]}));delegations.append(d['id'])
 delegated=req(employee,'GET',path).json();dec={'version':delegated['version'],'recordVersion':delegated['recordVersion'],'taskId':delegated['taskId'],'decision':'APPROVE','comment':'Delegated fixture approval','patch':{}}
 expect('Delegate cannot edit read-only field',req(employee,'POST',path+'/decision',{**dec,'patch':{'title':'tampered'}}),403)
 expect('Delegate approval commits',req(employee,'POST',path+'/decision',dec));check('Delegation evidence retains both actors',sql("SELECT actor||':'||delegated_by FROM workflow_decision WHERE run_id="+literal(rid)+" AND decision='APPROVE'")=='employee:admin')
 expect('Duplicate approval prevented',req(employee,'POST',path+'/decision',dec),404)
 check('Real workflow completed',req(employee,'GET',path).json()['status']=='APPROVED')
 history=req(employee,'GET','/api/flows/inbox?mode=handled&q='+TAG).json()['items'];handled=expect('Delegated handled snapshot',req(employee,'GET','/api/flows/handled/'+str(next(x['decisionId'] for x in history if x['id']==rid))));check('Handled snapshot preserves node field restrictions','secret' not in handled['data'])
 rec2=expect('Create other-owner approval record',req(admin,'POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':TAG+' other owner','secret':'PRIVATE-CW'}}))
 second=expect('Start other-owner task',req(admin,'POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'recordId':rec2['id'],'recordVersion':rec2['version'],'requestId':str(uuid.uuid4())}));fixtures['run']=second['id'];delegated=expect('Nonowner delegate sees task',req(employee,'GET','/api/flows/runs/'+second['id']));check('Delegate access is independent of record ownership',delegated['canApprove'] and 'secret' not in delegated['data']);expect('Nonowner delegate approval with snapshot',req(employee,'POST','/api/flows/runs/'+second['id']+'/decision',{'version':delegated['version'],'recordVersion':delegated['recordVersion'],'taskId':delegated['taskId'],'decision':'APPROVE','comment':'Delegated fixture','patch':{}}));check('Nonowner decision retains principal',sql("SELECT delegated_by FROM workflow_decision WHERE run_id="+literal(second['id'])+" AND decision='APPROVE'")=='admin')
 check('Operator history audited',req(admin,'GET','/api/admin/flow-operations/history?runId='+rid).json()['total']>=3)
 expect('Disable fixture timer for future tasks',req(admin,'PUT','/api/admin/flow-operations/rules',{**rule,'version':1,'enabled':False}))

def cleanup():
 if not admin:return
 for did in delegations:
  try:
   rows=req(admin,'GET','/api/delegations?pageSize=1000').json()['items'];r=next(x for x in rows if x['id']==did)
   if r['enabled']:req(admin,'POST','/api/delegations/'+did+'/revoke',{'version':r['version']}).raise_for_status()
  except Exception as e:print('Cleanup delegation failed',type(e).__name__)
 if fixtures.get('run'):
  try:
   r=req(admin,'GET','/api/flows/runs/'+fixtures['run'])
   if r.status_code==200 and r.json()['canApprove']:
    r=r.json();req(admin,'POST','/api/flows/runs/'+r['id']+'/decision',{'version':r['version'],'recordVersion':r['recordVersion'],'taskId':r['taskId'],'decision':'REJECT','comment':'Fixture cleanup','patch':{}}).raise_for_status()
  except Exception as e:print('Cleanup flow failed',type(e).__name__)
 for p in portals:
  r=req(admin,'GET','/api/admin/portals/'+p)
  if r.status_code==200:req(admin,'DELETE','/api/admin/portals/'+p+'?version='+str(r.json()['version'])).raise_for_status()
 if fixtures.get('portalCategory'):req(admin,'DELETE','/api/admin/engine-categories/portals/'+fixtures['portalCategory']+'?version=1').raise_for_status()
 for n in notices:
  r=req(admin,'GET','/api/admin/notices/'+n).json()
  if r['status']!='WITHDRAWN':req(admin,'POST','/api/admin/notices/'+n+'/withdraw',{'version':r['version']}).raise_for_status()
 for session,eid in events:
  r=req(session,'GET','/api/calendar/'+eid).json()
  if r['status']=='ACTIVE':req(session,'POST','/api/calendar/'+eid+'/status',{'version':r['version'],'status':'CANCELLED'}).raise_for_status()
 for resource,snapshot in policies.items():
  r=req(admin,'GET','/api/admin/access/resources/'+resource).json()['resource'];old=snapshot['resource'];rules=snapshot['rules']
  req(admin,'PUT','/api/admin/access/resources/'+resource,{'name':old['name'],'enabled':old['enabled'],'minLevel':old['minLevel'],'version':r['version'],'rules':rules}).raise_for_status()

if __name__=='__main__':
 try:main()
 finally:
  try:cleanup()
  finally:(OUT/'acceptance.json').write_text(json.dumps({'fixtures':fixtures,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
