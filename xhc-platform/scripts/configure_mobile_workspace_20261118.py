"""Apply the requested mobile home presentation once, with backups and optimistic versions.

This changes only five configured mobile portals and their application descriptions.
It does not install business data, broaden permission scopes or configure external services.
"""
import json,sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
WORK=ROOT/'.local/mobile-workspace-redesign'
RECEIPT=WORK/'published.json'
OUT=ROOT/'configurations/mobile-workbenches'
PLAN={
 'crm':('客户、跟进与成交，掌握业务进展。',[('crm-customers','customer'),('crm-activities','calendar'),('crm-opportunities','funnel'),('crm-quotes','quote'),('crm-orders','cart'),('crm-receivables','wallet'),('crm-payments','receipt'),('crm-contacts','addressBook')],['我的客户','我的跟进']),
 'research':('推进项目任务，跟进变更与交付。',[('model:rd_project','chip'),('model:rd_task','clipboardCheck'),('model:rd_request','form'),('model:rd_hours','clock'),('model:rd_change','gitBranch'),('model:rd_delivery','folderOpen'),('model:rd_validation','handshake'),('model:rd_solution','bookOpen')],['研发任务','变更与整改']),
 'supply':('从采购到入库，让库存流转更清楚。',[('model:sc_request','cart'),('model:sc_order','contract'),('model:sc_delivery','truck'),('model:sc_receipt','package'),('model:sc_issue','boxes'),('model:sc_stock','warehouse'),('model:sc_count','clipboardCheck'),('model:sc_aging','clock')],['交期与催交','缺料处理']),
 'finance':('核算、发放与对账，及时完成财务事项。',[('model:pay_batch','calculator'),('model:pay_calculation','receipt'),('model:pay_payment','wallet'),('model:pay_adjustment','coins'),('model:fin_receivable','growth'),('model:fin_payable','creditCard'),('model:pay_project_cost','pieChart'),('model:fin_profit','fileChart')],['核算批次','发放登记']),
 'hr':('人员、考勤与成长，一站办理人事事务。',[('portal:7a50940b-8e7d-4e33-9ea8-2401406a06b3','addressBook'),('model-view:hr_profile:main','badge'),('model:hr_onboarding','handshake'),('model-view:hr_recruit_request:main','users'),('model:hr_attendance_month','attendance'),('model-view:hr_training_plan:main','graduation'),('model-view:pm_result:main','award'),('model-view:hr_service:main','messageSquare')],['员工服务','招聘需求'])
}

SHORT_LABELS={
 'crm':['客户管理','跟进拜访','商机管理','报价管理','销售订单','回款计划','回款登记','联系人'],
 'research':['研发项目','任务台账','项目立项','工时管理','变更整改','交付资料','客户验证','方案资料'],
 'supply':['采购申请','采购订单','交期催交','入库执行','出库执行','库存明细','库存盘点','呆滞分析'],
 'finance':['核算批次','工资核算','工资发放','调整补发','应收核对','应付核对','人工成本','经营损益'],
 'hr':['企业通讯录','员工档案','入职办理','招聘需求','考勤核对','培训计划','绩效结果','人事服务']
}

def main():
 if RECEIPT.exists():raise SystemExit('Already applied; preserve subsequent administrator changes. See '+str(RECEIPT))
 WORK.mkdir(parents=True,exist_ok=True);s=login('admin')
 def req(method,path,body=None):
  r=call(s,method,'/api'+path,**({'json':body} if body is not None else {}))
  assert r.status_code==200,(path,r.status_code,r.text[:250]);return r.json()
 menus=req('GET','/admin/mobile-applications/options')['menus'];byid={m['id']:m for m in menus};receipt=json.loads((WORK/'progress.json').read_text('utf8')) if (WORK/'progress.json').exists() else {}
 for slug,(description,entries,labels) in PLAN.items():
  if slug in receipt:
   print('Preserved already published '+slug);continue
  a=req('GET','/admin/mobile-applications/'+slug);p=req('GET','/admin/portals/'+a['portal_id'])
  # Record the exact current versions; never replay a stale installation configuration.
  (WORK/(slug+'-portal-backup.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf8')
  (WORK/(slug+'-application-backup.json')).write_text(json.dumps(a,ensure_ascii=False,indent=2),'utf8')
  def inside(mid):
   seen=set()
   while mid and mid not in seen:
    if mid==a['menu_id']:return True
    seen.add(mid);mid=byid.get(mid,{}).get('parentId')
   return False
  chosen=[]
  for key,icon in entries:
   matches=[m for m in menus if m.get('pageKey')==key and m.get('enabled') and inside(m['id'])]
   assert len(matches)==1,(slug,key,'missing or ambiguous menu');chosen.append((matches[0],icon))
  c=deepcopy(p['configuration']);c['mobileLayout']='workspace'
  for w in c['widgets']:
   if w['type'] in ['work','records','crmRecords','notices','calendar','messages']:w.setdefault('appearance',{})['mobilePreviewLimit']=3
   if w['id']=='daily_tasks':w['title']='待我处理'
   if w['id']=='daily_shortcuts':
    w['menuIds']=[m['id'] for m,_ in chosen];w.setdefault('appearance',{}).update(appsLayout='panel',appsColumns=4,mobileMenuLimit=8,shortcutOrder='selected',menuIcons={m['id']:icon for m,icon in chosen},mobileMenuLabels={m['id']:label for (m,_),label in zip(chosen,SHORT_LABELS[slug])})
   if w['id']=='module_summary':
    for metric,label in zip(w['analysis']['metrics'],labels):metric['label']=label
  saved=req('PUT','/admin/portals/'+p['id'],dict(version=p['version'],configuration=c))
  published=req('POST','/admin/portals/'+p['id']+'/publish',dict(version=saved['version']))
  body=dict(id=slug,name=a['name'],description=description,icon=a['icon'],menuId=a['menu_id'],portalId=a['portal_id'],mode=a['mode'],targetMenuId=a.get('target_menu_id'),enabled=a['enabled'],sortOrder=a['sort_order'],version=a['version'])
  app=req('PUT','/admin/mobile-applications/'+slug,body)
  receipt[slug]=dict(portalId=p['id'],previousVersion=p['publishedVersion'],publishedVersion=published['publishedVersion'],applicationVersion=app['version'])
  (WORK/'progress.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
  (OUT/(slug+'-portal.json')).write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf8')
  (OUT/(slug+'-application.json')).write_text(json.dumps(body,ensure_ascii=False,indent=2),'utf8')
  print('Published',slug,published['publishedVersion'],flush=True)
 RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')

if __name__=='__main__':main()
