"""Publish the missing employee and executive mobile desks using administration APIs."""
from copy import deepcopy
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
session=login('admin')
def req(method,path,body=None):
 r=call(session,method,'/api/admin/'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise RuntimeError((path,r.status_code,r.text[:400]))
 return r.json()
menus=req('GET','menus')
apps={x['id']:x for x in req('GET','mobile-applications?pageSize=1000')['items']}
portals=req('GET','portals?pageSize=1000')['items']
def portal(name):return next((p for p in portals if p['name']==name),None)
def published(pid):
 from fixture_cleanup import rows
 item=rows("select r.configuration from portal_release r join portal_template p on p.id=r.template_id and p.published_version=r.version where p.id='"+pid+"'")[0]['configuration']
 return json.loads(item) if isinstance(item,str) else item
deskbase=published(apps['crm']['portal_id'])
def widget(key,kind,title,order,**kwargs):
 return dict(id=key,type=kind,title=title,pageId='main',span=12,showHeader=True,mobileVisible=True,desktopVisible=True,mobileOrder=order,appearance={'overviewRegion':'ledger','emptyState':'compact'},**kwargs)
def shortcuts(keys):
 chosen=[next((m for m in menus if m.get('pageKey')==k and m.get('enabled') and m.get('path')),None) for k in keys]
 chosen=[m for m in chosen if m]
 w=widget('actions','apps','常用办理',0,menuIds=[m['id'] for m in chosen])
 w['appearance'].update(shortcutOrder='selected',appsLayout='panel',mobileMenuLabels={m['id']:m['name'] for m in chosen})
 return w
def publish(name,category,audience,widgets,period):
 found=portal(name)
 if found and found['published_version']:return found['id']
 config=deepcopy(deskbase)
 config.update(name=name,isDefault=False,autoAssign=False,pages=[dict(id='main',title='工作台',scopeEnabled=False)],widgets=widgets,audience=audience)
 config['banner'].update(title=name,subtitle='',decoration='none')
 config['dashboard'].update(enabled=True,defaultPeriod=period)
 config['navigation'].update(standalone=False,featured=False,showEntries=False,description='')
 record=req('GET','portals/'+found['id']) if found else req('POST','portals',dict(config,categoryId=category))
 req('POST','portals/'+record['id']+'/publish',{'version':record['version']})
 return record['id']
def appbody(a,pid):
 return dict(id=a['id'],name=a['name'],description=a['description'],icon=a['icon'],mode=a['mode'],menuId=a['menu_id'],portalId=pid,targetMenuId=a.get('target_menu_id'),enabled=a['enabled'],sortOrder=a['sort_order'],version=a['version'],availability=a['availability'],availabilityNote=a['availability_note'])
def rule(kind,id):return dict(type=kind,id=id,minLevel=0,maxLevel=100,descendants=False)
a=apps['self-service']
if not a['portal_id']:
 rules=req('GET','access/resources/'+a['menu_id'])['rules']
 scope=[dict(type=r['subjectType'],id=r['subjectId'],minLevel=r['minLevel'],maxLevel=r['maxLevel'],descendants=r['includeDescendants']) for r in rules]
 hr=next(p for p in portals if p['id']==apps['hr']['portal_id'])
 kpi=deepcopy(next(w for w in deskbase['widgets'] if w['id']=='sales_personal_kpis'))
 kpi.update(id='employee_overview',mobileOrder=1,title='我的绩效')
 kpi['analysis']['metrics']=[m for m in kpi['analysis']['metrics'] if m['id']=='performance']
 kpi['appearance']['headlineCount']=1
 progress=deepcopy(next(w for w in deskbase['widgets'] if w['id']=='sales_monthly_progress'))
 progress['mobileOrder']=2
 widgets=[shortcuts(['model:pm_self','model:pm_goal','model:fin_expense','model:pay_slip']),kpi,progress,widget('work','work','我的待办',3,mode='tasks'),widget('calendar','calendar','我的日程',4)]
 pid=publish('员工自助工作台',hr['category_id'],scope,widgets,'calendarMonth')
 req('PUT','mobile-applications/self-service',appbody(a,pid))
 print('Employee workbench published',pid)
if 'ceo' not in apps:
 src=portal('CEO驾驶舱')
 conf=published(src['id'])
 pos=[p for p in req('GET','mobile-applications/options')['positions'] if p['name']=='总经办 · 总经理']
 assert len(pos)==1
 modules={w['id']:w for w in conf['widgets']}
 widgets=[shortcuts(['tasks','calendar','notices','requests'])]
 for key in ['overview_sales','overview_receivables','overview_stock','overview_performance','overview_efficiency','overview_returns']:
  item=deepcopy(modules[key]);item.update(pageId='main',span=12,mobileOrder=len(widgets),mobileVisible=True,desktopVisible=True)
  item['appearance'].update(overviewRegion='headline')
  widgets.append(item)
 for key in ['overview_revenue_trend','main_aging','overview_aging_mix','overview_performance_mix','main_targets']:
  w=deepcopy(modules[key]);w.update(pageId='main',span=12,mobileOrder=len(widgets),mobileVisible=True,desktopVisible=True)
  w.setdefault('appearance',{}).update(overviewRegion='ledger');widgets.append(w)
 scope=deepcopy(conf['audience'])+[rule('POSITION',pos[0]['id'])]
 pid=publish('CEO驾驶舱工作台',src['category_id'],scope,widgets,conf['dashboard']['defaultPeriod'])
 req('POST','mobile-applications',dict(id='ceo',name='CEO驾驶舱工作台',description='',icon=conf['navigation']['icon'],menuId='menu:home',portalId=pid,mode='WORKBENCH',enabled=True,sortOrder=65,version=1,availability='AVAILABLE',desk=dict(todoLabel='待审批',positions=[pos[0]['id']],widgets=[])))
 print('CEO desk published',pid)
