"""Install a reviewed portable application through audited configuration APIs.
Repeat runs retain administrator edits. No sample records, integration credentials or user memberships.
"""
import json,sys
from pathlib import Path
from copy import deepcopy
import configure_research as base

ROOT=base.ROOT
def run(path):
 manifest=json.loads(path.read_text('utf-8'));app=manifest['id']
 if app not in ['supply-chain','marketing-collaboration','directory']:raise RuntimeError('Unreviewed configuration package')
 base.RECEIPT=ROOT/'.local'/('application-'+app+'-receipt.json');base.state=json.loads(base.RECEIPT.read_text('utf-8')) if base.RECEIPT.exists() else {};base.a=base.login('admin');base.UPGRADE='--reviewed-upgrade' in sys.argv
 state=base.state;req=base.request;grant=base.grant
 def category(kind,name,parent=None):
  key='category:'+kind+':'+name
  if key not in state:
   existing=req('GET','/admin/engine-categories/'+kind+'?pageSize=1000'+('&parentId='+parent if parent else ''))['items']
   row=next((r for r in existing if r['name']==name and r.get('parent_id')==parent),None)
   state[key]=row['id'] if row else req('POST','/admin/engine-categories/'+kind,dict(name=name,description=manifest['name']+'正式配置',sortOrder=60,parentId=parent))['id'];base.persist()
  return state[key]
 def menu(key,name,page,parent=None,icon='ledger',roles=None,sort=10):
  state.setdefault('menus',{})
  if key in state['menus']:
   grant(state['menus'][key],roles or ['ADMIN'],True);return state['menus'][key]
  m=req('POST','/admin/menus',dict(name=name,kind='TOP_MENU' if parent is None else 'SIDE_MENU',parentId=parent,pageKey=page or ('workspace' if parent else None),icon=icon,sortOrder=sort,enabled=True,minLevel=0,description=manifest['name']+' · 后台配置应用'))
  state['menus'][key]=m['id'];base.persist();grant(m['id'],roles or ['ADMIN'],True);return m['id']
 old_roles=req('GET','/admin/roles')
 for code,name in manifest['roles'].items():
  if not any(r['code']==code for r in old_roles):req('POST','/admin/roles',dict(code=code,name=name,description='按真实岗位分配，初始化不自动添加员工成员。'))
 roots={kind:category(kind,manifest['name']) for kind in ['models','flows']}
 cats={};versions={}
 for item in manifest['models']:
  group=item['group'];cats.setdefault(group,category('models',group,roots['models']))
  if req('GET','/admin/models/'+item['id'],missing=True) is None:
   created=req('POST','/admin/models',{**{k:deepcopy(item[k]) for k in ['id','name','description','schema']},'categoryId':cats[group]});state['models:'+item['id']]=base.fingerprint(created['schema']);base.persist()
 for item in manifest['models']:
  ready=base.install_definition('models',item,cats[item['group']]);versions[item['id']]=ready['published_version'];print('Model ready:',item['id'],flush=True)
 state['modelVersions']=versions;base.persist()
 all_roles=['ADMIN',*manifest['roles']];menu_roles=sorted(set(all_roles+[r for m in manifest['models'] for r in m['readRoles']]))
 root=menu('root',manifest['name'],None,roles=menu_roles,icon='warehouse' if app=='supply-chain' else 'megaphone',sort=70)
 for i,group in enumerate(dict.fromkeys(m['group'] for m in manifest['models'])):
  visible=sorted({r for m in manifest['models'] if m['group']==group for r in m['readRoles']});menu('group:'+group,group,None,root,roles=visible,icon='folder',sort=i*10+10)
 for i,item in enumerate(manifest['models']):
  mid=item['id'];w=item['schema']['workspace'];menu(mid,item['name'],'model:'+mid,state['menus']['group:'+item['group']],w['appearance'].get('icon','ledger'),item['readRoles'],10+i)
  for v in [v for v in w['views'][1:] if v['id']!=item.get('globalView')]:menu(mid+':'+v['id'],item['name']+' · '+v['name'],'model-view:'+mid+':'+v['id'],state['menus']['group:'+item['group']],w['appearance'].get('icon','ledger'),item['readRoles'],200+i)
  for op in ['read','create','edit','delete']:
   rs=item['readRoles'] if op=='read' else item.get('createRoles',item['writeRoles']) if op=='create' else item['writeRoles'] if op=='edit' else ['ADMIN']
   grant('model:'+mid+':'+op,rs,True)
  for op,rs in [('read',item.get('readAllRoles',all_roles)),('edit',item.get('editAllRoles',item['writeRoles']))]:
   if rs:base.scope(mid,op,'ALL',rs)
  for field in item.get('personalFields',[]):
   base.scope(mid,'read','PERSON_FIELD',item['readRoles'],{'field':field});base.scope(mid,'edit','PERSON_FIELD',item['writeRoles'],{'field':field})
  for field in item.get('financialFields',[]):
   key='field:'+mid+':'+field
   if key not in state:state[key]=req('POST','/admin/model-security/'+mid+'/fields',{'field':field});base.persist()
   grant(state[key]['read_resource'],manifest.get('financialRoles',['ADMIN']),True);grant(state[key]['write_resource'],manifest.get('financialRoles',['ADMIN']),True)
 for permission in ['records:read','records:write','directory:select','portals:read','workflow:read','workflow:start','workflow:tasks','workflow:approve','files:upload']:
  grant(permission,menu_roles)
 action_versions={}
 for configured in manifest['actions']:
  action=deepcopy(configured);action['modelVersion']=versions[action['modelId']]
  for step in action['definition'].get('steps',[]):
   step['targetVersion']=versions.get(step['targetModel']) or req('GET','/admin/models/'+step['targetModel'])['published_version']
  if 'targetModel' in action['definition']:action['definition']['targetVersion']=versions.get(action['definition']['targetModel']) or req('GET','/admin/models/'+action['definition']['targetModel'])['published_version']
  old=next((r for r in req('GET','/admin/business-actions?modelId='+action['modelId']+'&modelVersion='+str(action['modelVersion'])) if r['id']==action['id']),None)
  if old is None:old=req('POST','/admin/business-actions',{k:action[k] for k in ['id','name','modelId','modelVersion','definition']})
  if base.fingerprint(old['definition'])!=base.fingerprint(action['definition']):raise RuntimeError('Action differs, user edits preserved: '+action['id'])
  if not old['published_version']:old=req('POST','/admin/business-actions/'+action['id']+'/publish',{'version':old['version']})
  action_versions[action['id']]=old['published_version'];grant('action:'+action['id']+':execute',action['roles'],True)
 for configured in manifest['flows']:
  flow=deepcopy(configured);flow['definition']['modelVersion']=versions[flow['definition']['modelId']]
  for node in flow['definition']['nodes']:
   for hooks in node.get('hooks',{}).values():
    for h in hooks:h['version']=action_versions[h['id']]
  base.install_definition('flow-designs',flow,category('flows',flow['group'],roots['flows']));grant('flow:'+flow['id']+':start',flow['roles'],True)
 global_menu=menu('global','全局'+manifest['name'],None,root,'chart',manifest.get('globalRoles',['ADMIN']),999)
 for i,item in enumerate(manifest['models']):
  if not item.get('globalView'):continue
  menu('global:'+item['id'],item['name'],'model-view:'+item['id']+':'+item['globalView'],global_menu,item['schema']['workspace']['appearance'].get('icon','chart'),manifest.get('globalRoles',['ADMIN']),i)
 for portal in manifest.get('portals',[]):
  key='portal:'+portal['name']
  if key in state:continue
  widgets=[dict(id='links',type='links',title='常用工作入口',span=12,pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=0,menuIds=[state['menus'][mid] for mid in portal['models']]),dict(id='work',type='work',title='待处理审批',span=4,pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=1,mode='tasks')]
  for i,mid in enumerate(portal['models']):widgets.append(dict(id='records_'+str(i),type='records',title=next(m['name'] for m in manifest['models'] if m['id']==mid),sourceId=mid,span=8 if i==0 else 6,pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=i+2))
  for extra in portal.get('widgets',[]):widgets.append(dict(pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=len(widgets),**extra))
  widgets.append(dict(id='sources',type='text',title='数据来源说明',span=12,pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=99,blocks=[dict(type='paragraph',text=manifest.get('sourceNotice','按实时授权显示业务数据。'))]))
  config=dict(name=portal['name'],theme='blue',columns=12,gap=20,pages=[dict(id='main',title='工作台')],autoAssign=False,isDefault=False,priority=60,audience=[dict(type='ROLE',id=r,descendants=False,minLevel=0,maxLevel=100) for r in portal['roles']],banner=dict(visible=True,title=portal['name'],subtitle='待办、进度与风险，从这里开始',showGreeting=True),widgets=widgets)
  saved=req('POST','/admin/portals',{**config,'categoryId':category('portals',manifest['name'])});req('POST','/admin/portals/'+saved['id']+'/publish',{'version':saved['version']});state[key]=saved['id'];base.persist()
 state['status']='INSTALLED';state['manifestHash']=base.fingerprint(manifest);base.persist();print('Configuration installed. No sample data or external connections created.',flush=True)

if __name__=='__main__':
 if len(sys.argv) not in [2,3] or len(sys.argv)==3 and sys.argv[2]!='--reviewed-upgrade':raise SystemExit('Usage: configure_application.py configurations/<application>/manifest.json [--reviewed-upgrade]')
 path=(ROOT/sys.argv[1]).resolve()
 if ROOT/'configurations' not in path.parents:raise SystemExit('Configuration must be inside project configurations/')
 run(path)
