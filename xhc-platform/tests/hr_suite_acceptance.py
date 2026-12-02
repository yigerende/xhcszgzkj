"""Real HR configuration, employee privacy, approval output and account lifecycle checks."""
import json,uuid,secrets,sys
from pathlib import Path
from smoke import ROOT,login,client,call,check,checks
from fixture_cleanup import FixtureCleanup
from cleanup_test_data import rows,values
OUT=ROOT/'docs/verification/hr-suite-20261117';OUT.mkdir(parents=True,exist_ok=True)
tag='hrs_'+uuid.uuid4().hex[:8];users=[];fixture=FixtureCleanup();a=None
receipt=json.loads((ROOT/'.local/hr-suite-configuration-receipt.json').read_text('utf-8'))
base='/portal/'+receipt['directoryId']+'/directory/'+receipt['directoryWidget']
def req(method,path,body=None,s=None,status=200):
 response=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if response.status_code!=status:raise AssertionError(f'{method} {path}: {response.status_code} {response.text[:300]} (expected {status})')
 return response.json() if response.content else {}
def identity(role):
 u=tag+'_'+str(len(users));pw=secrets.token_urlsafe(24)
 req('POST','/admin/users',dict(username=u,displayName='HR整体验收 '+role,orgId='c5d383fc-c4fd-45c2-8b91-866cf8749e14',securityLevel=50,roles=['EMPLOYEE']+([] if role=='EMPLOYEE' else [role]),positions=[],password=pw));users.append(u)
 s=client();t=call(s,'GET','/api/auth/csrf').json();assert call(s,'POST','/api/auth/login',data={'username':u,'password':pw},headers={t['headerName']:t['token']}).status_code==200;t=call(s,'GET','/api/auth/csrf').json();s.headers[t['headerName']]=t['token'];return u,s
def create(model,data,s=None):
 v=req('GET','/models/'+model,s=s)['version'];result=req('POST','/models/'+model+'/records',dict(schemaVersion=v,requestId=str(uuid.uuid4()),draft=False,data=data),s=s);fixture.register('records',result['id']);return result
def main():
 global a
 a=login('admin');emp,e=identity('EMPLOYEE');other,o=identity('EMPLOYEE');hr,h=identity('HR_REVIEW')
 for who in [emp,other]:create('hr_private_profile',dict(title='HR验收个人资料',person={'id':who,'label':who},legal_name='仅用于验证',identity_no='TEST-NOT-REAL',education='本科'))
 profile=req('GET',base+'/people/'+emp,s=h);check('HR receives configured profile sections',any(s['id']=='private' for s in profile['sections']))
 own=req('GET',base+'/people/'+emp+'/sections/private',s=e);check('Employee sees own private record only',own['total']==1 and own['items'][0]['data']['person']['id']==emp)
 req('GET',base+'/people/'+other+'/sections/private',s=e,status=403);check('Another employee private records denied',True)
 check('Contact permission isolated from private data',not req('GET',base+'/people/'+emp,s=e)['canEditContact'])
 req('PUT',base+'/people/'+other+'/password',{'version':1,'password':secrets.token_urlsafe(16)},s=e,status=403);check('Employee cannot reset colleague password',True)
 req('PUT',base+'/people/'+hr+'/password',{'version':1,'password':secrets.token_urlsafe(16)},s=h,status=403);check('HR cannot reset privileged admin account',True)
 old=req('GET',base+'/people/'+emp,s=h);newpw=secrets.token_urlsafe(24)
 req('PUT',base+'/people/'+emp+'/password',{'version':old['person']['version'],'password':newpw},s=h)
 check('Password reset invalidates prior employee session',call(e,'GET','/api/auth/me').status_code==401)
 req('PUT',base+'/people/'+emp+'/password',{'version':old['person']['version'],'password':newpw},s=h,status=409);check('Stale password reset rejected',True)
 c=req('GET',base+'/people/'+other,s=h)['person'];payload=dict(version=c['contact_version'],phone='TEST-ONLY',email='',location='测试位置',mobile='',employeeNo='',jobTitle='测试职务',jobGrade='')
 req('PUT',base+'/people/'+other+'/contact',payload,s=h);req('PUT',base+'/people/'+other+'/contact',payload,s=h,status=409);check('HR public contact edit uses version control',True)
 # A real Flowable approval produces a linked, immutable result ledger.
 data=dict(title='HR验收奖惩申请',person={'id':emp,'label':emp},kind='表彰',event_date='2026-11-17',reason='仅验证通用配置，不是真实人事事项',decision='验证通过',amount=0,policy='测试制度')
 request=create('hr_reward_request',data)
 run=req('POST','/flows/runs',dict(workflowId='hr_reward_request_approval',workflowVersion=1,recordId=request['id'],recordVersion=request['version'],requestId=str(uuid.uuid4())));fixture.register('runs',run['id'])
 task=req('GET','/flows/runs/'+run['id'],s=h)
 req('POST','/flows/runs/'+run['id']+'/decision',dict(version=task['version'],recordVersion=task['recordVersion'],taskId=task['taskId'],decision='APPROVE',comment='仅用于自动验收',patch={}),s=h)
 output=rows("SELECT id FROM model_record WHERE model_id='hr_reward_record' AND data->'source'->>'id'='"+request['id']+"'")
 for x in output:fixture.register('records',x['id'])
 check('Approval generates exactly one result with source reference',len(output)==1)
 detail=req('GET','/models/hr_reward_record/records/'+output[0]['id']);check('Approved result is immutable',not detail['can_edit'])
 req('POST','/models/hr_reward_record/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),draft=False,data=data|{'confirmed':'已确认','source':{'id':request['id'],'label':'来源'}}),status=403);check('Direct result creation cannot bypass approval',True)
 req('DELETE','/admin/users/'+other+'?version=999999',status=409);check('Delete protects concurrent edits',True)
 v=next(x for x in req('GET','/admin/lists/users?q='+other)['items'] if x['username']==other)['version'];req('DELETE','/admin/users/'+other+'?version='+str(v))
 check('Deleted account disappears from normal people list',not req('GET','/admin/lists/users?q='+other)['items'])
 check('Deleted account session revoked',call(o,'GET','/api/auth/me').status_code==401)
 req('PUT','/admin/users/'+other+'/state',{'version':v+1,'enabled':True},status=404);check('Recycle cannot be bypassed with enable endpoint',True)
 req('POST','/admin/users/'+other+'/restore',{'version':v+1,'enabled':False});restored=req('GET','/admin/lists/users?q='+other)['items'][0];check('Restore keeps account disabled',not restored['enabled'])
 check('Formal installed configuration complete',receipt.get('status')=='INSTALLED')
 check('Cleanup retained 26 OA employees and admin',rows("SELECT count(*) AS n FROM app_user WHERE deleted_at IS NULL AND enabled AND username NOT LIKE '"+tag+"%' ")[0]['n']==27)
def finish():
 try:fixture.cleanup()
 finally:
  for u in users:
   current=next((x for x in req('GET','/admin/lists/users?q='+u)['items'] if x['username']==u),None)
   if current:req('DELETE','/admin/users/'+u+'?version='+str(current['version']))
  (OUT/'api-acceptance.json').write_text(json.dumps({'checks':checks,'fixtures':users,'cleanup':str(fixture.path)},ensure_ascii=False,indent=2),'utf-8')
if __name__=='__main__':
 try:main()
 finally:finish()
