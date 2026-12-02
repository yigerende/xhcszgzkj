"""One-time audited configuration, never overwrite an existing administrator application."""
import json,sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows
RECEIPT=ROOT/'.local/mobile-workbenches-20261117.json'
OUT=ROOT/'configurations/mobile-workbenches'
MODULES=[
 ('crm','客户管理','menu:crm','70bc5537-9720-47a6-b8f3-e260adcb35ff','客户管理',['my_customers','my_followups'],'客户、跟进与商机，把每一次业务推进记录在一起。'),
 ('research','研发管理','menu:custom:783e5aa04d8c420fb2a5d199706b27a0','3a998f10-4288-4d88-9d4c-4a509bbbbeab','研发管理',['my_tasks','my_changes'],'项目任务、研发变更与交付进度，随时查看、随手办理。'),
 ('supply','采购库存管理','menu:custom:104e481d865a45308b5d7b7913ec0d4f','3a8c40af-05b8-4e56-8a09-a4657132487d','采购库存管理',['my_delivery','my_shortage'],'需求、采购、交期与出入库，从现场延伸到每一笔协同。'),
 ('finance','财务管理','menu:custom:aaf21a6427174383b755867f915a6f84','ea2e2fe3-f9db-479d-9939-42f847ba3a79','财务管理',['batches','payment'],'核算批次、发放登记与财务审批，清楚掌握办理进度。'),
 ('hr','人事管理','menu:custom:2458f4ca862b40d0848628c58534b956','502c2f64-4b60-44b8-8514-ea88d20aa17a','人事管理',['hr_services','hr_hiring'],'通讯录、员工服务、招聘与培训，连接员工的每个成长阶段。'),
]
def main():
 a=login('admin');receipt=json.loads(RECEIPT.read_text('utf8')) if RECEIPT.exists() else {};OUT.mkdir(parents=True,exist_ok=True)
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
 def save():RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
 cats=req('GET','/admin/engine-categories/portals?pageSize=1000')['items']
 category=next((x for x in cats if x['name']=='移动业务工作台'),None)
 if not category:category=req('POST','/admin/engine-categories/portals',dict(name='移动业务工作台',description='移动应用专属首页；组件、布局、权限均在门户配置维护。',sortOrder=120,parentId=None))
 categories={x['name']:x['id'] for x in req('GET','/admin/engine-categories/flows?pageSize=1000')['items']}
 menus=req('GET','/admin/mobile-applications/options')['menus'];byid={x['id']:x for x in menus}
 existing={x['id']:x for x in req('GET','/admin/mobile-applications?pageSize=1000')['items']}
 def in_module(mid,root):
  seen=set()
  while mid and mid not in seen:
   if mid==root:return True
   seen.add(mid);mid=byid.get(mid,{}).get('parentId')
  return False
 def published(id):
  meta=req('GET','/admin/portals/'+id)
  c=rows(f"SELECT configuration FROM portal_release WHERE template_id='{id}' AND version={meta['publishedVersion']}")[0]['configuration']
  return json.loads(c) if isinstance(c,str) else c
 for slug,name,root,source,flow_category,list_ids,description in MODULES:
  if slug in existing:
   print('Preserved existing application '+slug);continue
  e=receipt.setdefault(slug,{})
  if 'portal' not in e:
   c=deepcopy(published(source));widgets={w['id']:w for w in c['widgets']};c.update(name=name+' · 移动工作台',isDefault=False,autoAssign=False,layoutStyle='workplace',contentStyle='focus',mobileLayout='workbench',columns=12,gap=16,padding=0)
   c['pages']=[dict(id='main',title='工作台',scopeEnabled=False)];c['navigation'].update(standalone=False,featured=False,showEntries=False,description=description)
   c['dashboard']['enabled']=False
   if slug=='supply':
    warehouse=published('597be896-c79d-49d1-916f-58fc31bb426b')
    for who in warehouse['audience']:
     if who not in c['audience']:c['audience'].append(who)
    ww={w['id']:w for w in warehouse['widgets']}
    for w in warehouse['widgets']:
     if w['type']=='records' and w['sourceId'] in ['sc_receipt','sc_issue']:
      widgets[w['id']]=w;list_ids=list_ids+[w['id']]
    widgets['daily_shortcuts']['menuIds']+=ww['daily_shortcuts']['menuIds']
   shortcuts=deepcopy(widgets['daily_shortcuts']);shortcuts['menuIds']=[m for m in shortcuts['menuIds'] if in_module(m,root)][:8];shortcuts['appearance']['mobileMenuLimit']=4
   selected=[deepcopy(widgets[x]) for x in list_ids]
   count_metrics=[]
   for w in selected[:2]:
    model=w['type']=='records';sid=w['sourceId'];view=w.get('recordDisplay',{});own=(not model and w['mode']=='mine') or view.get('dataScope')=='SELF'
    version=rows(f"SELECT max(version) AS published_version FROM model_release WHERE model_id='{sid}'")[0]['published_version'] if model else 0
    count_metrics.append(dict(id='count_'+w['id'],label=w['title'],domain={'research':'research','supply':'procurement','finance':'finance','hr':'hr','crm':'customers'}[slug],sourceType='model' if model else 'crm',sourceId=sid,schemaVersion=version,versionScope='compatible' if model else 'exact',aggregation='count',timeMode='snapshot',unit='条',precision=0,scopeMode='currentUser' if own else 'authorized',scopePersonField=view.get('personField','@owner') if own else '',description='授权范围内当前记录数量'))
   kpi=dict(id='module_summary',type='kpi',title='业务概览',span=12,pageId='main',showHeader=False,analysis=dict(kpiLayout='overview',accent='#367bf5',metrics=count_metrics))
   task=deepcopy(widgets['daily_tasks']);task['title']=name+'待办';task['sourceId']=categories[flow_category]
   c['widgets']=[kpi,task,shortcuts]+selected
   for i,w in enumerate(c['widgets']):w.update(span=12,pageId='main',mobileOrder=i,mobileVisible=True,desktopVisible=True)
   (OUT/(slug+'-portal.json')).write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf8')
   e['portal']=req('POST','/admin/portals',dict(c,categoryId=category['id']));save()
  if 'published' not in e:e['published']=req('POST','/admin/portals/'+e['portal']['id']+'/publish',dict(version=e['portal']['version']));save()
  rootmenu=byid[root];app=dict(id=slug,name=name,description=description,icon=rootmenu['icon'],menuId=root,portalId=e['portal']['id'],mode='WORKBENCH',targetMenuId=None,enabled=True,sortOrder=rootmenu['sortOrder'],version=1)
  e['application']=req('POST','/admin/mobile-applications',app);save();(OUT/(slug+'-application.json')).write_text(json.dumps(app,ensure_ascii=False,indent=2),'utf8');print('Configured '+slug,flush=True)
 # Empty, disabled configuration slots only. No external credentials, mappings or network requests.
 apps=req('GET','/admin/feishu/applications?pageSize=1000')['items']
 for slug,name,*_ in MODULES:
  if any(x.get('mobile_application_id')==slug for x in apps):continue
  req('POST','/admin/feishu/applications',dict(name='芯华超 · '+name,appId='',tenantKey='',secret='',mobileApplicationId=slug,description='飞书工作台入口，配置凭据后再启用。',enabled=False,ssoEnabled=False))
 OUT.joinpath('installation.json').write_text(json.dumps({k:dict(applicationId=k,portalId=v['portal']['id'],publishedVersion=v['published']['publishedVersion']) for k,v in receipt.items()},ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
