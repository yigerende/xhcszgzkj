"""Install the reviewed workbench layouts using the versioned administration APIs."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from smoke import login, call
from fixture_cleanup import rows

RECEIPTS = ROOT / '.local/business-desks-20261123'
TITLES = dict(research='研发工作台', supply='采购库存工作台', finance='财务工作台',
              hr='人事工作台', crm='销售工作台', sales='销售工作台',
              marketing='营销业务工作台', performance='绩效管理工作台')
ACTIONS = {
 'research': ['model:rd_hours','model:rd_change','model:rd_delivery','model:rd_request'],
 'supply': ['model:sc_receipt','model:sc_issue','model:sc_stock','model:sc_request'],
 'finance': ['model:fin_receivable','model:fin_payable','model:sc_reconciliation','model:pay_person_check'],
 'hr': ['model:hr_onboarding','model:hr_transfer','model:hr_profile','model:hr_interview'],
 'sales': ['crm-quotes','crm-orders','crm-activities','crm-customers'],
}
# First row is the headline band. Other placements are desktop column spans and phone order.
SLOTS = {
 'research': [('desk_metrics',12,0),('my_tasks',8,3),('desk_actions',4,2),('desk_delivery',8,1),('desk_schedule',4,4)],
 'supply': [('desk_metrics',12,3),('my_shortage',8,4),('desk_actions',4,0),('my_receipts',8,1),('my_issues',8,2),('desk_workload',4,5)],
 'finance': [('desk_metrics',12,0),('desk_aging',8,3),('desk_actions',4,2),('desk_receivables',8,1),('desk_payables',8,2),('desk_schedule',4,4)],
 'hr': [('desk_metrics',12,0),('desk_interviews',8,3),('desk_actions',4,2),('desk_onboard',8,1),('desk_probation',8,2),('hr_services',4,4)],
 'sales': [('sales_personal_kpis',12,1),('desk_calendar',3,3),('sales_order_trend',6,4),('desk_goal',3,5),('my_followups',8,2),('desk_actions',4,0)],
 'marketing': [('workspace_kpis',12,0),('crm_quotes',8,3),('desk_actions',4,2),('crm_activities',8,1),('work',4,4)],
 'performance': [('progress',12,0),('desk_stages',7,1),('desk_workload',5,4),('quick',4,3),('reviews',8,2)],
}
SLOTS['crm']=SLOTS['sales']
def record(key,title,source,fields,status='',person='',layout='list',due=''):
 return dict(id=key,type='records',title=title,sourceId=source,recordView='main',
  recordDisplay=dict(fields=fields,statusField=status,personField=person,dataScope='SELF' if person else 'AUTHORIZED',dueField=due),
  appearance=dict(recordLayout=layout,emptyState='compact',mobilePreviewLimit=3))
def metric(source,label,domain,versions,person='',field='',match=None):
 return dict(id=source,label=label,domain=domain,sourceType='model',sourceId=source,
  schemaVersion=versions[source],versionScope='compatible',aggregation='sum' if field else 'count',
  valueField=field,timeMode='snapshot',dateField='@created',scopeMode='currentUser' if person else 'authorized',
  scopePersonField=person,unit='元' if field else '项',precision=2 if field else 0,
  filters=[dict(field='status',value=match)] if match else [])
def sales_monthly_layout(c):
 """Bind the existing sales measures and attendance-independent HR assessment records."""
 c['dashboard'].update(enabled=True, defaultPeriod='calendarMonth')
 blocks=c['widgets']
 top=next(w for w in blocks if w['id']=='sales_personal_kpis')
 metrics=top['analysis']['metrics']
 by_id={m['id']:m for m in metrics}
 labels={'order':'销售业绩','receivable':'当前应收余额','received':'月度回款','stock':'责任库存','performance':'月度绩效'}
 for key,label in labels.items():
  by_id[key]['label']=label
 by_id['performance'].update(dateField='@month.period',timeMode='period',snapshotMode='all',snapshotGroupField='',description='本人所选考核月份已发布的绩效得分。')
 top['analysis']['metrics']=[by_id[key] for key in labels]+[m for m in metrics if m['id'] not in labels]
 top['appearance']['headlineCount']=len(labels)
 wid='sales_monthly_progress'
 progress=next((w for w in blocks if w['id']==wid),None)
 if progress is None:
  for w in blocks:
   if w.get('mobileOrder',0)>top['mobileOrder']:w['mobileOrder']+=1
  progress=record(wid,'月度绩效完成情况','pm_progress',['happened','progress'],person='person')
  progress.update(span=12,pageId=top['pageId'],mobileOrder=top['mobileOrder']+1,mobileVisible=True,desktopVisible=True,showHeader=True,height=0)
  progress['appearance'].update(overviewRegion='ledger',emptyState='compact')
  progress['recordDisplay'].update(monthField='period',progressField='completion')
  blocks.insert(blocks.index(top)+1,progress)
 return c

def mobile_home(kind, config, menus):
 """Apply the mobile reading order to existing widgets; preserve desktop placements and sources."""
 blocks = config['widgets']
 by_id = {w['id']: w for w in blocks}
 shortcut = 'quick' if kind == 'performance' else 'desk_actions'
 if kind == 'supply':
  # One authorized row carries both the scan forms and the other warehouse actions.
  by_id['desk_scan']['mobileVisible'] = False
  by_id[shortcut]['mobileVisible'] = True
 if kind in ('sales', 'crm'):
  actions = by_id[shortcut]
  stock = next((m for m in menus if m.get('enabled') and m.get('pageKey') in
                ('model:mk_responsibility_stock','model-view:mk_responsibility_stock:main','model-view:mk_responsibility_stock:mine')), None)
  if stock:
   # Keep the employee's desktop menu selection separate from the mobile shortcuts.
   actions = deepcopy(actions)
   actions.update(id='phone_sales_actions', desktopVisible=False, mobileVisible=True)
   by_id[shortcut]['mobileVisible'] = False
   shortcut = actions['id']
   if shortcut not in by_id:
    blocks.append(actions)
    by_id[shortcut] = actions
   actions = by_id[shortcut]
   prior = actions['menuIds']
   actions['menuIds'] = list(dict.fromkeys([*prior, stock['id']]))
   if set(prior) == {'menu:crm:quotes','menu:crm:orders','menu:crm:activities','menu:crm:customers'}:
    actions['menuIds'] = ['menu:crm:quotes','menu:crm:orders','menu:crm:customers','menu:crm:activities',stock['id']]
   actions['appearance']['mobileMenuLabels'].update({'menu:crm:orders':'销售订单','menu:crm:customers':'建客户'})
   actions['appearance'].update(mobileMenuLimit=0)
   actions['appearance']['mobileMenuLabels'][stock['id']] = '查库存'
   actions['appearance']['menuIcons'][stock['id']] = stock.get('icon') or 'box'
  services = [('phone_follow_service','客户跟进','customers','myFollowDue','家待跟进','users'),
              ('phone_collection_service','回款提醒','receivables','myCollectionDue','笔待回款','wallet')]
  for wid,title,source,mode,caption,icon in services:
   if wid in by_id: continue
   item = dict(id=wid,type='crmRecords',sourceId=source,mode=mode,title=title,
               pageId=by_id[shortcut]['pageId'],span=6,mobileVisible=True,desktopVisible=False,
               showHeader=True,appearance=dict(overviewRegion='ledger',recordLayout='service',
               deskGroup='销售服务',icon=icon,caption=caption,mobilePreviewLimit=3))
   blocks.append(item)
   by_id[wid] = item
 headline = next(w['id'] for w in blocks if w.get('appearance',{}).get('overviewRegion')=='headline')
 leading = [shortcut, headline]
 if kind in ('sales','crm'):
  by_id[headline].setdefault('appearance',{})['emphasis']='primary'
  leading += ['sales_monthly_progress','phone_follow_service','phone_collection_service']
 others = sorted((w for w in blocks if w['id'] not in leading and w.get('mobileVisible',True)
                  and w.get('appearance',{}).get('overviewRegion')!='more'),key=lambda w:w.get('mobileOrder',0))
 for order,key in enumerate(leading+[w['id'] for w in others]):
  by_id[key]['mobileOrder']=order
 return config

def prepare(kind,src,all_cfg,menus,versions):
 c=deepcopy(src); w={i['id']:i for i in c['widgets']};title=TITLES[kind]
 def add(v):w[v['id']]=v
 def metrics(*items):add(dict(id='desk_metrics',type='kpi',title='业务概览',analysis=dict(metrics=list(items))))
 def m(source,label,domain,**kw):return metric(source,label,domain,versions,**kw)
 if kind=='research':
  metrics(m('rd_project','我负责的项目','research',person='manager'),m('rd_task','我的进行中任务','research',person='assignee',match='进行中'),m('rd_change','待复核变更','research',person='owner',match='待复核'),m('rd_delivery','我提交的交付','research',person='submitted_by'))
  w['my_tasks']['appearance']['recordLayout']='board'
  add(record('desk_delivery','我的交付资料','rd_delivery',['project','deliverable_type','delivered_on'],person='submitted_by'))
 elif kind=='supply':
  metrics(m('sc_request','待审批采购','procurement',match='待审批'),m('sc_receipt','待上架入库','warehouse',person='owner',match='待上架'),m('sc_issue','待备料出库','warehouse',person='owner',match='待备料'),m('sc_shortage','已确认缺口','procurement',person='owner',match='已确认缺口'))
  w['my_shortage']['recordDisplay']['fields']=['demand','verified_available','material','shortage_qty']
  w['my_shortage']['title']='物料覆盖与缺口';w['my_shortage']['appearance']['recordLayout']='coverage'
 elif kind=='finance':
  ms=[m('fin_receivable','应收待核对','finance',match='待核对'),m('fin_receivable','应收未结金额','finance',field='balance'),m('fin_payable','应付待核对','finance',match='待核对'),m('fin_expense','已登记报销','finance')]
  ms[1]['id']='ar_balance';metrics(*ms)
  age=deepcopy(ms[1]);add(dict(id='desk_aging',type='composition',title='应收款账龄分布',analysis=dict(metrics=[age],dimension='@age.due_date',chart='segmented')))
  add(record('desk_receivables','应收与回款核对','fin_receivable',['counterparty','balance'],'status',due='due_date'))
  add(record('desk_payables','应付与付款核对','fin_payable',['counterparty','balance'],'status',due='due_date'))
 elif kind=='hr':
  metrics(m('hr_onboarding','入职办理','hr'),m('hr_probation','转正申请','hr'),m('hr_interview','我的面试','hr',person='interviewer'),m('hr_transfer','调岗调薪','hr'))
  add(record('desk_interviews','我的面试日程','hr_interview',['scheduled','candidate','round'],person='interviewer',layout='agenda'))
  add(record('desk_onboard','入职办理','hr_onboarding',['person','department','effective_date']))
  add(record('desk_probation','转正申请','hr_probation',['person','department','effective_date']))
 elif kind in ('crm','sales'):
  sales={t['id']:t for t in all_cfg['销售工作台']['widgets']}
  for key in ('sales_personal_kpis','sales_order_trend','my_followups'):
   if key not in w:w[key]=deepcopy(sales[key])
  add(dict(id='desk_calendar',type='calendar',title='今天的安排',appearance=dict(calendarStyle='agenda')))
  personal={t['id']:t for t in all_cfg['我的营销业绩']['widgets']}
  goal=deepcopy(personal['my_target']);goal.update(id='desk_goal',title='我的销售目标');add(goal)
 elif kind=='marketing':w['crm_quotes'].setdefault('appearance',{})['recordLayout']='board'
 groups={'finance':('待我核对',['desk_receivables','desk_payables']),'supply':('待办收发单',['my_receipts','my_issues']),'hr':('待我办理',['desk_onboard','desk_probation'])}
 if kind in groups:
  caption,ids=groups[kind]
  for key in ids:w[key].setdefault('appearance',{})['deskGroup']=caption
 if kind=='supply':
  work=deepcopy(w['desk_metrics']);work.update(id='desk_workload',title='现场作业');work['analysis']['kpiLayout']='rows'
  work['analysis']['metrics']=work['analysis']['metrics'][1:];add(work)
  w['my_shortage']['appearance']['mobilePreviewLimit']=4
 if kind in ('finance','research'):
  add(dict(id='desk_schedule',type='calendar',title='本周账务日程' if kind=='finance' else '我的日程',appearance=dict(calendarStyle='agenda')))
 if kind in ('sales','crm'):
  goal=w['desk_goal']
  goal['recordDisplay'].update(fields=['order_target','order_actual','period'],personField='owner',dataScope='SELF')
  goal.setdefault('appearance',{}).update(recordLayout='coverage',emphasis='primary',mobilePreviewLimit=1)
  w['my_followups']['title']='优先跟进'
  trend=w['sales_order_trend'];trend['analysis']['metrics']=deepcopy(w['sales_personal_kpis']['analysis']['metrics'][:2]);trend['title']='销售与回款趋势'
 if kind=='research':w['desk_delivery']['title']='优先交付'
 if kind=='hr':w['desk_interviews']['title']='面试经办日程'
 if kind=='marketing':
  w['crm_quotes']['title']='销售业务队列'
  w['crm_activities']['title']='优先处理'
 if kind=='performance':
  for key,caption,layout in [('desk_stages','绩效周期进度','cards'),('desk_workload','评分工作量','rows')]:
   widget=deepcopy(w['progress']);widget.update(id=key,title=caption);widget['analysis']['kpiLayout']=layout
   if layout=='rows':widget['analysis']['metrics']=widget['analysis']['metrics'][1:]
   add(widget)
 actions=ACTIONS.get('sales' if kind in ('crm','marketing') else kind,[])
 if actions:
  ids=[];labels={};icons={}
  for i,key in enumerate(actions):
   options=(key,'model-view:'+key[6:]+':main') if key.startswith('model:') else (key,)
   menu=next((m for page in options for m in menus if m.get('pageKey')==page and m['enabled']),None)
   if not menu:raise ValueError('未找到业务入口 '+key)
   mid=menu['id'];ids.append(mid);labels[mid]=menu['name'];icons[mid]=menu['icon'] or 'grid'
  add(dict(id='desk_actions',type='apps',title='现场收发与查询' if kind=='supply' else '常用办理',menuIds=ids,
   appearance=dict(appsLayout='panel',appsColumns=2,shortcutOrder='selected',mobileMenuLimit=4,mobileMenuLabels=labels,menuIcons=icons)))
 if kind=='supply':
  shortcut=w['desk_actions'];scan_ids=shortcut['menuIds'][:2];appearance=shortcut['appearance'];appearance['scanMenuIds']=scan_ids
  for mid,label in zip(scan_ids,['扫码入库','扫码出库']):appearance['mobileMenuLabels'][mid]=label
 if kind in ('sales','crm','marketing','research','hr','finance','supply'):
  action=w['desk_actions'];labels={
   'sales':['录报价','销售订单','记跟进','客户建档'], 'crm':['录报价','销售订单','记跟进','客户建档'],
   'marketing':['录报价','销售订单','记跟进','客户建档'],'research':['填报工时','项目变更','交付资料','研发立项'],
   'hr':['入职办理','调岗申请','员工档案','安排面试'],'finance':['应收核对','应付核对','采购对账','工资复核'],
   'supply':['扫码入库','扫码出库','查库存','采购申请']}[kind]
  action['appearance']['mobileMenuLabels']=dict(zip(action['menuIds'],labels))
 if kind=='supply':
  scan=deepcopy(w['desk_actions']);scan.update(id='desk_scan',title='现场收发');scan['menuIds']=scan['menuIds'][:2]
  for key in ('menuIcons','mobileMenuLabels'):scan['appearance'][key]={i:scan['appearance'][key][i] for i in scan['menuIds']}
  add(scan)
 slots=list(SLOTS[kind]);arranged=[]
 if kind=='supply':slots.append(('desk_scan',12,0))
 for key,span,phone in slots:
  block=w.pop(key);appearance=block.setdefault('appearance',{})
  appearance.update(overviewRegion='headline' if block['type']=='kpi' and key not in ('desk_stages','desk_workload') else 'ledger',emptyState='compact')
  if block['type']=='kpi':appearance.update(headlineCount=4)
  block.update(span=span,pageId=c['pages'][0]['id'],mobileOrder=phone,mobileVisible=True,desktopVisible=True,showHeader=appearance['overviewRegion']!='headline',height=0)
  if kind=='supply' and key=='desk_scan':block['desktopVisible']=False
  if kind=='supply' and key in ('desk_actions','desk_workload'):block['mobileVisible']=False
  arranged.append(block)
 for i,block in enumerate(w.values()):
  block.setdefault('span',6)
  block.setdefault('pageId',c['pages'][0]['id'])
  block.setdefault('appearance',{})['overviewRegion']='more';block['mobileOrder']=i+len(slots)
 c.update(contentStyle='desk',layoutStyle='workplace',mobileLayout='workspace',columns=12,gap=14,padding=10,motionStyle='subtle',widgets=arranged+list(w.values()))
 if kind in ('sales','crm'):c['dashboard']['defaultPeriod']='month'
 c['banner'].update(decoration='circuit' if kind in ('sales','crm') else 'none',title=title,subtitle={'research':'项目任务、评审和交付','supply':'物料缺口与现场收发','finance':'往来核对、账龄与费用','hr':'招聘日程与人事办理','marketing':'报价、跟进与业务办理','performance':'考核进度与评分复核'}.get(kind,'销售目标、客户跟进与回款'))
 return mobile_home(kind, sales_monthly_layout(c) if kind in ('sales','crm') else c, menus)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');apply=parser.parse_args().apply
 session=login('admin')
 def req(method,path,body=None):
  r=call(session,method,'/api/admin/'+path,**({'json':body} if body is not None else {}))
  if r.status_code!=200:raise RuntimeError(f'{method} {path} {r.status_code} {r.text[:420]}')
  return r.json()
 defs={m['id']:req('GET','portals/'+m['id']) for m in req('GET','portals?pageSize=1000')['items']}
 configs={v['configuration']['name']:v['configuration'] for v in defs.values()}
 apps={a['id']:a for a in req('GET','mobile-applications?pageSize=1000')['items']}
 targets={slug:apps[slug]['portal_id'] for slug in ('research','supply','finance','hr','crm')}
 targets.update({k:next(i for i,d in defs.items() if d['configuration']['name']==TITLES[k]) for k in ('sales','performance')})
 menus=req('GET','menus')
 versions={r['id']:r['published_version'] for r in rows('SELECT id,published_version FROM business_model WHERE deleted_at IS NULL')}
 for kind,pid in targets.items():
  d=defs[pid];cfg=d['configuration'];receipt=RECEIPTS/(kind+'.json')
  saved=json.loads(receipt.read_text('utf8')) if receipt.exists() else {}
  upgrade_scan=kind=='supply' and cfg.get('contentStyle')=='desk' and (not any(w.get('appearance',{}).get('scanMenuIds') for w in cfg['widgets']) or not any(w.get('appearance',{}).get('recordLayout')=='coverage' for w in cfg['widgets'])) and cfg==saved.get('target')
  align_period=kind in ('sales','crm') and cfg.get('contentStyle')=='desk' and cfg==saved.get('target') and cfg['dashboard']['defaultPeriod'] not in ('calendarMonth','month')
  reviewed_layout=cfg.get('contentStyle')=='desk' and cfg==saved.get('target') and saved.get('layoutRevision',0)<({'sales':3,'crm':3,'supply':4,'hr':4,'finance':4}.get(kind,2))
  upgrade=upgrade_scan or align_period or reviewed_layout
  if cfg.get('contentStyle')!='desk' or upgrade:
   published=rows(f"SELECT configuration FROM portal_release WHERE template_id='{pid}' AND version={int(d['publishedVersion'])}")[0]['configuration']
   if isinstance(published,str):published=json.loads(published)
   if cfg!=published:raise RuntimeError('存在独立未发布草稿 '+cfg['name'])
   original=saved['before'] if upgrade else d
   target=prepare(kind,original['configuration'],configs,menus,versions)
   if not apply:print(kind,[w['title'] for w in target['widgets'][:5]]);continue
   RECEIPTS.mkdir(exist_ok=True,parents=True)
   if not receipt.exists():receipt.write_text(json.dumps(dict(before=original,target=target),ensure_ascii=False),'utf8')
   v=req('PUT','portals/'+pid,dict(version=d['version'],configuration=target));saved=dict(before=original,target=v['configuration'],savedVersion=v['version'],layoutRevision=4,menu=saved.get('menu'))
   receipt.write_text(json.dumps(saved,ensure_ascii=False),'utf8')
   d=v
  if apply and not saved.get('published') and saved.get('target')==d['configuration']:
   result=req('POST','portals/'+pid+'/publish',dict(version=d['version']));saved['published']=result['publishedVersion']
   receipt.write_text(json.dumps(saved,ensure_ascii=False),'utf8');print(kind,'V'+str(saved['published']),flush=True)
  if d['configuration'].get('contentStyle')=='desk' and saved.get('mobileHomeRevision',0)<3:
   current=d['configuration']
   target=mobile_home(kind,deepcopy(current),menus)
   if target!=current:
    if not apply:print(kind,'移动首页已准备');continue
    published=rows(f"SELECT configuration FROM portal_release WHERE template_id='{pid}' AND version={int(d['publishedVersion'])}")[0]['configuration']
    if isinstance(published,str):published=json.loads(published)
    # Resume a previously saved, unpublished upgrade; never publish an unrelated draft.
    if current!=published:raise RuntimeError('存在独立未发布草稿 '+current['name'])
    v=req('PUT','portals/'+pid,dict(version=d['version'],configuration=target))
    saved.update(target=v['configuration'],savedVersion=v['version'])
    saved.pop('published',None)
    receipt.write_text(json.dumps(saved,ensure_ascii=False),'utf8')
    result=req('POST','portals/'+pid+'/publish',dict(version=v['version']))
    saved['published']=result['publishedVersion']
    print(kind,'移动首页 V'+str(saved['published']),flush=True)
   if apply:
    saved['mobileHomeRevision']=3
    receipt.write_text(json.dumps(saved,ensure_ascii=False),'utf8')
  if apply and kind in ('research','supply','finance','hr'):
   root=apps[kind]['menu_id'];page='portal:'+pid
   menu=next((m for m in menus if m.get('pageKey')==page and m.get('parentId')==root),None)
   if not menu:menu=req('POST','menus',dict(name=TITLES[kind],kind='SIDE_MENU',parentId=root,pageKey=page,icon=cfg['navigation']['icon'],sortOrder=0,enabled=True,minLevel=0,description=''))
   if not saved.get('menu'):
    path='access/resources/'+menu['id'];access=req('GET',path)
    rules=[dict(subjectType=a['type'],subjectId=a['id'],includeDescendants=a['descendants'],minLevel=a['minLevel'],maxLevel=a['maxLevel']) for a in cfg['audience']]
    req('PUT',path,dict(name=TITLES[kind],enabled=True,minLevel=0,version=access['resource']['version'],rules=rules))
    saved['menu']=menu['id'];receipt.write_text(json.dumps(saved,ensure_ascii=False),'utf8')
 if apply:
  for pid,original in defs.items():
   if pid not in targets.values():assert req('GET','portals/'+pid)==original
if __name__=='__main__':main()
