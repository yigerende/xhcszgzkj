"""Approval and directory recycle acceptance, using only registered temporary business data."""
import json,uuid,time
from pathlib import Path
import hr_suite_acceptance as h
from smoke import checks,check
from cleanup_test_data import rows
OUT=h.OUT/'approval-lifecycle.json';directory=[];all_records={};defs={};ran=[]
def req(*args,**kw):return h.req(*args,**kw)
def make(mid,overrides=None):
 if mid not in defs:defs[mid]=req('GET','/models/'+mid)
 schema=defs[mid]['schema'];data={'title':'HR验收 '+h.tag+' '+mid}
 for f in schema['fields']:
  key=f['key'];kind=f['type']
  if key=='title' or not f.get('required'):continue
  if kind in ['text','textarea']:data[key]={'period':'2026-11','year':'2026','phone':'TEST-ONLY'}.get(key,'验收 '+h.tag+' '+uuid.uuid4().hex[:6])
  elif kind=='person':data[key]=person
  elif kind=='department':data[key]={'id':org,'label':'验收所属部门'}
  elif kind=='select':data[key]=f['options'][0]
  elif kind in ['number','money']:data[key]=10
  elif kind=='date':data[key]='2026-11-17'
  elif kind=='datetime':data[key]='2026-11-17T09:00'
  elif kind=='reference':
   target=f['config']['target']
   if target not in all_records:all_records[target]=make(target)
   r=all_records[target];data[key]={'id':r['id'],'label':r['data']['title']}
 data.update(overrides or {})
 result=h.create(mid,data);return result

def flow(mid,record,fid,patch=None,decision='APPROVE'):
 version=req('GET','/admin/flow-designs/'+fid)['published_version']
 run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=version,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())));h.fixture.register('runs',run['id'])
 current=req('GET','/flows/runs/'+run['id'],s=reviewer)
 req('POST','/flows/runs/'+run['id']+'/decision',dict(version=current['version'],recordVersion=current['recordVersion'],taskId=current['taskId'],decision=decision,comment='仅用于验收',patch=patch or {}),s=reviewer)
 final=req('GET','/flows/runs/'+run['id']);check(fid+' '+decision,final['status']==('APPROVED' if decision=='APPROVE' else 'REJECTED'));ran.append(fid)
 return final

def jobs(mid,r,target,key,expected):
 for _ in range(30):
  found=req('GET','/models/'+mid+'/records/'+r['id']+'/action-jobs/page',s=reviewer)['items']
  if found and found[0]['status']!='PENDING':break
  time.sleep(.3)
 check(mid+' scheduled change succeeded',bool(found) and found[0]['status']=='SUCCESS')
 result=req('GET','/models/'+target+'/records/'+all_records[target]['id'])
 check(mid+' updates linked target',result['data'].get(key)==expected)

def main():
 global person,org,reviewer
 h.a=h.login('admin');emp,employee=h.identity('EMPLOYEE');_,reviewer=h.identity('HR_REVIEW');person={'id':emp,'label':emp};org='c5d383fc-c4fd-45c2-8b91-866cf8749e14'
 all_records['hr_private_profile']=make('hr_private_profile');all_records['hr_contract']=make('hr_contract',{'status':'已签订'})
 for mid,fid,patch in [(m,m+'_approval',None) for m in ['hr_reward_request','hr_asset_request','hr_recruit_request','hr_offer','hr_benefit','hr_leave_balance','hr_shift','hr_training_request','hr_contract','hr_training_plan','hr_attendance_month']]+[('hr_service','hr_service_approval',{'response':'已办理测试证明'})]:
  r=make(mid,{'used':2,'entitlement':16,'carried':0} if mid=='hr_leave_balance' else None);flow(mid,r,fid,patch)
  if mid in ['hr_reward_request','hr_asset_request']:
   output={'hr_reward_request':'hr_reward_record','hr_asset_request':'hr_asset_record'}[mid]
   result=rows("SELECT id FROM model_record WHERE model_id='"+output+"' AND data->'source'->>'id'='"+r['id']+"'")
   for row in result:h.fixture.register('records',row['id'])
   check(output+' exactly one result',len(result)==1)
  if mid=='hr_service':check('HR completes service response',req('GET','/models/hr_service/records/'+r['id'])['data']['response']=='已办理测试证明')
 r=make('hr_profile_change',{'personal_phone':'TEST-CHANGE','personal_email':'','address':'测试地址','emergency_name':'测试联系人','emergency_relation':'其他','emergency_phone':'TEST-CONTACT'});flow('hr_profile_change',r,'hr_profile_change_approval');jobs('hr_profile_change',r,'hr_private_profile','personal_phone','TEST-CHANGE')
 r=make('hr_contract_change',{'start':'2026-11-17','end':'2027-11-17','status':'已签订'});flow('hr_contract_change',r,'hr_contract_change_approval');jobs('hr_contract_change',r,'hr_contract','end','2027-11-17')
 r=make('hr_asset_request');flow('hr_asset_request',r,'hr_asset_request_approval',decision='REJECT')
 check('Rejected asset request has no result',not rows("SELECT id FROM model_record WHERE model_id='hr_asset_record' AND data->'source'->>'id'='"+r['id']+"'"))
 # User-submitted person references cannot create records on behalf of another employee.
 r=defs['hr_service'];req('POST','/models/hr_service/records',dict(schemaVersion=r['version'],requestId=str(uuid.uuid4()),draft=False,data={'title':'非法代办测试','person':{'id':'admin','label':'admin'},'kind':'在职证明','purpose':'验证本人范围'}),s=employee,status=403);check('Employee cannot forge another person',True)
 # Ensure deleted directory entries never surface in old selectors or overview.
 opts=req('GET','/admin/access/options');deleted_org={x['id'] for x in rows('SELECT id FROM org_unit WHERE deleted_at IS NOT NULL')};deleted_pos={x['id'] for x in rows('SELECT id FROM app_position WHERE deleted_at IS NOT NULL')}
 check('Access selector excludes recycled departments',not any(x['id'] in deleted_org for x in opts['units']))
 check('Access selector excludes recycled positions',not any(x['id'] in deleted_pos for x in opts['positions']))
 check('Legacy positions exclude recycled positions',not any(x['id'] in deleted_pos for x in req('GET','/admin/positions')))
 check('Overview counts current directory only',req('GET','/admin/overview')['orgUnits']==len(req('GET','/admin/org')))
 root=next(x for x in req('GET','/admin/org') if x['parentId'] is None)
 req('DELETE','/admin/directory-recycle/organizations/'+root['id']+'?version='+str(root['version']),status=409);check('Root company deletion protected',True)
 dept=req('POST','/admin/org',dict(name='验收临时部门 '+h.tag,parentId=org,kind='DEPARTMENT'))['id'];directory.append(('organizations',dept))
 post=req('POST','/admin/positions',dict(name='验收临时岗位 '+h.tag,orgId=dept))['id'];directory.append(('positions',post))
 req('DELETE','/admin/directory-recycle/organizations/'+dept+'?version=1',status=409);check('Department with position cannot be deleted',True)
 req('DELETE','/admin/directory-recycle/positions/'+post+'?version=999999',status=409);check('Position recycle checks version',True)
 req('DELETE','/admin/directory-recycle/positions/'+post+'?version=1');req('DELETE','/admin/directory-recycle/organizations/'+dept+'?version=1')
 req('POST','/admin/directory-recycle/positions/'+post+'/restore',{'version':2},status=409);check('Parent must be restored first',True)
 req('POST','/admin/directory-recycle/organizations/'+dept+'/restore',{'version':2});req('POST','/admin/directory-recycle/positions/'+post+'/restore',{'version':2})
 check('Directory restore keeps disabled',not next(x for x in req('GET','/admin/org') if x['id']==dept)['enabled'] and not next(x for x in req('GET','/admin/positions') if x['id']==post)['enabled'])
 req('GET','/admin/directory-recycle/organizations',s=employee,status=403);check('Employee cannot use directory recycle bin',True)

if __name__=='__main__':
 error=None
 try:main()
 except Exception as e:error=str(e);raise
 finally:
  # Recover outputs linked to registered requests even if an assertion failed.
  for model in ['hr_reward_record','hr_asset_record']:
   for row in rows("SELECT id FROM model_record WHERE model_id='"+model+"' AND data->'source'->>'id' IN ("+','.join("'"+x+"'" for x in h.fixture.records)+")") if h.fixture.records else []:h.fixture.register('records',row['id'])
  h.fixture.cleanup()
  for u in h.users:
   current=next((x for x in req('GET','/admin/lists/users?q='+u)['items'] if x['username']==u),None)
   if current:req('DELETE','/admin/users/'+u+'?version='+str(current['version']))
  for kind,id in reversed(directory):
   items=req('GET','/admin/positions' if kind=='positions' else '/admin/org');item=next((x for x in items if x['id']==id),None)
   if item:req('DELETE','/admin/directory-recycle/'+kind+'/'+id+'?version='+str(item['version']))
  OUT.write_text(json.dumps({'checks':checks,'flows':ran,'error':error,'cleanup':str(h.fixture.path)},ensure_ascii=False,indent=2),'utf-8')
