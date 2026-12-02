"""Marketing collaboration is configuration, never runtime business-name branches."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from application_config import *
roles=dict(MK_SALES='营销业务员',MK_MANAGER='营销主管',MK_ENGINEER='样品工程师',MK_QUALITY='样品质检',MK_LOGISTICS='样品物流',MK_EXECUTIVE='营销经营管理')
a=Application('marketing-collaboration','营销协同',roles)
manager=['ADMIN','MK_MANAGER'];sales=manager+['MK_SALES'];engineering=manager+['MK_ENGINEER','RD_MANAGER','RD_MEMBER'];quality=manager+['MK_QUALITY'];logistics=manager+['MK_LOGISTICS'];everyone=list(dict.fromkeys(sales+engineering+quality+logistics+['MK_EXECUTIVE']))
financial=manager+['MK_SALES','MK_EXECUTIVE']
a.data.update(globalRoles=manager+['MK_EXECUTIVE'],financialRoles=financial,sourceNotice='客户与商机取自 CRM；订单、已登记回款与概率预测分别展示，按币种和期间核对。金蝶云星空未接通，这些数据不代表已确认营业收入、库存或财务过账。')
def add(id,name,group,fields,columns,states,write,icon='clipboard',read=None,personal=None):
 m=a.model(id,name,group,fields,columns,states=states,write=write,read=read or everyone,readAllRoles=manager+['MK_EXECUTIVE','RD_MANAGER'],editAllRoles=manager+(['RD_MANAGER'] if 'RD_MANAGER' in write else []),personalFields=personal or ['owner'],icon=icon)
 m['schema']['serialization']=dict(group='marketing_collaboration',field='title')
 m['schema']['workspace']['views'].append(view('global','全局'+name,columns,type='ANALYSIS'));m['globalView']='global';m['schema']['view']['detailLinks']=['title']
 return m
def fields(m):return m['schema']['fields']
def checks(m,*c):m['schema']['constraints'].extend(c)
def entry(m,key,**mapping):m['schema']['workspace'].update(entryReference=key,entryMappings=mapping)
def consistent(m,ref,**mapping):checks(m,dict(type='REFERENCE_FIELDS',reference=ref,mappings={v:k for k,v in mapping.items()},message='来源客户、需求或上游单据与当前填写不一致。'))
def guard(m,key,approved=False,stateField='status',states=None):checks(m,dict(type='REFERENCE_GUARD',reference=key,approved=approved,message='请完成来源审批及前置办理。',**(dict(stateField=stateField,states=states) if states else {})))
def limit(m,key,value,source):checks(m,dict(type='REFERENCE_LIMIT',reference=key,field=value,source=source,mappings={},message='累计执行数量不能超过来源额度（含草稿和历史版本）。'))
def dates():return [date('plan_start','预计开始'),date('plan_end','预计结束',True),date('actual_start','实际开始'),date('actual_end','实际结束')]
def rule(m,id,conditions,*effects):m['schema']['presentation']['rules'].append(dict(id=id,conditions=conditions,effects=list(effects)))
def required(m,state,*keys):rule(m,'required_'+str(len(m['schema']['presentation']['rules'])),[dict(field='status',op='EQ',value=state)],*[dict(type='REQUIRED',field=k) for k in keys])
def flow(m,role,status):
 a.flow(m,role,status);n=a.data['flows'][-1]['definition']['nodes'][0];n['approverPolicy']={'self':'EXCLUDE'}
 for key in ['writeRoles','editAllRoles']:
  if role not in m[key]:m[key].append(role)
 for action in a.data['actions']:
  if action['modelId']==m['id'] and role not in action['roles']:action['roles'].append(role)
def relation_to(m,id,label,child,key,cols):m['schema']['workspace']['relations'].append(relation(id,label,child,key,cols))
def overdue(m,key='owner'):
 m['schema']['alerts']=[dict(id='overdue',name='办理逾期',enabled=True,ownerField=key,roles=['MK_MANAGER'],conditions=[dict(field='plan_end',op='DAYS_AFTER',value=1),dict(field='status',op='NE',value=next(f for f in fields(m) if f['key']=='status')['options'][-1])])]
# The demand is the customer-facing record. R&D creates its ordinary request from this source.
demand=add('mk_demand','客户需求','客户与研发协同',[ref('opportunity','关联商机','opportunities','CRM'),ref('customer','CRM 客户','customers','CRM',True),ref('contact','客户联系人','contacts','CRM'),person('owner','业务负责人',True),person('manager','研发对接人'),select('priority','优先级',['正常项目','加急插单'],True),field('power','功率 / 产品规格'),field('protocol','方案协议'),*dates(),field('requirements','需求与验收标准','textarea',True,width=3),field('attachments','需求附件','attachment',width=3),field('closure_note','验收结论','textarea',width=3)],['title','customer','priority','status','owner','plan_end'],['待评估','已确认','研发跟进','已验收','已关闭'],sales+['RD_MANAGER'],icon='goal',personal=['owner','manager'])
entry(demand,'opportunity',customer='record_customer',owner='record_owner',requirements='need',title='record_name')
flow(demand,'MK_MANAGER','已确认');a.chain(demand,['已确认','研发跟进','已验收','已关闭'],sales+['RD_MANAGER']);a.lock(demand,['已关闭']);overdue(demand)
relation_to(demand,'initiations','研发立项申请','rd_request','demand',['title','priority','manager','plan_end'])
relation_to(demand,'samples','送样申请','mk_sample','demand',['title','status','quantity','plan_end'])
sample=add('mk_sample','送样申请','样品交付',[ref('demand','客户需求','mk_demand',required=True),ref('customer','CRM 客户','customers','CRM',True),ref('project','关联研发项目','rd_project'),ref('product','送样产品','products','CRM',True),ref('previous_feedback','上轮客户反馈','mk_feedback'),person('owner','业务负责人',True),person('manager','制样负责人',True),num('quantity','申请样品数',True),*dates(),field('requirements','规格与验收要求','textarea',True,width=3),field('attachments','技术附件','attachment',width=3),field('close_note','结案说明','textarea',width=3)],['title','customer','product','quantity','status','owner','plan_end'],['待申请','已批准','已关闭'],sales+['RD_MANAGER'],icon='package',personal=['owner','manager'])
entry(sample,'demand',customer='customer',owner='owner',manager='manager',requirements='requirements',plan_end='plan_end');consistent(sample,'demand',customer='customer');guard(sample,'demand',True);checks(sample,rng('quantity',.0001));flow(sample,'MK_MANAGER','已批准');a.action(sample,'close','验收结案',{'status':fixed('已关闭')},['已批准'],'已关闭',sales);required(sample,'已关闭','close_note');a.lock(sample,['已关闭']);overdue(sample)
sample['schema']['recordSources']=[dict(id='acceptance',name='客户通过反馈',modelId='mk_feedback',version=1,mode='ONE',empty='ERROR',requireAll=False,when=dict(field='status',value='已关闭'),conditions=[dict(field='sample',op='EQ',source='$record'),dict(field='result',op='EQ',value='验收通过'),dict(field='status',op='EQ',value='已确认')],mappings=[dict(target='close_note',field='content',op='VALUE')],message='结案前须有一条已确认的客户通过反馈。')]
for id,label,mid,key,cols in [('tasks','制样任务','mk_sample_task','sample',['title','status','assignee','quantity','plan_end']),('shipments','寄送记录','mk_shipping','sample',['title','carrier','tracking','quantity','status']),('feedback','客户反馈','mk_feedback','sample',['title','result','status','feedback_date'])]:relation_to(sample,id,label,mid,key,cols)
task=add('mk_sample_task','制样任务','样品交付',[ref('sample','送样申请','mk_sample',required=True),ref('customer','CRM 客户','customers','CRM',True),ref('product','产品','products','CRM',True),person('owner','业务负责人',True),person('assignee','制样工程师',True),num('quantity','制样数量',True),*dates(),num('hours','实际工时'),field('requirements','任务要求','textarea',True,width=3),field('completion','制样结果','textarea',width=3),field('attachments','制样证据','attachment',width=3)],['title','sample','assignee','quantity','status','plan_end'],['待制样','制样中','已完成'],engineering,icon='flask',personal=['owner','assignee'])
entry(task,'sample',customer='customer',product='product',owner='owner',assignee='manager',requirements='requirements',quantity='quantity',plan_end='plan_end');guard(task,'sample',True);consistent(task,'sample',customer='customer',product='product');limit(task,'sample','quantity','quantity');checks(task,rng('quantity',.0001),rng('hours',0,10000));a.action(task,'start','开始制样',{'status':fixed('制样中'),'actual_start':{'context':'TODAY','ifEmpty':True}},['待制样'],'制样中',engineering);a.action(task,'finish','提交检验',{'status':fixed('已完成'),'actual_end':{'context':'TODAY'}},['制样中'],'已完成',engineering);required(task,'已完成','completion','actual_start','hours','attachments');a.lock(task,['已完成']);overdue(task,'assignee');relation_to(task,'checks','检验批次','mk_sample_check','task',['title','quantity','accepted','rejected','status'])
check=add('mk_sample_check','样品检验','样品交付',[ref('task','制样任务','mk_sample_task',required=True),ref('sample','送样申请','mk_sample',required=True),person('owner','质检负责人',True),num('quantity','检验数量',True),num('accepted','合格数量',True),num('rejected','不合格数量',True),field('accounted','检验合计','number',calculation=dict(op='EXPRESSION',expression='accepted+rejected',scale=4)),date('checked_on','检验日期',True),field('result_note','检验结论','textarea',True,width=3),field('attachments','检验报告','attachment',width=3)],['title','task','quantity','accepted','rejected','status'],['待检验','已确认'],quality,icon='shield',personal=['owner'])
entry(check,'task',sample='sample',quantity='quantity');guard(check,'task',states=['已完成']);consistent(check,'task',sample='sample');limit(check,'task','quantity','quantity');checks(check,rng('quantity',.0001),rng('accepted'),rng('rejected'),dict(type='FIELD_COMPARE',left='quantity',right='accounted',op='EQ',message='合格与不合格数量之和必须等于检验数量。'));a.chain(check,['待检验','已确认'],quality);required(check,'已确认','attachments');a.lock(check,['已确认']);relation_to(check,'shipments','合格品寄送','mk_shipping','inspection',['title','quantity','tracking','status'])
shipping=add('mk_shipping','样品寄送','样品交付',[ref('inspection','合格检验批次','mk_sample_check',required=True),ref('sample','送样申请','mk_sample',required=True),person('owner','寄送负责人',True),num('quantity','寄送数量',True),field('recipient','客户收件人',required=True),field('address','收件地址','textarea',True,width=3),field('carrier','承运商'),field('tracking','运单号码'),date('shipped_on','寄送日期'),date('plan_end','预计反馈日期',True),field('attachments','寄送凭证','attachment',width=3)],['title','sample','quantity','carrier','tracking','status','plan_end'],['待寄送','已寄送'],logistics,icon='truck')
entry(shipping,'inspection',sample='sample',quantity='accepted');guard(shipping,'inspection',states=['已确认']);consistent(shipping,'inspection',sample='sample');limit(shipping,'inspection','quantity','accepted');checks(shipping,rng('quantity',.0001));a.action(shipping,'send','确认寄送',{'status':fixed('已寄送'),'shipped_on':{'context':'TODAY'}},['待寄送'],'已寄送',logistics);required(shipping,'已寄送','carrier','tracking','attachments');a.lock(shipping,['已寄送']);relation_to(shipping,'feedback','客户验证反馈','mk_feedback','shipment',['title','result','status','feedback_date'])
feedback=add('mk_feedback','客户验证反馈','客户与研发协同',[ref('shipment','寄送记录','mk_shipping',required=True),ref('sample','送样申请','mk_sample',required=True),person('owner','业务负责人',True),date('feedback_date','反馈日期',True),select('result','客户结论',['验收通过','需要改版','重新送样'],True),field('content','反馈内容 / 验收依据','textarea',True,width=3),field('attachments','客户确认凭证','attachment',width=3)],['title','sample','result','feedback_date','owner','status'],['待确认','已确认'],sales,icon='messageSquare')
entry(feedback,'shipment',sample='sample');guard(feedback,'shipment',states=['已寄送']);consistent(feedback,'shipment',sample='sample');a.chain(feedback,['待确认','已确认'],sales);required(feedback,'已确认','attachments');a.lock(feedback,['已确认']);checks(feedback,dict(type='UNIQUE',id='shipment_feedback',fields=['shipment'],message='每次寄送保留一份最终客户确认，过程说明写入本单。'));relation_to(feedback,'rework','改版与重送申请','mk_rework','feedback',['title','status','plan_end'])
rework=add('mk_rework','改版与重新送样','客户与研发协同',[ref('feedback','客户反馈','mk_feedback',required=True),ref('sample','原送样申请','mk_sample',required=True),ref('demand','客户需求','mk_demand',required=True),ref('customer','CRM 客户','customers','CRM',True),ref('product','产品','products','CRM',True),person('owner','业务负责人',True),person('manager','制样负责人',True),num('quantity','本轮申请数量',True),date('plan_end','本轮交付期限',True),field('requirements','改版方案与复验标准','textarea',True,width=3),field('attachments','改版附件','attachment',width=3)],['title','sample','quantity','status','owner','plan_end'],['待评估','已批准'],sales+['RD_MANAGER'],icon='wrench')
entry(rework,'feedback',sample='sample',owner='owner');guard(rework,'feedback',states=['已确认']);guard(rework,'feedback',stateField='result',states=['需要改版','重新送样']);consistent(rework,'feedback',sample='sample');consistent(rework,'sample',customer='customer',product='product',demand='demand');checks(rework,rng('quantity',.0001));flow(rework,'MK_MANAGER','已批准');a.lock(rework,['已批准']);overdue(rework)
create='mk_rework_new_sample';a.data['actions'].append(dict(id=create,name='创建新一轮送样申请',modelId='mk_rework',modelVersion=1,roles=manager,definition=dict(type='CREATE_BUNDLE',placement='HOOK',steps=[dict(id='new_sample',targetModel='mk_sample',targetVersion=1,fields={**{k:source(k) for k in ['title','demand','customer','product','owner','manager','quantity','plan_end','requirements','attachments']},'status':fixed('待申请'),'previous_feedback':source('feedback')})])))
a.data['flows'][-1]['definition']['nodes'][0]['hooks']['after'].append(dict(id=create,version=1))
relation_to(feedback,'new_rounds','新一轮送样','mk_sample','previous_feedback',['title','status','quantity','plan_end'])
# Performance snapshots use a current authorized CRM source, never fake ERP revenue.
for mid,name,dimension,kind in [('mk_person_target','个人销售目标','owner','person'),('mk_department_target','部门销售目标','department','department')]:
 fs=[field(dimension,'目标人员' if kind=='person' else '目标部门',kind,True),field('period','期间 YYYY-MM / YYYY-Q1',required=True),select('currency','币种',['CNY','USD','EUR','HKD'],True),money('order_target','订单目标',True),money('receipt_target','回款目标',True),money('order_actual','已审批订单（登记期）'),money('receipt_actual','已登记回款（到账期）'),money('forecast','未赢单加权预测'),field('order_rate','订单达成 %','number',calculation=dict(op='EXPRESSION',expression='order_actual/order_target*100',scale=2)),field('receipt_rate','回款达成 %','number',calculation=dict(op='EXPRESSION',expression='receipt_actual/receipt_target*100',scale=2)),date('as_of','统计截至日期'),field('note','目标说明','textarea',width=3)]
 m=add(mid,name,'目标与经营',fs,['title',dimension,'period','currency','order_target','order_actual','receipt_actual','forecast'],['执行中'],manager,icon='chart',read=financial,personal=['owner'] if kind=='person' else [])
 if kind!='person':m['personalFields']=[]
 m['departmentScopes']=['department'] if kind!='person' else []
 m['readAllRoles']=manager+['MK_EXECUTIVE'];m['financialFields']=[f['key'] for f in fields(m) if f['type'] in ['money','number']]
 checks(m,dict(type='FORMAT',field='period',format='MONTH_OR_QUARTER',message='期间填写 YYYY-MM 或 YYYY-Q1 至 YYYY-Q4。'),dict(type='UNIQUE',id='subject_period_currency',fields=[dimension,'period','currency'],message='同一人员或部门、期间、币种只保留一个目标。'),rng('order_target',.01),rng('receipt_target',.01))
 m['schema']['recordSources']=[]
 for source_kind,date_key,result,amount,states in [('orders','record_created','order_actual','amount',['已通过','待交付','部分交付','已交付']),('payments','paid_date','receipt_actual','amount',['已登记']),('opportunities','expected_date','forecast','weighted_amount',['需求确认','方案评估','报价送样','商务谈判'])]:
  m['schema']['recordSources'].append(dict(id=source_kind,name={'orders':'审批订单','payments':'登记回款','opportunities':'加权商机'}[source_kind],sourceType='CRM',modelId=source_kind,version=1,mode='AGGREGATE',empty='DEFAULT',requireAll=True,conditions=[dict(field='record_business_owner' if kind=='person' else 'record_business_department',op='EQ',source=dimension),dict(field='currency',op='EQ',source='currency'),dict(field=date_key,op='GE',source='period',transform='PERIOD_START'),dict(field=date_key,op='LE',source='period',transform='PERIOD_END'),dict(field='record_status',op='IN',value=states)],mappings=[dict(target=result,field=amount,op='SUM')]))
 a.action(m,'refresh','重新核对 CRM 统计',{'as_of':{'context':'TODAY'}},roles=manager)
 m['schema']['workspace']['sourceNotice']='保存或点击重新核对时按最新 CRM 统计；统计负责人须有完整 CRM 读取范围与安全等级 100。季度例如 2026-Q4。订单按登记日期、回款按到账日期、预测按预计成交日归期；币种分别核算，不自动汇兑，不等同金蝶确认收入。'
 m['schema']['workspace']['metrics']=[metric('count','目标数量',icon='goal',unit='条')]
# Entry grants are scoped independently of parent menus. Editing assignees remains administrative.
for m in a.data['models']:
 for start,end in [('plan_start','plan_end'),('actual_start','actual_end')]:
  if {start,end}<={f['key'] for f in fields(m)}:checks(m,dict(type='DATE_ORDER',start=start,end=end,message='结束日期不能早于开始日期。'))
 m['protectedFields']=[f['key'] for f in fields(m) if f['key'] in ['owner','assignee','manager']]
 # Role-specific operational read access supports reference checks and cross-team handoff.
 if m['id'] in ['mk_sample','mk_sample_task','mk_sample_check','mk_shipping','mk_feedback']:
  m['readAllRoles']=list(dict.fromkeys(m['readAllRoles']+['MK_QUALITY','MK_LOGISTICS','MK_ENGINEER']))
# Preserve the upstream salesperson through operational handoffs; data scopes use this field.
for model in [check,shipping]:
 model['schema']['fields'].insert(2,person('sales_owner','关联业务员',True));model['personalFields'].append('sales_owner')
check['schema']['workspace']['entryMappings']['sales_owner']='owner'
shipping['schema']['workspace']['entryMappings']['sales_owner']='sales_owner'
consistent(check,'task',sales_owner='owner');consistent(shipping,'inspection',sales_owner='sales_owner')
# Approved forms expose only explicit operational fields through configured actions.
for action in a.data['actions']:
 if action['modelId'] in ['mk_demand','mk_sample'] and action['definition'].get('placement')!='HOOK':
  action['definition']['afterApprovalFields']=['status','close_note'] if action['modelId']=='mk_sample' else ['status','actual_end','closure_note']
  if action['modelId']=='mk_demand' and action['definition']['fields'].get('status',{}).get('value')=='已验收':action['definition']['fields']['actual_end']={'context':'TODAY'}
# Upgrade only the demand contract; older immutable releases and approvals remain usable.
consistent(demand,'opportunity',customer='record_customer');consistent(demand,'contact',customer='record_customer')
renamed={}
for action in a.data['actions']:
 if action['modelId'] in ['mk_demand','mk_person_target','mk_department_target','mk_sample','mk_sample_check','mk_shipping'] or action['id']=='mk_rework_new_sample':
  old=action['id'];action['id']=old+('_v3' if action['modelId']=='mk_demand' else '_v2');renamed[old]=action['id']
for c in [c for m in [demand,sample,check,shipping] for c in m['schema']['constraints']]:
 for edge in c.get('rules',[]):
  old=edge['permission'].removeprefix('action:').removesuffix(':execute')
  if old in renamed:edge['permission']='action:'+renamed[old]+':execute'
for flowdef in a.data['flows']:
 for node in flowdef['definition']['nodes']:
  for hooks in node.get('hooks',{}).values():
   for h in hooks:
    if h['id'] in renamed:h['id']=renamed[h['id']]
# The personal workspace shows live current-user CRM lists alongside configured ledgers.
widgets=[dict(id='crm_'+k,type='crmRecords',title=t,sourceId=k,mode='mine',span=6) for k,t in [('customers','我的客户'),('opportunities','我的商机'),('activities','我的跟进计划'),('quotes','我的报价')]]
a.data['portals']=[dict(name='营销业务工作台',roles=sales,models=['mk_demand','mk_sample','mk_person_target'],widgets=widgets),dict(name='营销管理门户',roles=manager+['MK_EXECUTIVE'],models=['mk_demand','mk_sample','mk_department_target'],widgets=[dict(id='crm_orders',type='crmRecords',title='可见销售订单',sourceId='orders',mode='all',span=6),dict(id='crm_payments',type='crmRecords',title='已登记回款',sourceId='payments',mode='all',span=6)])]
Path(__file__).with_name('manifest.json').write_text(json.dumps(a.data,ensure_ascii=False,indent=2),'utf-8')
print('Marketing configuration:',len(a.data['models']),'models,',len(a.data['flows']),'flows,',len(a.data['actions']),'actions')
