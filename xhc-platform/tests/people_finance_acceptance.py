"""Local configured HR/payroll acceptance; exact IDs are always cleaned in finally."""
import json,uuid,secrets
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client,check,checks
from fixture_cleanup import FixtureCleanup
from cleanup_test_data import rows,values
OUT=ROOT/'docs/verification/people-finance';OUT.mkdir(parents=True,exist_ok=True)
tag='人事工资验收-'+uuid.uuid4().hex[:8]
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
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,draft=draft),s,status)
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
 run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())))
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

def main():
 global a
 a=login('admin');emp,e=user('EMPLOYEE');other,o=user('EMPLOYEE');reviewer,rv=user('PAYROLL_REVIEW');hr,h=user('HR_REVIEW')
 person={'id':emp,'label':emp};dept={'id':'example','label':'example'}
 check('Common employee portal remains initial',req('GET','/portal/layout',s=e)['configuration']['name']=='员工门户')
 req('GET','/models/pay_calculation/records',s=e,status=403)
 req('GET','/models/pay_result/records',s=e,status=403)
 check('Personal slip initially empty',req('GET','/models/pay_slip/workspaces/main/records',s=e)['total']==0)
 # HR profile and training lifecycle.
 profile=create('hr_profile',dict(title=tag+' 员工档案',person=person,employee_no=tag,department=dept,employment='正式',status='在职',join_date='2026-01-01',phone='13800000000'))
 check('Employee reads own profile with sensitive fields removed','phone' not in detail('hr_profile',profile['id'],e)['data'])
 req('GET','/models/hr_profile/records/'+profile['id'],s=o,status=404)
 create('hr_profile',{**profile['data'],'title':tag+' duplicate'},status=409)
 leave=create('hr_leave',dict(title=tag+' 请假',person=person,kind='年假',start='2026-10-28',end='2026-10-28',hours=4,reason='验收'),s=e)
 create('hr_leave',{**leave['data'],'person':{'id':other,'label':other}},s=e,status=403)
 # Employee starts their own request; HR resolves through current role grants.
 run=req('POST','/flows/runs',dict(workflowId='hr_leave_approval',workflowVersion=1,recordId=leave['id'],recordVersion=leave['version'],requestId=str(uuid.uuid4())),s=e);fixture.register('runs',run['id'])
 run=req('GET','/flows/runs/'+run['id'],s=h)
 req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment=tag,patch={}),s=h)
 course=create('hr_course',dict(title=tag+' 安全课',kind='安全合规',trainer='验收讲师',hours=2,objectives='验证培训',status='可报名'))
 plan=create('hr_training_plan',dict(title=tag+' 培训计划',course=reference(course),start='2026-10-28',end='2026-10-28',owner={'id':hr,'label':hr},capacity=50,status='报名中'))
 training=create('hr_training_record',dict(title=tag+' 培训成绩',plan=reference(plan),person=person,attended_hours=2,score=95,status='已通过',certificate=tag))
 check('Employee training record available',detail('hr_training_record',training['id'],e)['data']['score']==95)
 # Payroll source and controlled, atomic batch generation.
 standard=create('pay_standard',dict(title=tag+' 工资标准',person=person,department=dept,group=tag,effective_from='2026-01-01',status='启用',base=10000,post=1000,allowance=300,social_self=800,fund_self=500,social_company=1500,fund_company=500,exemption=5000,special_deduct=1000,policy_basis='仅验收参数，不是公司政策'))
 batch=create('pay_batch',dict(title=tag+' 月核算',period='2026-10',group=tag,basis='仅验收'))
 generated=action('pay_batch',batch,'pay_generate',concurrent=True)
 ids=generated['created']['drafts']['ids'];check('One salary draft generated',len(ids)==1)
 calculation=detail('pay_calculation',ids[0]);check('Policy review required before approval',calculation['data']['policy_check']=='未核对')
 action('pay_batch',batch,'pay_generate',status=409)
 edit('pay_calculation',calculation,{},status=400)
 calculation=edit('pay_calculation',calculation,dict(policy_check='已核对',prior_basis='验收：以前累计税基 0、已缴税 0',prior_taxable=0,prior_tax=0,gross=1,net=1))
 check('Server ignores tampered totals',calculation['data']['gross']==11300 and calculation['data']['tax']==120 and calculation['data']['net']==9880 and calculation['data']['company_cost']==13300)
 create('pay_result',dict(title=tag+' forged'),status=400)
 # A complete valid payload still cannot bypass the protected workflow-generated source.
 result_keys={f['key'] for f in req('GET','/models/pay_result')['schema']['fields']}
 forged={k:v for k,v in calculation['data'].items() if k in result_keys}
 forged.update(calculation=reference(calculation),status='已确认')
 create('pay_result',forged,status=403)
 confirmed=approve('pay_calculation',calculation,'pay_calculation_approval',rv,'pay_result')
 check('Confirmation is immutable and UI capabilities agree',confirmed['locked'] and not confirmed['can_edit'] and not confirmed['can_archive'])
 edit('pay_result',confirmed,{'net':1},status=409)
 req('POST','/models/pay_result/records/'+confirmed['id']+'/archive',{'version':confirmed['version']},status=409)
 payment=create('pay_payment',dict(title=tag+' 付款',result=reference(confirmed),person=person,period='2026-10',amount=9880,paid_on='2026-10-28',method='银行转账',bank_reference=tag))
 check('Reference ID linkage copied approved amounts',payment['data']['gross']==11300 and payment['data']['base']==10000)
 edit('pay_payment',payment,{'amount':1},status=400)
 slip=approve('pay_payment',payment,'pay_payment_approval',rv,'pay_slip')
 check('Employee reads published personal slip',detail('pay_slip',slip['id'],e)['data']['net']==9880)
 req('GET','/models/pay_slip/records/'+slip['id'],s=o,status=404)
 req('GET','/models/pay_slip/records/'+slip['id']+'/print',s=o,status=404)
 req('POST','/models/pay_slip/records/'+slip['id']+'/archive',{'version':slip['version']},s=e,status=403)
 for size in [10,50,100,1000]:check('Personal slip backend pagination '+str(size),req('GET','/models/pay_slip/workspaces/main/records?pageSize='+str(size),s=e)['pageSize']==size)
 req('GET','/models/pay_slip/workspaces/main/records?pageSize=20',s=e,status=400)
 check('No cross-person slip in scoped search',req('GET','/models/pay_slip/workspaces/main/records?q='+tag,s=o)['total']==0)
 check('Business audit exists for generated slip',req('GET','/models/pay_slip/records/'+slip['id']+'/history/page')['total']>0)
 check('No HR/payroll ID branches in Java',not any(any(k in p.read_text('utf-8') for k in ['pay_calculation','pay_slip','hr_profile']) for p in (ROOT/'server/src/main/java').rglob('*.java')))
 print('People/finance acceptance passed',len(checks),flush=True)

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
