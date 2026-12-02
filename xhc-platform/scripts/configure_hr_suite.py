"""Additive HR upgrade through audited APIs. Preserves existing definitions and user edits."""
import json
from copy import deepcopy
from pathlib import Path
import configure_research as b
ROOT=b.ROOT; b.RECEIPT=ROOT/'.local/hr-suite-configuration-receipt.json';b.state=json.loads(b.RECEIPT.read_text('utf-8')) if b.RECEIPT.exists() else {};state=b.state
r=b.request
HR=['ADMIN','HR_OPERATOR','HR_REVIEW'];ALL=['ADMIN','EMPLOYEE','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER','PAYROLL_OPERATOR','PAYROLL_REVIEW','PAYROLL_CASHIER','PEOPLE_EXECUTIVE']
def cat(kind,name,parent=None):
 key='category:'+kind+':'+str(parent)+':'+name
 if key in state:return state[key]
 candidates=r('GET','/admin/engine-categories/'+kind+'?pageSize=1000'+('&parentId='+parent if parent else ''))['items'];old=next((v for v in candidates if v['name']==name),None)
 cid=old['id'] if old else r('POST','/admin/engine-categories/'+kind,dict(name=name,parentId=parent,sortOrder=100,description='人事全生命周期配置'))['id'];state[key]=cid;b.persist();return cid
def menu(key,name,page,parent,sort=100,roles=HR,icon='users'):
 key='menu:'+key
 existing=r('GET','/admin/menus')
 if key in state and any(v['id']==state[key] for v in existing):return state[key]
 old=next((v for v in existing if v['parentId']==parent and v['name']==name and v['pageKey']==page),None)
 mid=old['id'] if old else r('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=parent,pageKey=page,icon=icon,sortOrder=sort,enabled=True,minLevel=0,description='人事全生命周期 · 配置应用'))['id'];state[key]=mid;b.persist();b.grant(mid,roles,not bool(old));return mid
def main():
 b.a=b.login('admin');manifest=json.loads((ROOT/'configurations/hr-suite/manifest.json').read_text('utf-8'));mods=manifest['models']
 root=next(x['id'] for x in r('GET','/admin/menus') if x['name']=='人事管理' and x['parentId'] is None);selfroot=next(x['id'] for x in r('GET','/admin/menus') if x['name']=='员工自助')
 cats={kind:cat(kind,'人事管理') for kind in ['models','flows']}
 groups={g:cat('models',g,cats['models']) for g in dict.fromkeys(x['group'] for x in mods)}
 flowgroups={g:cat('flows',g,cats['flows']) for g in dict.fromkeys(x['group'] for x in manifest['flows'])}
 # Create all definitions before publication so references resolve without duplicate data sources.
 for item in mods:
  old=r('GET','/admin/models/'+item['id'],missing=True)
  if old is None:
   old=r('POST','/admin/models',{k:deepcopy(item[k]) for k in ['id','name','description','schema']}|{'categoryId':groups[item['group']]});state['models:'+item['id']]=b.fingerprint(old['schema']);b.persist()
  elif b.fingerprint(old['schema'])!=state.get('models:'+item['id']):raise RuntimeError('Preserved changed definition: '+item['id'])
 for item in mods:
  old=r('GET','/admin/models/'+item['id'])
  if not old['published_version']:old=r('POST','/admin/models/'+item['id']+'/publish',{'version':old['version']})
  state['models:'+item['id']]=b.fingerprint(old['schema']);state['version:'+item['id']]=old['published_version'];b.persist();print('Published',item['id'],flush=True)
 group_aliases={'员工档案':'人员管理','考勤假期':'考勤管理','培训发展':'培训管理'}
 groupmenus={g:menu(g,group_aliases.get(g,g),'workspace',root,50+i*10,HR) for i,g in enumerate(groups)}
 selfgroup=menu('self','人事服务','workspace',selfroot,25,ALL,'addressBook')
 for i,item in enumerate(mods):
  mid=item['id'];menu(mid,item['name'],'model-view:'+mid+':main',groupmenus[item['group']],10+i,HR,item['icon'])
  if item['personal']:menu('self:'+mid,'我的'+item['name'],'model-view:'+mid+':mine',selfgroup,10+i,ALL,item['icon'])
  for op in ['read','create','edit','delete']:b.grant('model:'+mid+':'+op,item['readRoles'] if op=='read' else item['createRoles'] if op=='create' else item['writeRoles'] if op=='edit' else HR,True)
  b.scope(mid,'read','ALL',HR);b.scope(mid,'edit','ALL',HR)
  if item['personal']:b.scope(mid,'read','PERSON_FIELD',ALL,{'field':'person'})
  if item['employeeCreate']:b.scope(mid,'edit','PERSON_FIELD',ALL,{'field':'person'})
 for permission in ['records:read','records:write','directory:read','directory:select','portals:read','workflow:read','workflow:start']:b.grant(permission,ALL)
 for permission in ['workflow:tasks','workflow:approve','users:password-reset','directory:manage']:b.grant(permission,HR)
 for item in manifest['actions']:
  old=next((a for a in r('GET','/admin/business-actions?modelId='+item['modelId']+'&modelVersion=1') if a['id']==item['id']),None)
  if old is None:old=r('POST','/admin/business-actions',{k:item[k] for k in ['id','name','modelId','modelVersion','definition']})
  if b.fingerprint(old['definition'])!=b.fingerprint(item['definition']):raise RuntimeError('Preserved changed action '+item['id'])
  if not old['published_version']:r('POST','/admin/business-actions/'+item['id']+'/publish',{'version':old['version']})
  b.grant('action:'+item['id']+':execute',item['roles'],True)
 for item in manifest['flows']:
  old=r('GET','/admin/flow-designs/'+item['id'],missing=True)
  if old is None:b.install_definition('flow-designs',item,flowgroups[item['group']])
  elif b.fingerprint(old['definition'])!=state.get('flow-designs:'+item['id']):raise RuntimeError('Preserved changed flow '+item['id'])
  elif not old['published_version']:r('POST','/admin/flow-designs/'+item['id']+'/publish',{'version':old['version']})
  b.grant('flow:'+item['id']+':start',item['startRoles'],True);print('Flow',item['id'],flush=True)
 # Supplement source-field protection for sensitive recruiting decisions and account-independent private data.
 for mid,fields in {'hr_offer':['monthly_salary'],'hr_candidate':['phone','email','resume'],'hr_private_profile':['identity_no','personal_phone','address','emergency_phone']}.items():
  for field in fields:
   key='field:'+mid+':'+field
   if key not in state:state[key]=r('POST','/admin/model-security/'+mid+'/fields',{'field':field});b.persist()
   b.grant(state[key]['read_resource'],ALL if mid=='hr_private_profile' else HR,True);b.grant(state[key]['write_resource'],HR,True)
 configure_directory(mods);configure_portal(root,groupmenus)
 state['status']='INSTALLED';state['manifestHash']=b.fingerprint(manifest);b.persist()
def configure_directory(mods):
 if state.get('directoryInstalled'):return
 directory=next(p for p in r('GET','/admin/portals?pageSize=1000')['items'] if p['name']=='企业通讯录');p=r('GET','/admin/portals/'+directory['id']);backup=ROOT/'.local/hr-system-20261117/directory-before.json';backup.write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf-8')
 config=deepcopy(p['configuration'] if 'configuration' in p else p['draft']);widget=next(w for w in config['widgets'] if w['type']=='directory')
 sections=[]
 def add(id,title,model,create=False,view='main'):
  sections.append(dict(id=id,title=title,model=model,view=view,selfView='mine',personField='person',allowCreate=create))
 for id,title,model,create in [('employment','任职档案','hr_profile',True),('private','个人资料','hr_private_profile',True),('experience','教育与经历','hr_education',True),('contract','劳动合同','hr_contract',True),('certificate','资格证书','hr_certificate',True),('training','培训与学习','hr_training_record',True),('reward','奖惩记录','hr_reward_record',False),('assets','资产记录','hr_asset_record',False),('attendance','月度考勤','hr_attendance_month',True),('leave','假期余额','hr_leave_balance',True),('benefit','社保与福利','hr_benefit',True),('performance','绩效结果','pm_result',False),('onboarding','入职办理','hr_onboarding',True),('probation','转正办理','hr_probation',True),('transfer','调动记录','hr_transfer',True),('offboarding','离职交接','hr_offboarding',True),('services','人事服务','hr_service',True)]:add(id,title,model,create)
 widget['directoryProfile']={'accountActions':True,'sections':sections}
 saved=r('PUT','/admin/portals/'+p['id'],{'configuration':config,'version':p['version']});r('POST','/admin/portals/'+p['id']+'/publish',{'version':saved['version']});state['directoryInstalled']=True;state['directoryId']=p['id'];state['directoryWidget']=widget['id'];b.persist()
def configure_portal(root,groups):
 if state.get('portalInstalled'):return
 portal=next(p for p in r('GET','/admin/portals?pageSize=1000')['items'] if p['name']=='人事门户');p=r('GET','/admin/portals/'+portal['id']);(ROOT/'.local/hr-system-20261117/hr-portal-before.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf-8');c=deepcopy(p['configuration'] if 'configuration' in p else p['draft']);pid=c['pages'][0]['id']
 for id,title,model in [('hr_services','员工服务办理','hr_service'),('hr_hiring','招聘需求与编制','hr_recruit_request'),('hr_training','培训申请','hr_training_request')]:
  if any(w['id']==id for w in c['widgets']):continue
  c['widgets'].append(dict(id=id,type='records',title=title,sourceId=model,recordView='main',recordDisplay={},span=4,pageId=pid,mobileOrder=10+len(c['widgets']),desktopVisible=True,mobileVisible=True))
 saved=r('PUT','/admin/portals/'+p['id'],{'configuration':c,'version':p['version']});r('POST','/admin/portals/'+p['id']+'/publish',{'version':saved['version']});state['portalInstalled']=True;b.persist()
if __name__=='__main__':main()
