"""Local configured HR/payroll acceptance; exact IDs are always cleaned in finally."""
import json,uuid,secrets
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client,check,checks
from fixture_cleanup import FixtureCleanup
from cleanup_test_data import rows,values,tx,event,lit
OUT=ROOT/'docs/verification/people-finance-continuity';OUT.mkdir(parents=True,exist_ok=True)
tag='连续核算验收-'+uuid.uuid4().hex[:8]
a=None;users=[];fixture=FixtureCleanup()

def req(method,path,body=None,s=None,status=200):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:print('Unexpected',method,path,r.status_code,r.text[:400],flush=True)
 check(method+' '+path+' = '+str(status),r.status_code==status)
 return r.json() if r.content else {}

def user(role):
 name='hpt_'+uuid.uuid4().hex[:9];password=secrets.token_urlsafe(20)
 req('POST','/admin/users',dict(username=name,displayName=tag+' '+role,orgId='example',securityLevel=30,roles=['EMPLOYEE']+([] if role=='EMPLOYEE' else [role]),positions=[],password=password));users.append(name)
 s=client();token=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data=dict(username=name,password=password),headers={token['headerName']:token['token']});check('Fixture login '+role,r.status_code==200)
 token=call(s,'GET','/api/auth/csrf').json();s.headers[token['headerName']]=token['token'];return name,s

def create(mid,data,s=None,status=200,draft=False):
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=versions[mid],requestId=str(uuid.uuid4()),data=data,draft=draft),s,status)
 if status==200:fixture.register('records',r['id'])
 return r

def detail(mid,id,s=None):return req('GET','/models/'+mid+'/records/'+id,s=s)
def edit(mid,r,patch,s=None,status=200,draft=False):return req('PUT','/models/'+mid+'/records/'+r['id'],dict(version=r['version'],data={**r['data'],**patch},draft=draft),s,status)
def reference(r):return dict(id=r['id'],label=r['data']['title'])
def register_created(result):
 if result.get('createdRecordId'):fixture.register('records',result['createdRecordId'])
 for v in result.get('created',{}).values():
  if v.get('id'):fixture.register('records',v['id'])
  for id in v.get('ids',[]):fixture.register('records',id)
def action(mid,record,action_id,status=200,concurrent=False):
 body=dict(actionVersion=1,recordVersion=record['version'],requestId=str(uuid.uuid4()));path='/models/'+mid+'/records/'+record['id']+'/actions/'+action_id
 if not concurrent:r=req('POST',path,body,status=status);register_created(r);return r
 with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:call(a,'POST','/api'+path,json=body),range(2)))
 for r in results:
  if r.status_code==200:register_created(r.json())
 check('Batch concurrent replay returns identical receipt',all(r.status_code==200 for r in results) and results[0].json()==results[1].json())
 return results[0].json()

def approve(mid,r,fid,reviewer,output=None):
 run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=flow_versions[fid],recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())))
 fixture.register('runs',run['id'])
 run=req('GET','/flows/runs/'+run['id'],s=reviewer)
 decision=dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment=tag+' 核对通过',patch={})
 req('POST','/flows/runs/'+run['id']+'/decision',decision,s=reviewer)
 if output:
  # Identify only rows linked to this exact source, not a global before/after diff.
  field='calculation' if output=='pay_result' else None
  if field:
   found=rows("SELECT id FROM model_record WHERE model_id='"+output+"' AND data->'"+field+"'->>'id'='"+r['id']+"'")
  else:found=rows("SELECT id FROM model_record WHERE model_id='pay_slip' AND data->'person'->>'id'='"+r['data']['person']['id']+"' AND data->>'period'='"+r['data']['period']+"'")
  for x in found:fixture.register('records',x['id'])
  check('Exactly one generated '+output,len(found)==1)
  return detail(output,found[0]['id'])
 return req('GET','/flows/runs/'+run['id'])

versions={};flow_versions={}
def wait_job(mid,record,session,expected='SUCCESS'):
 import time
 for _ in range(25):
  jobs=req('GET','/models/'+mid+'/records/'+record['id']+'/action-jobs/page',s=session)['items']
  if jobs and jobs[0]['status']!='PENDING':check('Scheduled change '+expected,jobs[0]['status']==expected);return jobs[0]
  time.sleep(.4)
 raise AssertionError('Change task did not complete')
def make_due(record,job):
 # Only registered fixtures: simulate scheduler time, retaining source approval snapshots.
 assert record['id'] in fixture.records
 tx("UPDATE configured_change_job SET available_on='2000-01-01' WHERE id="+lit(job['id'])+" AND record_id="+lit(record['id'])+" AND status='PENDING';\n"+event({'id':fixture.id},'configured-change',[job['id']],{'testPurpose':'simulate-due-time'}))
def main():
 global a,versions,flow_versions
 a=login('admin');versions={x['id']:x['published_version'] for x in req('GET','/admin/models')};flow_versions={x['id']:x['published_version'] for x in req('GET','/admin/flow-designs')}
 emp,e=user('EMPLOYEE');other,o=user('EMPLOYEE');reviewer,rv=user('PAYROLL_REVIEW');hr,h=user('HR_REVIEW')
 person={'id':emp,'label':emp};dept={'id':'example','label':'example'}
 profile=create('hr_profile',dict(title=tag+' 档案',person=person,employee_no=tag,department=dept,employment='试用',status='在职',join_date='2026-01-01',group=tag))
 standard=create('pay_standard',dict(title=tag+' 标准',person=person,department=dept,group=tag,effective_from='2026-01-01',status='启用',base=10000,post=1000,allowance=300,social_self=800,fund_self=500,social_company=1500,fund_company=500,exemption=5000,special_deduct=1000,policy_basis='验收参数'))
 def batch(period):return create('pay_batch',dict(title=tag+' '+period,period=period,group=tag,basis='验收'))
 def generated(b,concurrent=False):
  receipt=action('pay_batch',b,'pay_generate_v2',concurrent=concurrent);return detail('pay_calculation',receipt['created']['drafts']['ids'][0])
 b1=batch('2026-01');check('Expected headcount is computed',b1['data']['expected_count']==1)
 action('pay_batch',b1,'pay_close_v2',status=400)
 r1=generated(b1,True);check('Standard and year-opening values computed',r1['data']['base']==10000 and r1['data']['prior_tax']==0 and r1['data']['prior_taxable']==0)
 action('pay_batch',b1,'pay_generate_v2',status=409)
 r1=edit('pay_calculation',r1,dict(policy_check='已核对',prior_basis='年初连续核算',prior_tax=999,base=1))
 check('Server replaces forged source values',r1['data']['base']==10000 and r1['data']['prior_tax']==0 and r1['data']['tax']==120)
 c1=approve('pay_calculation',r1,'pay_calculation_approval',rv,'pay_result');check('First period confirmation',c1['data']['paid_tax_total']==120 and c1['data']['cumulative_basis']==4000)
 b1=detail('pay_batch',b1['id']);action('pay_batch',b1,'pay_refresh_v2');b1=detail('pay_batch',b1['id']);check('Batch summary reads real results',b1['data']['confirmed_count']==1 and b1['data']['confirmed_net']==9880)
 action('pay_batch',b1,'pay_close_v2');closed=detail('pay_batch',b1['id']);check('Closed batch is immutable',closed['locked']);edit('pay_batch',closed,dict(status='核算中'),status=409)
 b2=batch('2026-02');r2=generated(b2);check('Prior year-to-date auto carried',r2['data']['prior_tax']==120 and r2['data']['prior_taxable']==4000)
 r2=edit('pay_calculation',r2,dict(policy_check='已核对',prior_basis='承接已确认一月'))
 c2=approve('pay_calculation',r2,'pay_calculation_approval',rv,'pay_result');check('Second month accumulated exactly',c2['data']['paid_tax_total']==240 and c2['data']['cumulative_basis']==8000 and c2['data']['tax']==120)
 old=batch('2025-12');action('pay_batch',old,'pay_generate_v2',status=400)
 adj=create('pay_adjustment',dict(title=tag+' 补发',person=person,period='2026-02',group=tag,original=reference(c2),amount=500,kind='补发',reason='更正验收',apply_mode='下一期工资',apply_period='2026-03'))
 approve('pay_adjustment',adj,'pay_adjustment_approval',rv)
 b3=batch('2026-03');r3=generated(b3);check('Approved correction joins exactly one period',r3['data']['adjustment']==500 and r3['data']['prior_tax']==240)
 nextyear=batch('2027-01');ry=generated(nextyear);check('Cross-year does not carry prior year',ry['data']['prior_tax']==0 and ry['data']['prior_taxable']==0 and ry['data']['adjustment']==0)
 overlap=create('pay_standard',{**standard['data'],'title':tag+' 重叠','effective_from':'2026-02-01'})
 b4=batch('2026-04');action('pay_batch',b4,'pay_generate_v2',status=400)
 req('POST','/models/pay_standard/records/'+overlap['id']+'/archive',{'version':overlap['version']})
 # No source record must never silently omit an employee.
 p2=create('hr_profile',{**profile['data'],'title':tag+' 缺标准','person':{'id':other,'label':other},'employee_no':tag+'2'})
 action('pay_batch',b4,'pay_generate_v2',status=400)
 check('Failed batch left no partial drafts',not rows("SELECT id FROM model_record WHERE NOT archived AND model_id='pay_calculation' AND data->'batch'->>'id'='"+b4['id']+"'"))
 req('POST','/models/hr_profile/records/'+p2['id']+'/archive',{'version':p2['version']})
 # Formal v2 payment / slip still completes the full chain.
 payment=create('pay_payment',dict(title=tag+' 付款',result=reference(c2),person=person,period='2026-02',amount=9880,paid_on='2026-10-28',method='银行转账',bank_reference=tag))
 slip=approve('pay_payment',payment,'pay_payment_approval',rv,'pay_slip');check('Employee private slip',detail('pay_slip',slip['id'],e)['data']['net']==9880);req('GET','/models/pay_slip/records/'+slip['id'],s=o,status=404)
 req('GET','/models/pay_calculation/records',s=e,status=403)
 # HR change is deferred, version checked, and retains approval evidence.
 probation=create('hr_probation',dict(title=tag+' 转正',profile=reference(profile),person=person,effective_date='2026-01-01',reason='验收'))
 approve('hr_probation',probation,'hr_probation_approval',h);wait_job('hr_probation',probation,h)
 profile=detail('hr_profile',profile['id']);check('Approval updated linked employee profile',profile['data']['employment']=='正式')
 future=create('hr_transfer',dict(title=tag+' 未来调岗',profile=reference(profile),person=person,effective_date='2099-01-01',department=dept,position='未来岗位',reason='验收'))
 approve('hr_transfer',future,'hr_transfer_approval',h)
 jobs=req('GET','/models/hr_transfer/records/'+future['id']+'/action-jobs/page',s=h)['items'];check('Future change stays pending',jobs[0]['status']=='PENDING' and jobs[0]['available_on']=='2099-01-01')
 check('Future change did not overwrite profile',detail('hr_profile',profile['id'])['data'].get('position')!='未来岗位')
 req('POST','/models/hr_transfer/records/'+future['id']+'/change-jobs/'+jobs[0]['id'],dict(attempts=jobs[0]['attempts'],command='CANCEL'),s=h)
 # A changed target must not be overwritten even when the queue becomes due.
 conflict=create('hr_transfer',dict(title=tag+' 冲突',profile=reference(profile),person=person,effective_date='2099-01-01',department=dept,position='旧审批岗位',reason='验收'))
 approve('hr_transfer',conflict,'hr_transfer_approval',h)
 job=req('GET','/models/hr_transfer/records/'+conflict['id']+'/action-jobs/page',s=h)['items'][0]
 profile=edit('hr_profile',profile,dict(position='另一次合法变更'))
 make_due(conflict,job);failed=wait_job('hr_transfer',conflict,h,'FAILED')
 check('Conflicting target remains unchanged',detail('hr_profile',profile['id'])['data']['position']=='另一次合法变更')
 req('POST','/models/hr_transfer/records/'+conflict['id']+'/change-jobs/'+failed['id'],dict(attempts=failed['attempts'],command='RETRY'),s=h)
 wait_job('hr_transfer',conflict,h,'FAILED')
 # Revocation between approval and scheduled execution fails closed.
 revoked=create('hr_transfer',dict(title=tag+' 撤权',profile=reference(profile),person=person,effective_date='2099-01-01',department=dept,position='不应写入',reason='验收'))
 approve('hr_transfer',revoked,'hr_transfer_approval',h)
 job=req('GET','/models/hr_transfer/records/'+revoked['id']+'/action-jobs/page',s=h)['items'][0]
 u=next(x for x in req('GET','/admin/users') if x['username']==hr)
 req('PUT','/admin/users/'+hr+'/state',dict(version=u['version'],enabled=False))
 make_due(revoked,job);wait_job('hr_transfer',revoked,a,'BLOCKED')
 check('Revoked actor cannot change target',detail('hr_profile',profile['id'])['data']['position']=='另一次合法变更')
 # Review must not confirm a new source amount that was never displayed.
 stale_calc=generated(b4);stale_calc=edit('pay_calculation',stale_calc,dict(policy_check='已核对',prior_basis='确认前来源变化测试'))
 pending=req('POST','/flows/runs',dict(workflowId='pay_calculation_approval',workflowVersion=flow_versions['pay_calculation_approval'],recordId=stale_calc['id'],recordVersion=stale_calc['version'],requestId=str(uuid.uuid4())));fixture.register('runs',pending['id'])
 pending=req('GET','/flows/runs/'+pending['id'],s=rv)
 standard=edit('pay_standard',standard,dict(base=12000))
 req('POST','/flows/runs/'+pending['id']+'/decision',dict(version=pending['version'],recordVersion=pending['recordVersion'],taskId=pending['taskId'],decision='APPROVE',comment=tag,patch={}),s=rv,status=409)
 check('Stale reviewed amounts cannot create a confirmation',not rows("SELECT id FROM model_record WHERE model_id='pay_result' AND NOT archived AND data->'calculation'->>'id'='"+stale_calc['id']+"'"))
 # Two periods for the same employee cannot both confirm against the same stale accumulator.
 contenders=[]
 for period in ['2026-07','2026-08']:
  c=generated(batch(period));c=edit('pay_calculation',c,dict(policy_check='已核对',prior_basis='竞争审批'))
  r=req('POST','/flows/runs',dict(workflowId='pay_calculation_approval',workflowVersion=flow_versions['pay_calculation_approval'],recordId=c['id'],recordVersion=c['version'],requestId=str(uuid.uuid4())));fixture.register('runs',r['id'])
  r=req('GET','/flows/runs/'+r['id'],s=rv);contenders.append((c,r))
 def decision(item):
  c,r=item;return call(rv,'POST','/api/flows/runs/'+r['id']+'/decision',json=dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision='APPROVE',comment=tag,patch={}))
 with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(decision,contenders))
 result_rows=rows("SELECT id FROM model_record WHERE model_id='pay_result' AND data->'calculation'->>'id' IN ("+values(c['id'] for c,r in contenders)+")")
 for x in result_rows:fixture.register('records',x['id'])
 check('Concurrent periods preserve cumulative integrity',len(result_rows)==1 and sum(r.status_code==200 for r in responses)==1 and all(r.status_code in [200,400,409] for r in responses))
 print('Continuity acceptance passed',len(checks),flush=True)

if __name__=='__main__':
 try:main()
 finally:
  try:fixture.cleanup()
  finally:
   if a:
    for name in users:
     u=next(x for x in req('GET','/admin/users') if x['username']==name)
     req('PUT','/admin/users/'+name+'/state',dict(version=u['version'],enabled=False))
   (OUT/('acceptance-'+tag+'.json')).write_text(json.dumps({'tag':tag,'checks':checks,'fixtureId':fixture.id,'usersDisabled':users},ensure_ascii=False,indent=2),'utf-8')
