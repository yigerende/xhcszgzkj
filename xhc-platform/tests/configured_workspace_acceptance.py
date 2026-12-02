"""Real configured application acceptance; local isolated DB only, labelled retained fixtures."""
import json,uuid,secrets
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client,check,checks
from audit import sql,literal
from access_fixtures import revoked_role_permission

OUT=ROOT/'docs/verification/configured-workspaces';OUT.mkdir(parents=True,exist_ok=True)
tag='研发验收-'+uuid.uuid4().hex[:8];a=None;users=[];records=[];runs=[]
def req(method,path,body=None,s=None,status=200):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:print('Unexpected',method,path,r.status_code,r.text[:400],flush=True)
 check(method+' '+path+' = '+str(status),r.status_code==status);return r.json() if r.content else {}
def new_user(role):
 user='rdt_'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(20)
 req('POST','/admin/users',dict(username=user,displayName=tag+' '+role,orgId='example',securityLevel=30,roles=['EMPLOYEE',role],positions=[],password=password));users.append(user)
 s=client();token=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data=dict(username=user,password=password),headers={token['headerName']:token['token']});check('Fixture login',r.status_code==200)
 token=call(s,'GET','/api/auth/csrf').json();s.headers[token['headerName']]=token['token'];return user,s
def create(model,data,s=None,status=200):
 v=req('GET','/models/'+model,s=s)['version'];r=req('POST','/models/'+model+'/records',dict(schemaVersion=v,requestId=str(uuid.uuid4()),data=data),s,status)
 if status==200:records.append((model,r['id']))
 return r
def detail(model,id,s=None):return req('GET','/models/'+model+'/records/'+id,s=s)
def edit(model,r,patch,s=None,status=200):return req('PUT','/models/'+model+'/records/'+r['id'],dict(version=r['version'],data={**r['data'],**patch}),s,status)
def action(model,r,id,s=None,concurrent=False):
 options=req('GET',f'/models/{model}/records/{r["id"]}/actions',s=s);option=next(x for x in options if x['id']==id)
 body=dict(actionVersion=option['version'],recordVersion=r['version'],requestId=str(uuid.uuid4()));path=f'/models/{model}/records/{r["id"]}/actions/{id}'
 if concurrent:
  with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(lambda _:call(s or a,'POST','/api'+path,json=body),range(2)))
  check('Concurrent action exact replay',all(x.status_code==200 for x in out) and out[0].json()==out[1].json())
 else:req('POST',path,body,s)
 return detail(model,r['id'],s)
def main():
 global a
 check('Local isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432');a=login('admin');user,e=new_user('RD_MEMBER');other,o=new_user('RD_SALES')
 check('Common employee portal first',req('GET','/portal/layout',s=e)['configuration']['name']=='员工门户')
 req('GET','/models/rd_project/workspaces/global/records',s=e,status=403);req('GET','/models/rd_labor_cost/records',s=e,status=403)
 customer=req('POST','/crm/records/customers',dict(name=tag+' 客户',securityLevel=0,data={'level':'C 普通客户'},requestId=str(uuid.uuid4())))
 ref=lambda r,label:{'id':r['id'],'label':label}
 person={'id':user,'label':user};admin={'id':'admin','label':'管理员'}
 data=dict(title=tag+' PD20W',customer=ref(customer,customer['name']),priority='加急插单',urgent_reason='仅验收数据',manager=admin,power='PD20W',protocol='USB PD',plan_start='2026-10-27',plan_end='2026-11-10',requirements='验收：一主项目与选定任务',selected_tasks=[dict(name=tag+' '+kind,task_type=kind,assignee=person,reviewer=admin,plan_start='2026-10-27',plan_end='2026-11-03',estimated_hours=8,acceptance='有版本的交付资料') for kind in ['原理图','首次调试']])
 application=create('rd_request',data);record_id=application['id']
 start=dict(workflowId='rd_initiation',workflowVersion=req('GET','/flows/catalog?modelId=rd_request&modelVersion=1')[0]['version'],recordId=record_id,recordVersion=application['version'],requestId=str(uuid.uuid4()))
 run=req('POST','/flows/runs',start);runs.append(run['id']);path='/flows/runs/'+run['id'];run=req('GET',path)
 decision=dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='配置应用自动验收',patch={})
 before=sql("SELECT count(*) FROM model_record WHERE model_id IN ('rd_project','rd_task')")
 with revoked_role_permission(sql,'ADMIN','model:rd_task:create'):
  req('POST',path+'/decision',decision,status=403)
 check('Denied bundle rolls back project and tasks',before==sql("SELECT count(*) FROM model_record WHERE model_id IN ('rd_project','rd_task')"))
 try:
  sql("CREATE FUNCTION rd_acceptance_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:approve' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated acceptance'; END IF; RETURN NEW; END $$; CREATE TRIGGER rd_acceptance_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION rd_acceptance_audit_fail();")
  req('POST',path+'/decision',decision,status=503)
 finally:sql('DROP TRIGGER IF EXISTS rd_acceptance_audit_fail ON audit_event; DROP FUNCTION IF EXISTS rd_acceptance_audit_fail();')
 check('Audit failure rolls back entire bundle',before==sql("SELECT count(*) FROM model_record WHERE model_id IN ('rd_project','rd_task')"))
 run=req('GET',path);check('Flowable task retained after rollback',run['taskId']==decision['taskId'])
 with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:call(a,'POST','/api'+path+'/decision',json=decision),range(2)))
 check('One concurrent approval',sorted(r.status_code for r in results) in ([200,409],[200,404]))
 projects=req('GET','/models/rd_project/workspaces/main/records?q='+tag)['items'];check('One project only',len(projects)==1);project=projects[0];records.append(('rd_project',project['id']))
 tasks=req('GET',f'/models/rd_project/records/{project["id"]}/relations/tasks')['items'];check('Only selected two task types',len(tasks)==2 and {t['data']['task_type'] for t in tasks}=={'原理图','首次调试'})
 records.extend(('rd_task',t['id']) for t in tasks)
 check('Assignee reads linked project',detail('rd_project',project['id'],e)['id']==project['id']);req('GET','/models/rd_project/records/'+project['id'],s=o,status=404)
 mine=req('GET','/models/rd_task/workspaces/mine/records',s=e);check('Personal view scoped',len(mine['items'])==2)
 t=detail('rd_task',tasks[0]['id'],e);edit('rd_task',t,{'assignee':{'id':other,'label':other}},e,403);edit('rd_task',t,{'status':'暂停'},e,403)
 t=action('rd_task',detail('rd_task',t['id']),'rd_task_ready');t=action('rd_task',detail('rd_task',t['id'],e),'rd_task_start',e,True)
 hp=dict(title=tag+' 工时',project=ref(project,project['title']),task=ref(t,t['data']['title']),person=person,work_date='2026-10-27',hours=2.5,work_note='原理图设计验收',status='待确认')
 create('rd_hours',{**hp,'hours':25},e,400);create('rd_hours',{**hp,'person':admin},e,403)
 h=create('rd_hours',hp,e);edit('rd_hours',h,{'status':'已确认'},e,403);h=action('rd_hours',detail('rd_hours',h['id']),'rd_hours_confirm_v2')
 edit('rd_hours',detail('rd_hours',h['id'],e),{'hours':3},e,403)
 metrics=req('GET',f'/models/rd_project/records/{project["id"]}/metrics',s=e)['items'];check('Confirmed hours and pending sources',next(x for x in metrics if x['id']=='hours')['value']==2.5 and next(x for x in metrics if x['id']=='sales')['status']=='WAITING_SOURCE')
 cat=req('POST','/admin/engine-categories/documents',dict(name=tag,description='隔离研发验收资料',sortOrder=9999))
 f=call(e,'POST','/api/documents/upload',files={'file':('rd-acceptance.txt',b'Labelled acceptance delivery','text/plain')});check('Upload delivery',f.status_code==200)
 doc=req('POST','/documents',dict(categoryId=cat['id'],title=tag+' 交付',fileId=f.json()['id'],requestId=str(uuid.uuid4())),e)
 audience=[dict(type='USER',id=x,minLevel=0,maxLevel=100,descendants=False) for x in [user,'admin']]
 doc=req('PUT','/documents/'+doc['id']+'/scope',dict(version=doc['version'],audience=audience,editors=audience,downloaders=audience),e)
 docref={**ref(doc,doc['title']),'revision':doc['revision']}
 t=edit('rd_task',detail('rd_task',t['id'],e),{'document':docref,'delivery_note':'验收交付'},e)
 delivery=create('rd_delivery',dict(title=tag+' 交付',project=hp['project'],task=hp['task'],document=docref,revision_note='固定初始版本',submitted_by=person,delivered_on='2026-10-27'),e)
 req('POST','/documents/'+doc['id']+'/state',dict(version=doc['version'],action='archive'),e,400)
 t=action('rd_task',t,'rd_task_submit',e);t=edit('rd_task',detail('rd_task',t['id']),{'rework_reason':'验收：补充说明'});t=action('rd_task',t,'rd_task_rework');original_start=t['data']['actual_start'];t=action('rd_task',detail('rd_task',t['id'],e),'rd_task_start',e);check('Rework retains original start',original_start==t['data']['actual_start']);t=action('rd_task',t,'rd_task_submit',e);t=action('rd_task',detail('rd_task',t['id']),'rd_task_accept');check('Task completed',t['data']['status']=='已完成')
 req('POST',f'/models/rd_project/records/{project["id"]}/archive',dict(version=project['version']),status=400)
 for size in [10,50,100,1000]:check('Real page size '+str(size),req('GET','/models/rd_task/workspaces/main/records?pageSize='+str(size))['pageSize']==size)
 req('GET','/models/rd_task/workspaces/main/records?pageSize=20',status=400)
 history=req('GET',f'/models/rd_task/records/{t["id"]}/history/page');check('Record actions audited in history',history['total']>=5)
 with revoked_role_permission(sql,'RD_MEMBER','model:rd_task:read'):
  req('GET','/models/rd_task/records/'+t['id'],s=e,status=403);req('GET','/models/rd_project/records/'+project['id'],s=e,status=404)
 check('No business-name branches',not any('rd_project' in p.read_text('utf-8') or 'rd_task' in p.read_text('utf-8') for p in (ROOT/'server/src/main/java').rglob('*.java')))
 print('Configured R&D acceptance passed:',len(checks),flush=True)
if __name__=='__main__':
 try:main()
 finally:
  if a:
   for user in users:
    try:
     u=next(u for u in req('GET','/admin/users') if u['username']==user);req('PUT','/admin/users/'+user+'/state',dict(version=u['version'],enabled=False))
    except Exception:print('Fixture cleanup needs review:',user)
  (OUT/('acceptance-'+tag+'.json')).write_text(json.dumps(dict(tag=tag,checks=checks,users=users,records=records,runs=runs),ensure_ascii=False,indent=2),'utf-8')
