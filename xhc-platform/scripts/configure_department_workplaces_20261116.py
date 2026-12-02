"""Reviewed department workspaces. Explicit, audited publication; no business data writes.

Uses the captured live baseline and refuses concurrent edits. A receipt makes repeat
execution a no-op for published portals. Never runs during application startup.
"""
import json,sys
from copy import deepcopy as cp
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/department-portals-20261116'
OUT=ROOT/'configurations/department-workplaces-20261116.json'
BEFORE=json.loads((LOCAL/'before.json').read_text('utf8'))
MODELS=json.loads((LOCAL/'model-details.json').read_text('utf8'))
MENUS=json.loads((LOCAL/'menus.json').read_text('utf8'))
ORGS=json.loads((LOCAL/'org.json').read_text('utf8'))
POSITIONS=json.loads((LOCAL/'positions.json').read_text('utf8'))
NAMES=['研发门户','营销门户','财务门户','人事门户','采购门户','运营门户','仓库门户']

def rule(kind,id):return dict(type=kind,id=id,descendants=kind=='DEPARTMENT',minLevel=0,maxLevel=100)
def roles(*codes):return [rule('ROLE',x) for x in dict.fromkeys(('ADMIN',*codes))]
def positions(*names):return [rule('POSITION',p['id']) for p in POSITIONS if p['enabled'] and p['name'] in names]
def departments(*names):return [rule('DEPARTMENT',o['id']) for o in ORGS if o['enabled'] and o['name'] in names]
def union(*groups):return list({(r['type'],r['id']):r for g in groups for r in g}.values())
RD=roles('RD_MEMBER','RD_MANAGER','RD_SALES','RD_FINANCE','RD_EXECUTIVE')
RDM=roles('RD_MANAGER'); MK=roles('MK_SALES','MK_MANAGER','MK_EXECUTIVE')
MKM=union(roles('MK_MANAGER'),positions('销售经理','销售总监','销售经理兼实习总助岗位'))
HR=roles('HR_OPERATOR','HR_REVIEW');TRAIN=roles('TRAINING_MANAGER','HR_OPERATOR','HR_REVIEW')
PM=roles('PM_OPERATOR','PM_REVIEW','PM_MANAGER','PM_COMMITTEE')
PAY=roles('PAYROLL_OPERATOR','PAYROLL_REVIEW');CASH=roles('PAYROLL_CASHIER','PAYROLL_REVIEW')
FIN=union(roles('FINANCE_OPERATOR','FINANCE_REVIEW'),positions('会计','财务经理'))
BUY=union(roles('SC_BUYER','SC_PLANNER','SC_MANAGER'),positions('采购工程师'))
STORE=union(roles('SC_STOREKEEPER','SC_MANAGER'),positions('仓库管理员'))
SCM=roles('SC_MANAGER');QUALITY=roles('SC_QUALITY','SC_MANAGER')
OPS=union(roles('MK_LOGISTICS','SC_PLANNER','MK_MANAGER'),departments('运营中心','商务部'))

def widget(id,type,title,page='main',span=6,audience=None,icon='clipboardCheck',caption=''):
    return dict(id=id,type=type,title=title,pageId=page,span=span,height=0,mobileVisible=True,desktopVisible=True,showHeader=True,
        menuIds=[],audience=cp(audience or []),appearance=dict(icon=icon,accent='#3567bd',emphasis='standard',density='compact',caption=caption))
def record(id,title,model,fields,person='',page='main',span=6,audience=None,view='main',status='',due='',completed='',closed=None,overdue=False,caption=''):
    schema=MODELS[model]['schema'];keys={f['key']:f for f in schema['fields']}
    assert view in [v['id'] for v in MODELS[model]['options']['views']],(model,view)
    assert all(k in keys for k in fields),(model,fields)
    w=widget(id,'records',title,page,span,audience,caption=caption)
    w.update(sourceId=model,recordView=view,recordDisplay=dict(fields=fields,statusField=status,dueField=due,completedField=completed,
        closedValues=closed or [],overdueOnly=overdue,dataScope='SELF' if person else 'AUTHORIZED',personField=person))
    return w
def crm(id,title,source,mode='mine',page='main',audience=None):
    w=widget(id,'crmRecords',title,page,6,audience,'briefcase','仅本人负责' if mode=='mine' else '按当前业务授权范围');w.update(sourceId=source,mode=mode);return w
def shortcuts(keys):
    selected=[]
    for key in keys:
        ms=[m for m in MENUS if m.get('enabled') and m.get('pageKey')==key and m.get('path')]
        if ms:selected.append(ms[0]['id'])
    assert selected,'At least one actual menu is required'
    w=widget('daily_shortcuts','apps','常用办理',span=12,icon='grid',caption='入口随当前岗位和菜单授权展示')
    w['menuIds']=selected;w['appearance'].update(shortcutOrder='selected',appsLayout='panel',appsColumns=6,mobileMenuLimit=8)
    return w
def work():
    w=widget('daily_tasks','work','我的待办与申请',span=7,icon='flow',caption='需要我办理的审批，以及我发起的申请');w['mode']='';return w
def calendar():
    w=widget('daily_calendar','calendar','我的工作安排',span=5,icon='calendar',caption='未来七天的工作日程');w['appearance']['calendarStyle']='agenda';return w

def build():
    configs={}
    specs={
      '研发门户':('研发工作台','推进我的研发任务，处理变更，按期交付。',['科研中心'],RD,[('main','我的工作'),('delivery','资料与交付'),('team','团队协同')]),
      '营销门户':('营销工作台','跟进客户与商机，推动报价、订单和需求协同。',['营销中心','芯车销售部'],MK,[('main','我的工作'),('business','客户与业务'),('team','团队协同')]),
      '财务门户':('财务工作台','按岗位办理核算、复核、发放及财务资料。',['财务中心'],union(PAY,CASH,FIN),[('main','我的工作'),('payroll','工资核算'),('finance','财务办理')]),
      '人事门户':('人事工作台','处理人员事务、考勤培训与绩效组织工作。',['人资行政中心'],union(HR,TRAIN,PM),[('main','我的工作'),('people','人事与培训'),('performance','绩效办理')]),
      '采购门户':('采购工作台','跟踪我负责的采购、交期、缺料与供应协同。',['采购部'],BUY,[('main','我的工作'),('business','采购协同'),('team','团队跟进')]),
      '运营门户':('运营工作台','围绕订单交付、客户服务和跨部门协同开展工作。',['运营中心','商务部'],OPS,[('main','我的工作'),('delivery','交付与服务')]),
      '仓库门户':('仓库工作台','处理收发货、调拨、盘点和库存异常。',['仓储部'],union(STORE,QUALITY),[('main','我的工作'),('stock','库存作业'),('team','异常协同')])}
    quick={
      '研发门户':['start','model-view:rd_task:mine','model-view:rd_hours:mine','model:rd_change','model:rd_delivery','model:rd_solution'],
      '营销门户':['crm-customers','crm-opportunities','crm-quotes','crm-orders','model:mk_demand','model:mk_sample'],
      '财务门户':['start','model:pay_batch','model:pay_calculation','model:pay_payment','model:fin_profit','model:fin_position'],
      '人事门户':['start','model:hr_profile','model:hr_attendance_month','model:hr_training_plan','model:pm_goal','model:pm_review'],
      '采购门户':['model:sc_request','model:sc_order','model:sc_delivery','model:sc_shortage','model:sc_return','start'],
      '运营门户':['crm-orders','crm-service','model:sc_delivery','model:sc_shortage','start','documents'],
      '仓库门户':['model:sc_arrival','model:sc_receipt','model:sc_issue','model:sc_transfer','model:sc_count','model:sc_aging']}
    for name,(title,subtitle,depts,audience,pages) in specs.items():
        old=next(p for p in BEFORE.values() if p['configuration']['name']==name);c=cp(old['configuration'])
        c['audience']=union(audience,departments(*depts));c['autoAssign']=False;c['isDefault']=False
        c['pages']=[dict(id=id,title=t,scopeEnabled=False) for id,t in pages];c['dashboard']['enabled']=False
        c['banner'].update(title=title,subtitle=subtitle,note='我的工作 · 岗位协同',density='slim')
        c.update(gap=16,mobileLayout='workbench');c['widgets']=[shortcuts(quick[name]),work(),calendar()]
        configs[old['id']]=c
    def add(name,*ws):next(c for c in configs.values() if c['name']==name)['widgets'].extend(ws)
    add('研发门户',
      record('my_tasks','我的研发任务','rd_task',['project','task_type'],'assignee',view='mine',status='status',due='plan_end',completed='actual_end',closed=['已完成']),
      record('my_changes','我负责的变更与整改','rd_change',['project','change_type'],'owner',status='status',due='due_date',completed='closed_on',closed=['已关闭']),
      record('my_hours','我的工时登记','rd_hours',['work_date','hours'],'person',page='delivery',view='mine'),
      record('my_deliveries','我提交的交付资料','rd_delivery',['project','deliverable_type'],'submitted_by',page='delivery'),
      record('my_validation','我的客户验证跟进','rd_validation',['project','result'],'owner',page='delivery'),
      record('my_scores','我的积分记录','rd_score',['awarded_points','confirmed_on'],'person',page='delivery',view='mine'),
      record('team_projects','项目推进与排期','rd_project',['customer','manager','priority'],page='team',audience=RDM,status='status',due='plan_end',completed='actual_end',closed=['项目完成']),
      record('team_overdue','延期任务跟进','rd_task',['project','assignee'],page='team',audience=RDM,status='status',due='plan_end',completed='actual_end',closed=['已完成'],overdue=True),
      record('my_acceptance','分配给我的验收','rd_task',['project','assignee'],'reviewer',page='team',audience=RDM,status='status'))
    add('营销门户',crm('my_followups','我的客户跟进','activities'),crm('my_customers','我的客户','customers'),
      crm('my_opportunities','我的商机','opportunities',page='business'),crm('my_quotes','我的报价','quotes',page='business'),crm('my_orders','我的订单','orders',page='business'),
      record('my_demands','我的客户需求','mk_demand',['customer','manager'],'owner',page='business',view='mine'),
      record('my_samples','我的送样协同','mk_sample',['customer','manager'],'owner',page='business',view='mine'),
      crm('team_customers','授权团队客户','customers','all','team',MKM),crm('team_opportunities','授权团队商机','opportunities','all','team',MKM))
    add('财务门户',
      record('batches','核算批次办理','pay_batch',['period','status'],audience=PAY),
      record('payment','发放登记与核对','pay_payment',['person','period','paid_on'],audience=CASH),
      record('calculations','工资单核算与复核','pay_calculation',['person','period'],page='payroll',audience=PAY),
      record('payroll_batches','批次进度与关账','pay_batch',['period','status','expected_count'],page='payroll',audience=PAY),
      record('profit','经营损益填报与核对','fin_profit',['period'],page='finance',audience=FIN),
      record('position','资产负债资料核对','fin_position',['as_of'],page='finance',audience=FIN))
    add('人事门户',
      record('attendance','考勤核对办理','hr_attendance_month',['person','period','status'],audience=HR),
      record('my_training','我负责的培训计划','hr_training_plan',['course','start','end'],'owner',audience=TRAIN,status='status'),
      record('profiles','员工档案办理','hr_profile',['person'],page='people',audience=HR),
      record('training_plans','培训组织与跟进','hr_training_plan',['course','owner','start','end'],page='people',audience=TRAIN,status='status'),
      record('pm_goals','目标责任书跟进','pm_goal',['person','manager'],page='performance',audience=PM),
      record('pm_reviews','分配给我的评价','pm_review',['person'],'manager',page='performance',audience=PM,view='team'),
      record('pm_calibration','校准与发布办理','pm_calibration',['person'],page='performance',audience=roles('PM_OPERATOR','PM_REVIEW','PM_COMMITTEE')),
      record('pm_appeals','申诉处理','pm_appeal',['person','manager'],page='performance',audience=roles('PM_OPERATOR','PM_REVIEW','PM_COMMITTEE')),
      record('pm_improvement','绩效改进跟进','pm_improvement',['person','manager'],page='performance',audience=PM))
    add('采购门户',
      record('my_delivery','我的交期与催交','sc_delivery',['order','material'],'owner',view='mine',status='status',due='promised_date',completed='actual_date',closed=['已到货','已关闭']),
      record('my_shortage','我的缺料处理','sc_shortage',['material','shortage_qty'],'owner',view='mine',status='status',due='required_date',closed=['已消缺']),
      record('my_requests','我的采购申请','sc_request',['owner'],'owner',page='business',view='mine',status='status'),
      record('my_orders','我的采购订单协同','sc_order',['owner'],'owner',page='business',view='mine',status='status'),
      record('team_delivery','团队交期跟进','sc_delivery',['order','material','owner'],page='team',audience=SCM,status='status',due='promised_date',completed='actual_date',closed=['已到货','已关闭'],overdue=True),
      record('team_shortage','缺料分工与推进','sc_shortage',['material','owner','shortage_qty'],page='team',audience=SCM,status='status'))
    add('运营门户',crm('my_orders','我负责的订单协同','orders'),crm('my_service','我负责的服务工单','service'),
      record('my_delivery','我的交期跟进','sc_delivery',['order','material'],'owner',page='delivery',view='mine',status='status',due='promised_date',completed='actual_date',closed=['已到货','已关闭']),
      record('my_shortage','我的缺料协调','sc_shortage',['material','shortage_qty'],'owner',page='delivery',view='mine',status='status'),
      crm('authorized_orders','授权订单交付','orders','all','delivery',OPS),crm('authorized_service','授权客户服务','service','all','delivery',OPS))
    add('仓库门户',
      record('my_receipts','我的入库执行','sc_receipt',['owner'],'owner',view='mine',status='status'),
      record('my_issues','我的出库执行','sc_issue',['owner','recipient'],'owner',view='mine',status='status'),
      record('my_arrivals','我的到货登记','sc_arrival',['owner'],'owner',page='stock',view='mine',status='status'),
      record('my_transfers','我的调拨任务','sc_transfer',['owner'],'owner',page='stock',view='mine',status='status'),
      record('my_counts','我的盘点任务','sc_count',['owner'],'owner',page='stock',view='mine',status='status'),
      record('aging','库龄与呆滞处理','sc_aging',[],page='team',audience=SCM),
      record('returns','退货与质量协同','sc_return',['owner'],page='team',audience=union(STORE,QUALITY),status='status'))
    for c in configs.values():
        for i,w in enumerate(c['widgets']):w['mobileOrder']=i
    return configs

def main():
    configs=build();OUT.write_text(json.dumps(configs,ensure_ascii=False,indent=2),'utf8')
    if '--apply' not in sys.argv:print('Prepared',len(configs),'department configurations');return
    a=login('admin');path=LOCAL/'receipt.json';receipt=json.loads(path.read_text('utf8')) if path.exists() else {}
    def req(method,url,body=None):
        r=call(a,method,'/api'+url,**({'json':body} if body is not None else {}));assert r.status_code==200,(url,r.status_code,r.text[:600]);return r.json()
    def persist():path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
    for pid,c in configs.items():
        entry=receipt.get(pid,{})
        if entry.get('published'):continue
        live=req('GET','/admin/portals/'+pid);expected=entry.get('saved',BEFORE[pid]);assert live==expected,'Concurrent changes must be preserved: '+c['name']
        if not entry:
            entry={'saved':req('PUT','/admin/portals/'+pid,dict(version=live['version'],configuration=c))};receipt[pid]=entry;persist()
        entry['published']=req('POST','/admin/portals/'+pid+'/publish',dict(version=entry['saved']['version']));persist();print(c['name'],'published V'+str(entry['published']['publishedVersion']))
    for pid,p in BEFORE.items():
        if pid not in configs:assert req('GET','/admin/portals/'+pid)==p,'Unrelated portal changed'
    menu_path=LOCAL/'menu-access-receipt.json'
    menu_receipt=json.loads(menu_path.read_text('utf8')) if menu_path.exists() else {}
    menu_before=json.loads((LOCAL/'menu-access-before.json').read_text('utf8'))
    for mid,baseline in menu_before.items():
        if mid in menu_receipt:continue
        pid=baseline['resource']['pageKey'].removeprefix('portal:')
        live=req('GET','/admin/access/resources/'+mid)
        assert live==baseline,'Concurrent menu changes must be preserved: '+mid
        portal=req('GET','/admin/portals/'+pid)
        assert portal==receipt[pid]['published'],'Portal changed since reviewed publication: '+pid
        rules=[dict(subjectType=r['type'],subjectId=r['id'],includeDescendants=r['descendants'],minLevel=r['minLevel'],maxLevel=r['maxLevel']) for r in portal['configuration']['audience']]
        req('PUT','/admin/access/resources/'+mid,{**live['resource'],'rules':rules})
        menu_receipt[mid]=req('GET','/admin/access/resources/'+mid)
        menu_path.write_text(json.dumps(menu_receipt,ensure_ascii=False,indent=2),'utf8')
        print(baseline['resource']['name'],'menu audience aligned')
    print('Seven portals and mounted menus configured; unrelated portals preserved')

if __name__=='__main__':main()
