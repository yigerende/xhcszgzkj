"""Author the R&D application as portable configuration, never runtime business code."""
import json
from pathlib import Path

TASK_TYPES=['选型立项','原理图','Layout','制样','首次调试','二次调试','技术资料报告']
PROJECT_STATES=['立项完成','DI阶段','客户确认阶段','发货','项目完成','验收未通过']
TASK_STATES=['待分配','待开始','进行中','待验收','已完成','需返工','暂停']
ROLES={'RD_MEMBER':'研发执行人员','RD_MANAGER':'研发管理人员','RD_SALES':'研发立项业务员','RD_FINANCE':'研发成本核算','RD_EXECUTIVE':'研发经营查看'}
all_roles=['ADMIN',*ROLES]
members=['ADMIN','RD_MEMBER','RD_MANAGER']
managers=['ADMIN','RD_MANAGER']
finance=['ADMIN','RD_FINANCE','RD_EXECUTIVE']
models=[];actions=[]
def field(key,label,kind='text',required=False,options=None,**kw):return dict(key=key,label=label,type=kind,required=required,width=kw.pop('width',1),options=options or [],**kw)
def ref(key,label,target,source='MODEL',required=True):return field(key,label,'reference',required,config={'source':source,'target':target})
def person(key,label,required=True):return field(key,label,'person',required)
def dates():return [field(k,l,'date') for k,l in [('plan_start','预计开始'),('plan_end','预计结束'),('actual_start','实际开始'),('actual_end','实际结束')]]
def relation(id,title,model,columns,link='project',create=True):return dict(id=id,title=title,model=model,field=link,columns=columns,create=create)
def metric(id,label,source='SELF',op='COUNT',field=None,unit='项',pending=None):
 r=dict(id=id,label=label,source=source,op=op,unit=unit)
 if field:r['field']=field
 if pending:r['pendingSource']=pending
 return r
def view(id,name,columns,type='LIST',**kw):return dict(id=id,name=name,type=type,columns=columns,**kw)
def schema(fields,columns,filters=None,summary=None,views=None,relations=None,metrics=None,notice=None,constraints=None):
 keys={f['key'] for f in fields};w=dict(eyebrow='研发协作 / 配置应用',subtitle='连接客户需求、研发任务与交付，让每项投入有据可查。',views=views or [view('main','业务台账',columns)],relations=relations or [],metrics=metrics or [],summaryFields=summary or columns[:6],createLabel='新增记录')
 for key,val in [('statusField','status'),('priorityField','priority'),('ownerField','assignee'),('planStart','plan_start'),('planEnd','plan_end'),('actualStart','actual_start'),('actualEnd','actual_end')]:
  if val in keys:w[key]=val
 if notice:w['sourceNotice']=notice
 rules=[]
 if 'status' in keys:
  first=next(f for f in fields if f['key']=='status')['options'][0]
  rules.append(dict(id='initial_status',name='新建时设置初始状态',conditions=[dict(field='status',op='EMPTY')],effects=[dict(type='SET',field='status',value=first)]))
 if 'priority' in keys:rules.append(dict(id='initial_priority',conditions=[dict(field='priority',op='EMPTY')],effects=[dict(type='SET',field='priority',value='正常项目')]))
 checks=list(constraints or [])
 for start,end in [('plan_start','plan_end'),('actual_start','actual_end')]:
  if start in keys and end in keys:checks.append(dict(type='DATE_ORDER',start=start,end=end,message='结束日期不能早于开始日期'))
 return dict(titleField='title',columns=3,fields=fields,view={'columns':[dict(field=k,width=170) for k in columns],'filters':filters or [],'sort':'updated_at','direction':'DESC'},workspace=w,presentation={'density':'comfortable','columns':3,'mobileColumns':1,'rules':rules},constraints=checks)
def model(id,name,fields,columns,read=all_roles,write=members,**kw):
 item=dict(id=id,name=name,description='通过平台建模、流程、权限和门户配置搭建；正式空台账，不含原型演示数据。',schema=schema(fields,columns,**kw),readRoles=read,writeRoles=write);models.append(item);return item
def title(label):return field('title',label,required=True,width=3)
def action(id,name,model,patch,from_states=None,to=None,roles=members,extra=None):
 d=dict(type='SET_FIELDS',placement='DETAIL',fields=patch,confirm='确认'+name+'？')
 if from_states:d.update(conditions=[dict(field='status',op='EQ',value=x) for x in from_states],match='ANY')
 if extra:d.update(extra)
 actions.append(dict(id=id,name=name,modelId=model,modelVersion=1,definition=d,roles=roles))
def transition(field,initial,edges):return dict(type='TRANSITION',field=field,initial=initial,message='状态变更不符合配置路线或没有对应操作权限',rules=[dict(**{'from':a},to=b,permission='action:'+c+':execute') for a,b,c in edges])
def match(reference,source,target):return dict(type='REFERENCE_MATCH',reference=reference,source=source,target=target,message='所选任务与项目不一致，请重新选择')

project=model('rd_project','研发项目',[title('研发项目名称'),ref('customer','关联 CRM 客户','customers','CRM'),ref('request','立项申请','rd_request'),person('applicant','立项业务员'),person('manager','研发负责人'),field('priority','项目优先级','select',True,['正常项目','加急插单']),field('status','项目总状态','select',True,PROJECT_STATES),field('power','方案功率 / 规格'),field('protocol','协议与方案平台'),*dates(),field('estimated_hours','预计总工时','number'),field('requirements','技术要求 / 验收标准','textarea',True,width=3),field('notes','风险与备注','textarea',width=3)],['customer','status','priority','manager','plan_end'],write=managers,filters=['status','priority'],summary=['customer','manager','applicant','priority','plan_start','plan_end'],views=[view('main','研发项目总览',['customer','status','priority','manager','plan_end']),view('global','全局项目管理',['customer','status','manager','plan_end'],'ANALYSIS')],relations=[relation('tasks','研发子任务','rd_task',['task_type','status','assignee','plan_end','estimated_hours']),relation('hours','项目工时','rd_hours',['person','work_date','hours','status'],create=False),relation('deliveries','交付资料','rd_delivery',['task','document','revision_note','submitted_by']),relation('changes','变更与整改','rd_change',['change_type','status','owner','due_date']),relation('sales','销售与回款来源','rd_revenue',['source_doc','amount_type','amount','currency','sync_state'],create=False),relation('costs','人工成本来源','rd_labor_cost',['person','period','allocated_cost','sync_state'],create=False)],metrics=[metric('tasks','子任务数','tasks'),metric('hours','确认工时','hours','SUM','hours','h'),metric('sales','金蝶销售金额','sales','SUM','amount','元','金蝶销售'),metric('salary','人工投入','costs','SUM','allocated_cost','元','人事工资及分摊口径')],notice='工时按任务登记并审核。飞书考勤仅作出勤依据；工资成本、金蝶销售和回款独立核对，未接入不展示估算金额。')
project['schema']['workspace']['metrics'][1]['filters']={'status':'已确认'}
project['schema']['workspace']['views'].insert(1,view('board','项目状态看板',['customer','manager','plan_end'],'BOARD',groupField='status'))
project['schema']['workspace']['metrics'].insert(1,{**metric('completed','已完成子任务','tasks'),'filters':{'status':'已完成'}})
project['schema']['workspace']['metrics'].insert(2,metric('planned','任务预计工时','tasks','SUM','estimated_hours','h'))

edges=[('待分配','待开始','rd_task_ready'),('待开始','进行中','rd_task_start'),('需返工','进行中','rd_task_start'),('进行中','待验收','rd_task_submit'),('待验收','已完成','rd_task_accept'),('待验收','需返工','rd_task_rework'),('进行中','暂停','rd_task_pause'),('暂停','进行中','rd_task_resume')]
task=model('rd_task','研发子任务',[title('任务名称'),ref('project','所属主项目','rd_project'),field('task_type','任务类型','select',True,TASK_TYPES),person('assignee','执行工程师',False),person('reviewer','验收负责人',False),field('status','任务状态','select',True,TASK_STATES),field('priority','优先级','select',True,['正常项目','加急插单']),*dates(),field('estimated_hours','预计工时','number'),field('acceptance','任务要求 / 验收标准','textarea',True,width=3),ref('document','最新交付文档','documents','DOCUMENT',False),field('delivery_note','交付说明','textarea',width=3),field('rework_reason','返工原因','textarea',width=3),field('risk','风险与阻塞','textarea',width=3)],['project','task_type','status','assignee','plan_end','estimated_hours'],filters=['status','task_type','priority'],views=[view('main','研发任务台账',['project','task_type','status','assignee','plan_end']),view('mine','我的研发任务',['project','task_type','status','plan_end'],userField='assignee'),view('board','任务看板',['project','assignee','plan_end','estimated_hours'],'BOARD',groupField='status'),view('schedule','研发排期',['project','assignee','plan_start','plan_end'],'SCHEDULE')],summary=['project','assignee','reviewer','task_type','plan_start','plan_end'],relations=[relation('hours','工时记录','rd_hours',['person','work_date','hours','status'],'task'),relation('deliveries','交付版本','rd_delivery',['document','revision_note','submitted_by'],'task'),relation('changes','任务问题','rd_change',['change_type','status','owner'],'task')],metrics=[metric('hours','已确认工时','hours','SUM','hours','h'),metric('deliveries','交付版本','deliveries')],constraints=[transition('status','待分配',edges),dict(type='RANGE',field='estimated_hours',min=0,max=100000,message='预计工时应在 0–100000 小时之间')])
task['createRoles']=managers
task['schema']['workspace']['metrics'][0]['filters']={'status':'已确认'}
for state in ['待开始','进行中','待验收','已完成']:
 effects=[dict(type='REQUIRED',field='assignee')]
 if state in ['进行中','待验收','已完成']:effects.append(dict(type='REQUIRED',field='actual_start'))
 if state in ['待验收','已完成']:effects.extend([dict(type='REQUIRED',field='document'),dict(type='REQUIRED',field='delivery_note'),dict(type='REQUIRED',field='actual_end')])
 task['schema']['presentation']['rules'].append(dict(id='required_'+str(len(effects))+state.encode().hex()[:10],conditions=[dict(field='status',op='EQ',value=state)],effects=effects))
task['schema']['presentation']['rules'].append(dict(id='rework_reason',conditions=[dict(field='status',op='EQ',value='需返工')],effects=[dict(type='REQUIRED',field='rework_reason')]))

request=model('rd_request','研发项目立项申请',[title('申请项目名称'),ref('customer','关联 CRM 客户','customers','CRM'),field('priority','项目类型','select',True,['正常项目','加急插单']),field('urgent_reason','加急原因与业务影响','textarea',width=3),person('manager','研发管理负责人'),field('power','功率规格 / 产品型号'),field('protocol','协议与方案平台'),field('plan_start','期望开始','date'),field('plan_end','期望完成','date'),field('requirements','需求与总体验收标准','textarea',True,width=3),field('selected_tasks','本项目选定的研发任务','subtable',True,width=3,config={'fields':[field('name','子任务名称',required=True),field('task_type','任务类型','select',True,TASK_TYPES),person('assignee','执行工程师',False),person('reviewer','验收负责人',False),field('plan_start','预计开始','date'),field('plan_end','预计结束','date'),field('estimated_hours','预计工时','number'),field('acceptance','任务验收要求','textarea',True)]}),field('estimated_hours','预计总工时','number',calculation={'op':'SUM','table':'selected_tasks','field':'estimated_hours','scale':2}),field('attachments','需求附件','attachment',width=3)],['customer','priority','manager','plan_end'],write=['ADMIN','RD_SALES','RD_MANAGER'],filters=['priority'],summary=['customer','manager','priority','plan_start','plan_end'],views=[view('main','研发立项申请',['customer','priority','manager','plan_end'])],notice='仅添加本项目需要的任务，不要求七类全部执行。保存后在「审批与操作」发起立项；研发管理人员可在审批中调整任务、人员和排期。')
request['schema']['presentation']['rules'].append(dict(id='urgent_reason',conditions=[dict(field='priority',op='EQ',value='加急插单')],effects=[dict(type='REQUIRED',field='urgent_reason')]))

hours=model('rd_hours','研发工时',[title('工作内容摘要'),ref('project','所属项目','rd_project'),ref('task','所属任务','rd_task'),person('person','工时人员'),field('work_date','工作日期','date',True),field('hours','投入小时','number',True),field('work_note','完成工作与产出','textarea',True,width=3),field('status','确认状态','select',True,['待确认','已确认','已退回']),field('review_note','确认 / 退回说明','textarea',width=3),field('attendance_ref','飞书考勤来源编号')],['project','task','person','work_date','hours','status'],filters=['status'],summary=['project','task','person','work_date','hours'],views=[view('main','研发工时记录',['project','task','person','work_date','hours','status']),view('mine','我的工时',['project','task','work_date','hours','status'],userField='person')],constraints=[dict(type='RANGE',field='hours',min=.01,max=24,message='单条工时须大于 0 且不超过 24 小时'),match('task','project','project'),transition('status','待确认',[('待确认','已确认','rd_hours_confirm'),('待确认','已退回','rd_hours_return'),('已退回','待确认','rd_hours_resubmit')])],notice='这是项目投入工时，不等于飞书出勤时长。工资和人工成本需后续人事模块按经确认的分摊口径核算。')
hours['schema']['presentation']['rules'].append(dict(id='confirmed_lock',conditions=[dict(field='status',op='EQ',value='已确认')],effects=[dict(type='READ',field=k) for k in ['project','task','person','work_date','hours','work_note']]))
delivery=model('rd_delivery','研发交付资料',[title('交付名称'),ref('project','所属项目','rd_project'),ref('task','所属任务','rd_task'),ref('document','文档与固定版本','documents','DOCUMENT'),field('revision_note','版本说明 / 变更要点','textarea',True,width=3),person('submitted_by','提交人'),field('delivered_on','交付日期','date',True),field('attachments','补充附件','attachment',width=3)],['project','task','document','submitted_by','delivered_on'],constraints=[match('task','project','project')],views=[view('main','研发交付资料',['project','task','document','submitted_by','delivered_on'])],notice='关联文档保留所选版本；后续在线编辑形成新版本时不会替换已提交交付的证据。')
change=model('rd_change','研发变更与整改',[title('问题 / 变更主题'),ref('project','所属项目','rd_project'),ref('task','关联任务','rd_task',required=False),field('change_type','类型','select',True,['需求变更','技术风险','质量整改','资源冲突','加急调整']),person('owner','处理负责人'),field('status','处理状态','select',True,['待处理','处理中','待复核','已关闭']),field('due_date','处理期限','date'),field('description','问题及影响','textarea',True,width=3),field('resolution','处理方案与结果','textarea',width=3),field('attachments','证据附件','attachment',width=3)],['project','task','change_type','status','owner','due_date'],filters=['status','change_type'],constraints=[match('task','project','project')],views=[view('main','变更与整改',['project','change_type','status','owner','due_date'])])

for id,name,source,extra in [
 ('rd_attendance','出勤核对来源','飞书考勤',[person('person','员工'),field('work_date','考勤日期','date',True),field('attendance_hours','出勤小时','number'),field('exception','异常说明','textarea')]),
 ('rd_labor_cost','人工成本归集来源','人事工资',[person('person','员工'),field('payroll_ref','工资核算批次'),field('confirmed_hours','已确认项目工时','number'),field('allocated_cost','项目人工成本','money'),field('allocation_basis','分摊口径与依据','textarea',True)]),
 ('rd_revenue','项目销售与回款来源','金蝶',[ref('customer','CRM 客户','customers','CRM'),field('amount_type','金额类型','select',True,['销售收入','回款','销售成本','费用']),field('amount','原币金额','money'),field('order_ref','订单 / 物料归属'),field('attribution','项目收入归属依据','textarea',True)])]:
 fields=[title('来源记录名称'),ref('project','关联项目','rd_project',required=id!='rd_attendance'),field('source_system','来源系统','select',True,[source]),field('source_doc','源单据编号',required=True),field('source_line','源行编号',required=True),field('source_revision','源修订号',required=True),field('period','所属期间（YYYY-MM）',required=True),*extra,field('currency','币种','select',True,['CNY','USD','EUR','HKD']),field('tax_basis','税口径','select',True,['不适用','含税','不含税']),field('sync_state','核对状态','select',True,['待接入','待核对','已核对','需更正']),field('correction_ref','更正关联编号'),field('checked_by','核对人','person'),field('note','核对备注','textarea',width=3)]
 cols=['source_system','source_doc','period','sync_state']
 model(id,name,fields,cols,read=finance,write=['ADMIN','RD_FINANCE'],filters=['sync_state'],views=[view('main',name,cols)],notice=source+'尚未接入。当前仅建立来源结构，禁止以手填值或演示数冒充真实同步结果；源单行与修订去重、身份映射及对账须在实际连接时验收。')

# Node hooks and ledger buttons are ordinary versioned platform actions.
source=lambda key:{'source':key}
row=lambda key:{'row':key}
value=lambda v:{'value':v}
actions.append(dict(id='rd_create_project',name='立项通过 · 创建主项目与选定任务',modelId='rd_request',modelVersion=1,roles=managers,definition=dict(type='CREATE_BUNDLE',placement='HOOK',steps=[dict(id='project',targetModel='rd_project',targetVersion=1,fields={**{k:source(k) for k in ['title','customer','manager','priority','power','protocol','plan_start','plan_end','estimated_hours','requirements']},'request':{'context':'RECORD'},'applicant':{'context':'OWNER'},'status':value('立项完成')}),dict(id='tasks',targetModel='rd_task',targetVersion=1,rows='selected_tasks',fields={**{k:row(k) for k in ['task_type','assignee','reviewer','plan_start','plan_end','estimated_hours','acceptance']},'title':row('name'),'project':{'step':'project'},'priority':source('priority'),'status':value('待分配')})])))
for id,name,states,patch,roles in [
 ('rd_task_ready','确认分配',['待分配'],{'status':value('待开始')},managers),
 ('rd_task_start','开始任务',['待开始','需返工'],{'status':value('进行中'),'actual_start':{'context':'TODAY','ifEmpty':True}},members),
 ('rd_task_submit','提交验收',['进行中'],{'status':value('待验收'),'actual_end':{'context':'TODAY'}},members),
 ('rd_task_accept','验收通过',['待验收'],{'status':value('已完成')},managers),
 ('rd_task_rework','退回返工',['待验收'],{'status':value('需返工')},managers),
 ('rd_task_pause','暂停任务',['进行中'],{'status':value('暂停')},managers),
 ('rd_task_resume','恢复任务',['暂停'],{'status':value('进行中')},managers)]:action(id,name,'rd_task',patch,states,roles=roles)
for id,name,states,status,roles in [('rd_hours_confirm','确认工时',['待确认'],'已确认',managers),('rd_hours_return','退回工时',['待确认'],'已退回',managers),('rd_hours_resubmit','重新提交工时',['已退回'],'待确认',members)]:action(id,name,'rd_hours',{'status':value(status)},states,roles=roles)
for i,(before,after) in enumerate(zip(PROJECT_STATES[:4],PROJECT_STATES[1:5])):action('rd_stage_'+str(i),'推进至'+after,'rd_project',{'status':value(after)},[before],roles=managers)
action('rd_project_reject','项目验收未通过','rd_project',{'status':value('验收未通过')},['客户确认阶段','发货'],roles=managers)
action('rd_project_retry','返工后重新进入 DI','rd_project',{'status':value('DI阶段')},['验收未通过'],roles=managers)

fields={f['key']:'READ' for f in request['schema']['fields']}
def node(id,name,approver,permissions,hook=None):
 n=dict(id=id,name=name,approver=approver,condition=None,fields=permissions,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],approvalMode='ANY')
 if hook:n['hooks']={'after':[dict(id=hook,version=1)]}
 return n
approver={'type':'FORM_PERSON','field':'manager'}
review={**fields,**{k:'EDIT' for k in ['selected_tasks','plan_start','plan_end','estimated_hours','requirements','priority','urgent_reason']}}
flow=dict(id='rd_initiation',name='研发项目立项审批',definition=dict(modelId='rd_request',modelVersion=1,nodes=[node('nreview','研发评估、任务确认与分配',approver,review,'rd_create_project')],application=node('napplication','业务员立项申请',{'type':'APPLICANT'},{k:'EDIT' for k in fields}),archive=node('narchive','立项归档',{'type':'APPLICANT'},fields),beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS']))

# A new immutable hours schema strengthens attribution, retaining V1 action history.
hours['schema']['constraints'].append(dict(type='ACTOR_MATCH',field='person',overridePermission='action:rd_hours_confirm_v2:execute',message='只能登记本人工时；代填需要工时确认权限'))
for c in hours['schema']['constraints']:
 if c['type']=='TRANSITION':
  for e in c['rules']:e['permission']=e['permission'].replace(':execute','_v2:execute')
for a in actions:
 if a['modelId']=='rd_hours':a['id']+='_v2';a['modelVersion']=2
# Marketing handoff is still generic configuration. Keep existing released forms intact.
request['schema']['fields'].insert(1,ref('demand','客户需求来源','mk_demand',required=False))
request['schema']['workspace'].update(entryReference='demand',entryMappings={k:k for k in ['title','customer','manager','priority','power','protocol','plan_start','plan_end','requirements','attachments']})
request['schema']['workspace'].setdefault('relations',[]).append(dict(id='projects',title='已生成研发项目',model='rd_project',field='request',columns=['title','status','manager','plan_end'],create=False))
request['schema']['constraints'].append(dict(type='REFERENCE_FIELDS',reference='demand',mappings={'customer':'customer'},message='研发立项客户须与客户需求一致。'))
flow['definition']['modelVersion']=2
for n in [flow['definition']['application'],flow['definition']['archive'],*flow['definition']['nodes']]:
 n['fields']['demand']='EDIT' if n['id']=='napplication' else 'READ'
 for hooks in n.get('hooks',{}).values():
  for h in hooks:
   if h['id']=='rd_create_project':h['id']='rd_create_project_mk'
for a in actions:
 if a['id']=='rd_create_project':a['id']='rd_create_project_mk';a['modelVersion']=2
manifest=dict(version=2,application='芯华超研发管理',roles=ROLES,models=models,actions=actions,flows=[flow],integrationStatus={'Feishu':'DISCONNECTED','Kingdee':'DISCONNECTED','HRPayroll':'PENDING_MODULE'},taskTypes=TASK_TYPES,projectStates=PROJECT_STATES)
if __name__=='__main__':
 out=Path(__file__).with_name('manifest.json');out.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8');print(f'Generated {len(models)} model definitions, {len(actions)} actions, {len(manifest["flows"])} workflow; no business records.')
