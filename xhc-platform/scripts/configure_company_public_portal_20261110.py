"""Explicit, one-time company portal configuration. Never called during startup."""
import copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
PID='3efd873f-ec36-48b8-aee7-908d0c9b0fdf'
LOCAL=ROOT/'.local/company-portal-content-20261110'

def main():
 LOCAL.mkdir(exist_ok=True)
 receipt=LOCAL/'published.json'
 if receipt.exists():
  print('Already configured; preserve subsequent administrator edits.')
  return
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
  assert r.status_code==200,(method,path,r.status_code)
  return r.json()
 before=req('GET','/admin/portals/'+PID)
 saved=LOCAL/'before.json'
 if saved.exists():
  initial=json.loads(saved.read_text('utf-8'))
  assert initial['version']==before['version'] and initial['configuration']==before['configuration'],'Portal changed since inspection; review before applying.'
 else:saved.write_text(json.dumps(before,ensure_ascii=False,indent=2),'utf-8')
 others={p['id']:req('GET','/admin/portals/'+p['id']) for p in req('GET','/admin/portals?pageSize=100')['items'] if p['id']!=PID}
 (LOCAL/'other-portals-before.json').write_text(json.dumps(others,ensure_ascii=False,indent=2),'utf-8')
 categories=req('GET','/admin/notice-categories?pageSize=100')['items']
 def category(name):
  found=next((x for x in categories if x['name']==name),None)
  if not found:
   found=req('POST','/admin/notice-categories',dict(name=name));categories.append(found)
  return found['id']
 c=copy.deepcopy(before['configuration']);w={x['id']:x for x in c['widgets']}
 hero=w['company_hero'];hero.update(span=8,height=420,mobileOrder=1)
 services=w['services'];services.update(span=4,height=420,mobileOrder=0)
 services['appearance'].update(appsLayout='panel',appsColumns=4,caption='常用服务 · 一键直达',mobileMenuLimit=4)
 news=w['company_news'];news.update(span=6,height=300,mobileOrder=3)
 notices=w['announcements'];notices.update(span=6,height=300,mobileOrder=2)
 journey=w['company_journey'];journey.update(span=12,height=340,timelineStyle='story',mobileOrder=8,appearance=dict(caption='记录芯华超的每一步成长',accent='#3567bd'))
 def content(widget_id,title,caption,source,icon,order):
  x=copy.deepcopy(notices);x.update(id=widget_id,title=title,sourceId=source,span=4,height=300,mobileOrder=order)
  x['appearance'].update(icon=icon,caption=caption)
  return x
 policies=content('company_policies','制度与办事指南','规章制度 · 办事指引',category('制度与办事指南'),'file',6)
 activities=content('company_activities','员工活动','企业活动 · 文化交流',category('员工活动'),'calendar',5)
 learning=w['learning'];learning.update(span=4,height=300,mobileOrder=7)
 menus=req('GET','/auth/me')['menus']
 ids=[]
 for name in ['企业通讯录','文档中心','企业知识','员工自助']:
  menu=next((m for m in menus if m.get('name')==name and m.get('path')),None)
  assert menu,'Missing registered resource: '+name
  ids.append(menu['id'])
 resources=dict(id='company_resources',type='links',title='企业资源',span=12,height=180,pageId='main',mobileOrder=4,mobileVisible=True,desktopVisible=True,showHeader=True,tone='card',audience=[],menuIds=ids,sourceId='',mode='',query='',imageId='',blocks=[],appearance=dict(icon='grid',caption='找同事 · 查文档 · 学知识 · 办服务',accent='#3567bd',density='compact',emphasis='standard'))
 c['widgets']=[hero,services,news,notices,journey,policies,activities,learning,resources]
 c['navigation']['description']='公司资讯、企业历程与公共服务'
 c['pages'][0]['title']='公司首页'
 draft=req('PUT','/admin/portals/'+PID,dict(version=before['version'],configuration=c))
 (LOCAL/'saved.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),'utf-8')
 published=req('POST','/admin/portals/'+PID+'/publish',dict(version=draft['version']))
 receipt.write_text(json.dumps(published,ensure_ascii=False,indent=2),'utf-8')
 for pid,old in others.items():
  now=req('GET','/admin/portals/'+pid)
  assert now['version']==old['version'] and now['configuration']==old['configuration'],'Another portal changed during publication: '+pid
 (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(published['configuration'],ensure_ascii=False,indent=2),'utf-8')
 print('Company portal published V'+str(published['publishedVersion'])+'; other '+str(len(others))+' portals unchanged; no fabricated content.')

if __name__=='__main__':main()
