"""Install a portal configuration and mount it in HR, without copying private HR records."""
import json
from pathlib import Path
import configure_research as base

def main():
 base.RECEIPT=base.ROOT/'.local/application-directory-receipt.json'
 base.state=json.loads(base.RECEIPT.read_text('utf-8')) if base.RECEIPT.exists() else {}
 base.a=base.login('admin');state=base.state;req=base.request
 hr=json.loads((base.ROOT/'.local/people-finance-configuration-receipt.json').read_text('utf-8'))
 roles=['ADMIN','EMPLOYEE','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER','PEOPLE_EXECUTIVE']
 for permission in ['portals:read','directory:read']:base.grant(permission,roles)
 if 'category' not in state:
  rows=req('GET','/admin/engine-categories/portals?pageSize=1000')['items']
  found=next((r for r in rows if r['name']=='人事服务'),None)
  state['category']=found['id'] if found else req('POST','/admin/engine-categories/portals',dict(name='人事服务',description='组织工作联系与员工服务',sortOrder=40))['id'];base.persist()
 if 'portal' not in state:
  config=dict(name='企业通讯录',theme='blue',columns=12,gap=20,pages=[dict(id='main',title='企业通讯录')],autoAssign=False,isDefault=False,priority=75,audience=[dict(type='ROLE',id=r,descendants=False,minLevel=0,maxLevel=100) for r in roles],banner=dict(visible=True,title='企业通讯录',subtitle='按组织查找同事与工作联系方式',showGreeting=False),widgets=[dict(id='directory',type='directory',title='企业通讯录',span=12,pageId='main',desktopVisible=True,mobileVisible=True,mobileOrder=0,directoryFields=['department','positions','phone','email','location'])])
  p=req('POST','/admin/portals',{**config,'categoryId':state['category']});state['portal']=p['id'];state['initialVersion']=p['version'];base.persist()
 if not state.get('published'):
  req('POST','/admin/portals/'+state['portal']+'/publish',dict(version=state['initialVersion']));state['published']=True;base.persist()
 if 'menu' not in state:
  m=req('POST','/admin/menus',dict(name='企业通讯录',kind='SIDE_MENU',parentId=hr['menus']['hr'],pageKey='portal:'+state['portal'],icon='addressBook',sortOrder=5,enabled=True,minLevel=0,description='组织权威数据与工作联系方式；由门户配置维护展示。'))
  state['menu']=m['id'];base.persist()
 base.grant(state['menu'],roles,True)
 state['status']='INSTALLED';base.persist();print('Directory portal installed and mounted in HR. No personal HR/payroll data copied.')

if __name__=='__main__':main()
