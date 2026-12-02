"""One-time audited portal publication. Does not create business/demo data."""
import copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/ceo-overview-20261110'
PID='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'

def main():
 LOCAL.mkdir(parents=True,exist_ok=True)
 receipt=LOCAL/'published.json'
 if receipt.exists():raise SystemExit('Already published. Refusing to overwrite later administrator edits.')
 session=login('admin')
 def req(method,path,body=None):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}))
  if r.status_code!=200:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:500]}')
  return r.json()
 before=req('GET','/admin/portals/'+PID)
 original=json.loads((LOCAL/'before.json').read_text('utf8'))
 assert before['version']==original['version'] and before['configuration']==original['configuration'],'Portal changed since review; rebase explicitly.'
 all_portals=req('GET','/admin/portals?page=1&pageSize=1000')
 entries=all_portals if isinstance(all_portals,list) else all_portals['items']
 others={p['id']:req('GET','/admin/portals/'+p['id']) for p in entries if p['id']!=PID}
 (LOCAL/'other-portals-before.json').write_text(json.dumps(others,ensure_ascii=False,indent=2),'utf8')
 c=copy.deepcopy(before['configuration'])
 def metric(id,label,source,field='',**kw):
  m=dict(id=id,label=label,sourceType='model',sourceId=source,schemaVersion=1,versionScope='compatible',domain='finance',aggregation='sum',valueField=field,secondField='',dateField='period',timeMode='period',snapshotMode='all',snapshotGroupField='',statuses=['APPROVED'],filters=[],currency='CNY',unit='元',precision=2,target=None,warning=None,direction='higher',description='按当前授权记录与字段统计，排除已归档记录。',formulaNote='',scopePersonField='',scopeDepartmentField='',scopeNote='')
  m.update(kw);return m
 def profit(id,label,field,**kw):return metric(id,label,'fin_profit',field,filters=[dict(field='currency',value='CNY')],description='财务管理 · 经营损益核对；仅已复核通过的 CNY 数据，按会计期间首日纳入。按周/日筛选时不代表该周/日完整确认收入。',**kw)
 def position(id,label,field,**kw):return metric(id,label,'fin_position',field,dateField='as_of',timeMode='snapshot',snapshotMode='latest',snapshotGroupField='company',filters=[dict(field='currency',value='CNY')],description='财务管理 · 资产负债与资金快照；截至结束日，每个核算主体取最新已复核 CNY 快照。多个主体应先确认合并及抵销口径。',**kw)
 def pending(id,label,unit,note,description,**kw):return metric(id,label,'',sourceType='pending',schemaVersion=0,versionScope='exact',statuses=[],unit=unit,formulaNote=note,description=description,**kw)
 def calculated(id,label,operation,top,bottom,unit,**kw):return metric(id,label,'',sourceType='calculated',schemaVersion=0,versionScope='exact',statuses=[],unit=unit,calculation=dict(operation=operation,numerator=top,denominator=bottom),**kw)
 def tile(id,title,caption,icon,accent,metrics,order):
  return dict(id=id,title=title,type='kpi',span=4,height=0,pageId='main',showHeader=True,tone='card',audience=[],mobileOrder=order,mobileVisible=True,desktopVisible=True,appearance=dict(icon=icon,caption=caption,accent=accent,emphasis='standard'),analysis=dict(metrics=metrics,kpiLayout='overview',chart='line',dimension='@status',accent=accent))
 old={w['id']:w for w in c['widgets']}
 orders=copy.deepcopy(old['core']['analysis']['metrics'][0]);orders.update(id='orders',label='已审批订单额',formulaNote='CRM 含税订单，不等同确认营收')
 payments=copy.deepcopy(old['core']['analysis']['metrics'][1]);payments.update(id='payments',label='期间登记回款',formulaNote='CRM 已登记回款；未代表财务核销')
 revenue=profit('revenue','已复核营业收入','revenue',formulaNote='所选会计期间 · 不含税 · CNY')
 sales=tile('overview_sales','业绩与利润','收入规模 · 毛利质量','chart','#3567bd',[
  revenue,profit('gross','销售毛利','gross_profit'),profit('margin','销售毛利率','gross_profit',aggregation='ratio',secondField='revenue',unit='%'),orders,profit('net','净利润','net_profit')],0)
 finance=tile('overview_receivables','应收与资金','收款进度 · 现金与风险','wallet','#2e8c8b',[
  position('ar','应收账款余额','receivables',formulaNote='截至结束日 · 各主体最新已复核余额'),payments,position('cash','货币资金','cash'),
  pending('overdue','逾期应收款','元','按到期日与未核销余额判断','待金蝶云星空的已核销应收明细接入后统计；CRM 计划应收不能代替财务逾期余额。',timeMode='snapshot',direction='lower'),position('debt','资产负债率','liabilities',aggregation='ratio',secondField='assets',unit='%',direction='lower')],1)
 def inventory(id,label,model,**kw):return metric(id,label,model,'value',schemaVersion=2,domain='warehouse',statuses=[],timeMode='snapshot',dateField='as_of',snapshotMode='batch',filters=[dict(field='currency',value='CNY')],description='采购库存管理的整批业务快照；截至结束日取最新业务日期，先选整批再筛选风险类别。必须完整录入该日所有明细，不累计多日库存。金蝶云星空尚未实际接入。',**kw)
 stock=inventory('stock','库存金额','sc_stock',formulaNote='最新库存快照 · 按账面成本 · CNY')
 aging=inventory('aging','库龄分析覆盖金额','sc_aging')
 slow=inventory('slow','呆滞库存金额','sc_aging');slow['filters'].append(dict(field='risk',value='呆滞'))
 old_stock=inventory('old_stock','一年以上库存','sc_aging');old_stock['filters'].append(dict(field='age_band',value='一年以上'))
 stock_rate=calculated('slow_rate','呆滞金额占比','percentage',['slow'],['aging'],'%',timeMode='snapshot',domain='warehouse',formulaNote='同批呆滞金额 ÷ 库龄分析覆盖金额',description='分子和分母来自同一批库龄分析。缺失、无记录或分母不大于零时不计算。风险标准由仓库业务维护。')
 warehouse=tile('overview_stock','库存与呆滞','资金占用 · 长库龄风险','package','#aa7b3f',[stock,slow,stock_rate,old_stock,aging],2)
 score=metric('score','正式结果平均分','pm_result','final_score',domain='performance',aggregation='avg',dateField='release_on',statuses=[],filters=[dict(field='status',value='已发布')],unit='分',formulaNote='期间内已发布结果 · 按结果人次平均',description='人事绩效管理 · 正式发布的不可变结果，按发布日期纳入；不同周期同一员工可有多条，不当作员工人数。申诉更正另留裁决，不篡改原发布得分。',scopePersonField='person',scopeDepartmentField='department')
 result_count=copy.deepcopy(score);result_count.update(id='result_count',label='已发布考核结果',aggregation='count',valueField='',unit='人次',precision=0,formulaNote='所选期间发布的结果条数；同一人多个周期可重复')
 coefficient=copy.deepcopy(score);coefficient.update(id='coefficient',label='平均绩效系数',valueField='coefficient',unit='倍',formulaNote='期间已发布结果的绩效系数平均值')
 improvement=metric('improvement','进行中的改进计划','pm_improvement',domain='performance',aggregation='count',unit='项',precision=0,statuses=[],timeMode='snapshot',dateField='@created',filters=[dict(field='status',value='进行中')])
 appeal=metric('appeal','待审批绩效申诉','pm_appeal',domain='performance',aggregation='count',unit='项',precision=0,statuses=['PENDING'],timeMode='snapshot',dateField='@created')
 performance=tile('overview_performance','绩效与改善','正式结果 · 申诉与改进','award','#7263ab',[score,result_count,coefficient,improvement,appeal],3)
 research_metrics=[m for w in c['widgets'] if w.get('pageId')=='research' for m in w.get('analysis',{}).get('metrics',[])]
 def research(key,label):
  m=copy.deepcopy(next(m for m in research_metrics if m['id']==key));m['label']=label;return m
 efficiency=tile('overview_efficiency','人效与交付','人员投入 · 技术交付效率','users','#387da0',[
  pending('per_capita','人均营业收入','元/人','营业收入 ÷ 同期平均在职人数','期均在职人数和组织历史未接通；不能使用通讯录账号数或当前档案数量代替，也不能用全公司营收除某部门人数。',domain='hr'),
  research('hours','已确认研发投入'),research('points_person','已确认贡献积分'),research('on_time','研发任务按期率'),research('lead_days','任务平均完成周期')],4)
 cost=profit('cost','营业成本','operating_cost');expense=profit('expense','期间费用','period_expense')
 returns=tile('overview_returns','投入产出比','公司经营口径 · 非项目 ROI','chart','#497d61',[
  calculated('multiple','经营投入产出比','divide',['revenue'],['cost','expense'],'倍',formulaNote='营业收入 ÷（营业成本＋期间费用）',description='同期间、同主体口径的已复核 CNY 损益数据先分别汇总后计算；投入含期间费用中的研发和人工，不重复添加工资。此为经营费用口径，不是项目投资回报、现金流回报或净利润率。'),
  calculated('return_rate','经营投入收益率','returnRate',['revenue'],['cost','expense'],'%',formulaNote='（收入－成本－费用）÷（成本＋费用）',description='营业收入减营业成本及期间费用后的经营回报，除以营业成本与期间费用。未计其他收益和所得税；不能等同净利润率。'),
  copy.deepcopy(revenue),cost,expense],5)
 charts=[]
 for id,title,caption,kind,dim,metric_,chart,accent in [
  ('overview_revenue_trend','营业收入趋势','已复核 · 会计期间','trend','@status',revenue,'area','#3567bd'),
  ('overview_aging_mix','库存库龄分布','同一批库龄金额 · CNY','composition','age_band',aging,'bar','#aa7b3f'),
  ('overview_performance_mix','绩效等级分布','已发布结果 · 按人次','composition','grade',result_count,'bar','#7263ab')]:
  w=tile(id,title,caption,'chart',accent,[copy.deepcopy(metric_)],6+len(charts));w.update(type=kind,height=370);w['analysis'].update(chart=chart,dimension=dim,kpiLayout='cards');charts.append(w)
 c['widgets']=[sales,finance,warehouse,performance,efficiency,returns,*charts,*[w for w in c['widgets'] if w.get('pageId','main')!='main']]
 assert len(c['widgets'])<=64
 assert [w for w in c['widgets'] if w['pageId']!='main']==[w for w in original['configuration']['widgets'] if w['pageId']!='main']
 (LOCAL/'proposed.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf8')
 saved=req('PUT','/admin/portals/'+PID,dict(version=before['version'],configuration=c))
 published=req('POST','/admin/portals/'+PID+'/publish',dict(version=saved['version']))
 receipt.write_text(json.dumps(published,ensure_ascii=False,indent=2),'utf8')
 (ROOT/'configurations/ceo-overview-20261110.json').write_text(json.dumps(published['configuration'],ensure_ascii=False,indent=2),'utf8')
 for pid,old in others.items():
  now=req('GET','/admin/portals/'+pid);assert now['version']==old['version'] and now['configuration']==old['configuration'],'Another portal changed: '+pid
 print('CEO published V'+str(published['publishedVersion'])+'; 6 overview cards + 3 charts; other pages and portals unchanged; no business records created.')

if __name__=='__main__':main()
