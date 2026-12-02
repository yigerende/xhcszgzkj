"""Install empty people/finance applications through existing audited APIs.
Never assigns business roles to real employees or resets administrator changes.
"""
import json,sys
from pathlib import Path
from copy import deepcopy
import configure_research as base
ROOT=base.ROOT
base.RECEIPT=ROOT/'.local/people-finance-configuration-receipt.json'
base.state=json.loads(base.RECEIPT.read_text('utf-8')) if base.RECEIPT.exists() else {}
state=base.state
req=base.request;grant=base.grant;scope=base.scope;persist=base.persist
MANIFEST=ROOT/'configurations/people-finance/manifest.json'

def menu(key,name,page,parent=None,sort=0,roles=None):
 state.setdefault('menus',{})
 if key in state['menus']:return state['menus'][key]
 if parent is not None and page is None:page='workspace'
 old=next((r for r in req('GET','/admin/menus') if page not in [None,'workspace'] and r['pageKey']==page),None)
 if old:mid=old['id']
 else:mid=req('POST','/admin/menus',dict(name=name,kind='TOP_MENU' if parent is None else 'SIDE_MENU',parentId=parent,pageKey=page,icon='layers',sortOrder=sort,enabled=True,minLevel=0,description='人事与财务 · 通用引擎配置应用'))['id']
 state['menus'][key]=mid;persist();grant(mid,list(dict.fromkeys(roles or ['ADMIN'])),True);return mid

def category(kind,name,parent=None):
 key='category:'+kind+':'+str(parent)+':'+name
 if key in state:return state[key]
 rows=req('GET','/admin/engine-categories/'+kind+'?pageSize=1000'+('&parentId='+parent if parent else ''))['items']
 old=next((r for r in rows if r['name']==name),None)
 if old:cid=old['id']
 else:cid=req('POST','/admin/engine-categories/'+kind,dict(name=name,description='人事与财务正式配置，用户可在后台调整',sortOrder=40,parentId=parent))['id']
 state[key]=cid;persist();return cid

def finish_menu_layout(m):
 if state.get('personalMenuLayout')==2:return
 all_roles=['ADMIN','EMPLOYEE',*m['roles']]
 groups={name:menu('self-group:'+name,name,None,state['menus']['self'],i*10,all_roles) for i,name in enumerate(['个人资料','人事办理','考勤服务','学习成长','费用与薪酬'],1)}
 personal={'hr_profile':'个人资料','hr_contract':'个人资料','hr_performance':'个人资料','hr_probation':'人事办理','hr_transfer':'人事办理','hr_offboarding':'人事办理','hr_leave':'考勤服务','hr_overtime':'考勤服务','hr_attendance_fix':'考勤服务','hr_course':'学习成长','hr_training_plan':'学习成长','hr_training_record':'学习成长','fin_expense':'费用与薪酬','pay_slip':'费用与薪酬'}
 for mid,group in personal.items():
  item=next(x for x in m['models'] if x['id']==mid);current=req('GET','/admin/menus/'+state['menus'][mid])
  if current['parentId']!=groups[group]:
   if current['version']!=2:raise RuntimeError('Menu was edited; preserve and review: '+mid)
   body={k:current[k] for k in ['name','kind','parentId','pageKey','icon','sortOrder','enabled','minLevel','description','version']};body['parentId']=groups[group];body['description']='人事与财务 · 通用引擎配置应用'
   req('PUT','/admin/menus/'+current['id'],body)
  if item['group'].startswith('人事'):
   menu('operator:'+mid,item['name'],'model-view:'+mid+':main',state['menus']['group:'+item['group']],20,['ADMIN','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER','PEOPLE_EXECUTIVE'])
  # Remove redundant personal-view entries made before the final grouped layout.
  key='mine:'+mid
  if key in state['menus']:
   old=req('GET','/admin/menus/'+state['menus'][key],missing=True)
   if old:req('DELETE','/admin/menus/'+old['id']+'?version='+str(old['version']))
   del state['menus'][key];persist()
 for mid in ['hr_course','hr_training_plan']:
  scope(mid,'read','ALL',all_roles)
  resource=state['scope:'+mid+':read:ALL:'+base.fingerprint({})[:10]]
  state.pop('grant:'+resource,None);grant(resource,all_roles,True)
 # Training cost is HR-only even though the employee can read the training schedule.
 tag='protected:hr_training_plan:budget'
 if tag not in state:state[tag]=req('POST','/admin/model-security/hr_training_plan/fields',{'field':'budget'});persist()
 grant(state[tag]['read_resource'],['ADMIN','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER'],True)
 grant(state[tag]['write_resource'],['ADMIN','HR_OPERATOR','TRAINING_MANAGER'],True)
 state['personalMenuLayout']=2;persist()

def install_portal(name,roles,mids,menu_ids):
 key='portal:'+name
 if key in state:return
 cid=category('portals',name.replace('门户','管理'))
 audience=[dict(type='ROLE',id=r,descendants=False,minLevel=0,maxLevel=100) for r in roles]
 widgets=[dict(id='quick',type='links',title='常用业务',span=12,pageId='main',desktopVisible=True,mobileVisible=True,mobileOrder=0,menuIds=menu_ids[:8]),dict(id='tasks',type='work',title='待处理审批',span=4,pageId='main',desktopVisible=True,mobileVisible=True,mobileOrder=1,mode='tasks')]
 for i,mid in enumerate(mids):widgets.append(dict(id='records_'+str(i),type='records',title=mid['name'],sourceId=mid['id'],span=8 if i==0 else 6,pageId='main',desktopVisible=True,mobileVisible=True,mobileOrder=2+i))
 widgets.append(dict(id='source_notice',type='text',title='业务来源与办理说明',span=12,pageId='main',desktopVisible=True,mobileVisible=True,mobileOrder=20,blocks=[dict(type='paragraph',text='工资确认与发放必须经过审批并留痕。飞书考勤、金蝶、银行和税务申报尚未连接；手工核对内容须记录来源依据。')]))
 config=dict(name=name,theme='blue',columns=12,gap=20,pages=[dict(id='main',title='工作台')],autoAssign=False,isDefault=False,priority=40,audience=audience,banner=dict(visible=True,title='每一项业务，都有明确的责任与依据',subtitle='待办、台账与协作入口，按当前权限呈现。',showGreeting=True),widgets=widgets)
 p=req('POST','/admin/portals',{**config,'categoryId':cid});state[key]=p['id'];persist()
 req('POST','/admin/portals/'+p['id']+'/publish',{'version':p['version']})

def main():
 m=json.loads(MANIFEST.read_text('utf-8'));base.a=base.login('admin')
 existing=req('GET','/admin/roles')
 for code,name in m['roles'].items():
  if not any(r['code']==code for r in existing):req('POST','/admin/roles',dict(code=code,name=name,description='由管理员按真实职责分配，初始化不向员工自动授予敏感业务权限。'))
 all_roles=['ADMIN','EMPLOYEE',*m['roles']]
 roots={k:category('models',k) for k in ['人事管理','财务管理']}
 cats={g:category('models',g.split('·')[1],roots['人事管理' if g.startswith('人事') else '财务管理']) for g in sorted({x['group'] for x in m['models']})}
 flow_cats={k:category('flows',k) for k in roots}
 # Create references first, temporarily omitting links that require published source versions.
 for item in m['models']:
  old=req('GET','/admin/models/'+item['id'],missing=True)
  if old is None:
   body={k:deepcopy(item[k]) for k in ['id','name','description','schema']};body['schema']['presentation'].pop('dataLinks',None)
   old=req('POST','/admin/models',{**body,'categoryId':cats[item['group']]});state['models:'+item['id']]=base.fingerprint(old['schema']);persist()
 versions={}
 for item in m['models']:
  old=base.install_definition('models',item,cats[item['group']]);versions[item['id']]=old['published_version'];print('Model:',item['id'],flush=True)
 state['modelVersions']=versions;persist()
 hr=['ADMIN','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER'];pay=['ADMIN','PAYROLL_OPERATOR','PAYROLL_REVIEW','PAYROLL_CASHIER'];executive=['ADMIN','PEOPLE_EXECUTIVE']
 self_menu=menu('self','员工自助',None,sort=50,roles=all_roles)
 hr_menu=menu('hr','人事管理',None,sort=55,roles=hr+executive)
 pay_menu=menu('finance','财务管理',None,sort=60,roles=pay+executive)
 groupmenus={g:menu('group:'+g,g.split('·')[1]+'管理',None,hr_menu if g.startswith('人事') else pay_menu,10+i,hr+executive if g.startswith('人事') else pay+executive) for i,g in enumerate(sorted(cats))}
 self_ids={'hr_leave','hr_overtime','hr_attendance_fix','hr_probation','hr_transfer','hr_offboarding','fin_expense','pay_slip'}
 for i,item in enumerate(m['models']):
  mid=item['id'];roles=item['readRoles'];parent=self_menu if mid in self_ids else groupmenus[item['group']]
  menu(mid,item['name'],'model:'+mid,parent,10+i,roles)
  if item['personal'] and mid not in self_ids and state.get('personalMenuLayout')!=2:menu('mine:'+mid,'我的'+item['name'],'model-view:'+mid+':mine',self_menu,60+i,all_roles)
  for op in ['read','create','edit','delete']:
   r=roles if op=='read' else item['createRoles'] if op=='create' else item['writeRoles'] if op=='edit' else (['ADMIN','HR_OPERATOR'] if item['group'].startswith('人事') else ['ADMIN','PAYROLL_OPERATOR'])
   grant('model:'+mid+':'+op,r,True)
  admins=hr+executive if item['group'].startswith('人事') else pay+executive
  scope(mid,'read','ALL',admins)
  scope(mid,'edit','ALL',item['writeRoles'] if 'EMPLOYEE' not in item['writeRoles'] else (hr if item['group'].startswith('人事') else pay))
  if item['personal']:scope(mid,'read','PERSON_FIELD',all_roles,{'field':'person'})
 # Every common grant remains subject to menu ancestry and model/data grants.
 for p in ['records:read','records:write','directory:select','portals:read','workflow:read','workflow:start']:grant(p,all_roles)
 for p in ['workflow:tasks','workflow:approve']:grant(p,hr+pay)
 # Core profile contact/attachments are limited to HR and the person's explicit field grants.
 for key in ['phone','emergency','attachments']:
  tag='protected:hr_profile:'+key
  if tag not in state:state[tag]=req('POST','/admin/model-security/hr_profile/fields',{'field':key});persist()
  r=state[tag];grant(r['read_resource'],hr,True);grant(r['write_resource'],hr,True)
 for a in m['actions']:
  action=deepcopy(a);action['modelVersion']=versions[action['modelId']]
  if 'targetModel' in action['definition']:action['definition']['targetVersion']=versions[action['definition']['targetModel']]
  for step in action['definition'].get('steps',[]):
   step['targetVersion']=versions[step['targetModel']]
   if 'query' in step:step['query']['version']=versions[step['query']['modelId']]
  old=next((r for r in req('GET','/admin/business-actions?modelId='+action['modelId']+'&modelVersion='+str(action['modelVersion'])) if r['id']==action['id']),None)
  if old is None:old=req('POST','/admin/business-actions',{k:action[k] for k in ['id','name','modelId','modelVersion','definition']})
  if base.fingerprint(old['definition'])!=base.fingerprint(action['definition']):raise RuntimeError('Existing action differs; preserved: '+action['id'])
  if not old['published_version']:old=req('POST','/admin/business-actions/'+action['id']+'/publish',{'version':old['version']})
  grant('action:'+action['id']+':execute',action['roles'],True)
 for f in m['flows']:
  base.install_definition('flow-designs',f,flow_cats[f['group']]);grant('flow:'+f['id']+':start',f['startRoles'],True)
 finish_menu_layout(m)
 install_portal('人事门户',hr,[next(x for x in m['models'] if x['id']==mid) for mid in ['hr_profile','hr_training_plan','hr_attendance_month']],[state['menus'][mid] for mid in ['hr_profile','hr_contract','hr_training_plan','hr_attendance_month']])
 install_portal('财务门户',pay+executive,[next(x for x in m['models'] if x['id']==mid) for mid in ['pay_batch','pay_calculation','pay_payment']],[state['menus'][mid] for mid in ['pay_batch','pay_calculation','pay_result','pay_payment']])
 state['status']='INSTALLED';state['manifestHash']=base.fingerprint(m);persist()
 print('Installed empty HR/finance configuration. External integrations are disconnected.',flush=True)

if __name__=='__main__':main()
