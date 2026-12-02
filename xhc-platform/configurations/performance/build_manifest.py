"""Configurable performance application. No business-specific runtime code or company policy claims."""
import json
from copy import deepcopy
from pathlib import Path

ROLES={'PM_OPERATOR':'绩效管理经办','PM_MANAGER':'绩效直属主管','PM_REVIEW':'绩效复核校准','PM_COMMITTEE':'绩效发布与申诉委员会','PM_EXECUTIVE':'绩效经营查看'}
HR=['ADMIN','PM_OPERATOR','PM_REVIEW']; MAN=['ADMIN','PM_MANAGER']; REV=['ADMIN','PM_REVIEW']; COM=['ADMIN','PM_COMMITTEE']; LEAD=['ADMIN','PM_EXECUTIVE','PEOPLE_EXECUTIVE']; ALL=list(dict.fromkeys(['ADMIN','EMPLOYEE',*ROLES,'HR_OPERATOR','HR_REVIEW','PAYROLL_OPERATOR','PAYROLL_REVIEW','PEOPLE_EXECUTIVE']))
models=[];flows=[];actions=[]
def f(k,l,t='text',required=False,options=None,width=1,**extra):return dict(key=k,label=l,type=t,required=required,width=width,options=options or [],**extra)
def ref(k,l,target,required=True):return f(k,l,'reference',required,config={'source':'MODEL','target':target})
def person(k='person',l='考核员工'):return f(k,l,'person',True)
def text(k,l,required=True):return f(k,l,'textarea',required,width=3)
def num(k,l,required=False):return f(k,l,'number',required)
def table(k,l,fs):return f(k,l,'subtable',True,width=3,config={'fields':deepcopy(fs)})
def calc(k,l,expression):return f(k,l,'number',calculation={'op':'EXPRESSION','expression':expression,'scale':2})
def sumf(k,l,t,col):return f(k,l,'number',calculation={'op':'SUM','table':t,'field':col,'scale':2})
def unique(*ks):return dict(type='UNIQUE',id='_'.join(ks),fields=list(ks),message='相同考核对象 / 来源记录不能重复办理')
def rng(k,a,b):return dict(type='RANGE',field=k,min=a,max=b,message=f'{k} 必须在 {a}–{b} 之间')
def match(rows,basis,cols):return dict(type='TABLE_MATCH',rows=rows,targetRows=basis,field='code',mappings={k:k for k in cols},message='目标必须逐项完整填写；不得新增、删除、重复或更改已确认的目标和权重')
def locked(value):return dict(type='IMMUTABLE_AFTER',field='status',values=[value],**{'except':[]},message='已生效记录不可改写；请建立新方案或走更正流程')
def actor(k='person'):return dict(type='ACTOR_MATCH',field=k,overridePermission='action:pm_delegate:execute',message='只能为本人填报；HR 代办须有明确授权')
def cond(k,source=None,value=None,op='EQ'):return dict(field=k,op=op,**({'source':source} if source else {'value':value}))
def mp(k,source=None,op='VALUE'):return dict(target=k,op=op,**({'field':source or k} if op=='VALUE' else {}))
def query(id,mid,cs,maps,**kw):return dict(id=id,name=kw.pop('name',id),modelId=mid,version=1,mode=kw.pop('mode','ONE'),empty=kw.pop('empty','ERROR'),requireAll=False,conditions=cs,mappings=maps,**kw)
def src(item,*qs):item['schema']['recordSources']=list(qs)
def approved(id,mid,reference,keys):return query('approved_source',mid,[cond('$id',reference),cond('$approval',value='APPROVED')],[mp(k,s) for k,s in keys],name='读取已批准的'+id)
def model(mid,name,fs,cols,section,read,write,checks=None,notice='',personal=False):
 fields=[f('title','名称',required=True,width=3),*fs]
 schema=dict(titleField='title',columns=3,fields=fields,view=dict(columns=[dict(field=k,width=170) for k in cols],filters=[k for k in ['status','period','department','person','grade','kind'] if any(x['key']==k for x in fields)],sort='updated_at',direction='DESC',detailLinks=['title'],mobile={'fields':cols[:4],'showApproval':True,'showNumber':True,'showUpdatedAt':True,'showActions':True}),presentation=dict(density='comfortable',columns=3,rules=[],horizontalPadding=24,mobileHorizontalPadding=12),constraints=checks or [],workspace=dict(eyebrow='人事管理 / 绩效管理',subtitle=notice or '目标有共识，过程有依据，结果可追溯',summaryFields=cols[:6],views=[dict(id='main',name='全部记录',type='LIST',columns=cols)],relations=[],metrics=[dict(id='count',label='当前范围',source='SELF',op='COUNT',unit='条',icon='chart',tone='blue')],createLabel='新建'+name,sourceNotice=notice,appearance={'icon':'chart','accent':'blue','density':'comfortable','metricRows':1,'mobileMetricRows':1}))
 if personal:schema['workspace']['views'].append(dict(id='mine',name='我的记录',type='LIST',columns=cols,userField='person'))
 if any(x['key']=='status' for x in fields):schema['workspace']['statusField']='status'
 item=dict(id=mid,name=name,section=section,schema=schema,description='绩效管理 · 后台菜单、建模、流程、权限、门户配置。通用制度示例可调整。',readRoles=list(dict.fromkeys(read)),writeRoles=list(dict.fromkeys(write)),createRoles=list(dict.fromkeys(write)),personal=personal)
 models.append(item);return item
def add_action(mid,aid,name,d,roles):actions.append(dict(id=aid,name=name,modelId=mid,modelVersion=1,definition=d,roles=roles))
S=lambda k:{'source':k}
V=lambda v:{'value':v}
def draft_action(item,target,aid,name,mapping,roles):add_action(item['id'],aid,name,dict(type='CREATE_BUNDLE',placement='DETAIL',confirm='将创建关联草稿，填写完整后提交审批；重复办理会被校验拦截。',steps=[dict(id='draft',targetModel=target,targetVersion=1,draft=True,fields=mapping)]),roles)
def flow(item,name,nodes,hook=None,start=None):
 ns=[]
 for i,(title,approver,edit) in enumerate(nodes):
  n=dict(id='nstep'+str(i+1),name=title,approver=approver,approverPolicy={'self':'ALLOW' if approver.get('type')=='FORM_PERSON' and approver.get('field')=='person' else 'EXCLUDE'},condition=None,fields={x['key']:('EDIT' if x['key'] in edit else 'READ') for x in item['schema']['fields']},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],approvalMode='ANY',opinion=dict(required='ALL',hideHistory=False,visibleNodes=[],hidePeer=False,placeholder='请记录评价事实、复核依据或处理意见',phrases=['目标与权重已达成共识','证据已核实，同意本次评价','请补充事实依据后重新提交']))
  ns.append(n)
 if hook:ns[-1]['hooks']={'after':[dict(id=hook,version=1)]}
 fid=item['id']+'_approval';item['schema']['workspace']['workflowId']=fid
 flows.append(dict(id=fid,name=name,definition=dict(modelId=item['id'],modelVersion=1,nodes=ns,beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS']),startRoles=start or item['createRoles']))
ROLE=lambda r:{'type':'ROLE','id':r,'includeDescendants':False}
PERSON=lambda k:{'type':'FORM_PERSON','field':k}

indicator=model('pm_indicator','指标库',[f('code','指标编码',required=True),f('kind','指标维度','select',True,['业绩成果','质量交付','效率成本','客户服务','协作能力','学习成长']),f('department','适用部门','department'),f('method','指标方法','select',True,['KPI 定量','MBO 目标','OKR 关键结果','行为评价']),f('unit','计量单位'),text('definition','口径与统计范围'),text('scoring','评分标准与证据要求'),f('source','数据依据','select',True,['业务台账核对','项目交付记录','客户反馈','人工评价','外部系统待接入']),f('status','状态','select',True,['草稿','启用','停用'])],['title','code','kind','method','source','status'],'制度与指标',ALL,HR,checks=[unique('code')],notice='指标可复用于不同岗位。数据需核对到业务记录；未连接的系统不能作为已自动取数。')
scheme=model('pm_scheme','考核方案',[f('code','方案编码',required=True),f('method','考核方式','select',True,['KPI + 目标管理','OKR + 复盘','综合评价']),text('audience','适用岗位与范围'),text('rules','计分、校准与分布原则'),text('bonus_policy','绩效奖金规则'),num('self_weight','自评参考权重'),num('manager_weight','主管计分权重',True),f('status','方案状态','select',True,['草稿','已生效'])],['title','code','method','status'],'制度与指标',ALL,HR,checks=[unique('code'),rng('manager_weight',0,100),rng('self_weight',0,100),locked('已生效')],notice='默认采用主管逐项加权评分，自评及同事反馈作为证据。权重和奖金规则是待公司确认的通用样例，改变计分方式需同步调整后台公式。')
grade=model('pm_grade','等级与系数',[ref('scheme','所属方案','pm_scheme'),f('grade','绩效等级',required=True),num('minimum','最低分（含）',True),num('maximum','最高分（含）',True),num('coefficient','绩效系数',True),text('meaning','等级定义'),f('status','状态','select',True,['草稿','已生效'])],['title','scheme','grade','minimum','maximum','coefficient','status'],'制度与指标',ALL,HR,checks=[unique('scheme','grade'),rng('minimum',0,100),rng('maximum',0,100),rng('coefficient',0,3),dict(type='FIELD_COMPARE',left='minimum',right='maximum',op='LE',message='最低分不得超过最高分'),locked('已生效')],notice='等级为分数闭区间。单据在服务端验证所属方案及区间；选择错误等级无法提交。')
cycle=model('pm_cycle','考核周期',[ref('scheme','考核方案','pm_scheme'),f('period','周期编码',required=True),f('kind','周期类型','select',True,['月度','季度','年度','项目专项','试用期']),f('start','考核开始','date',True),f('end','考核结束','date',True),f('goal_due','目标确认截止','date',True),f('self_due','自评截止','date',True),f('review_due','评价截止','date',True),f('appeal_due','申诉截止','date',True),text('scope','考核范围与排除说明'),f('status','周期状态','select',True,['目标制定','过程跟进','评价中','结果确认','已关闭'])],['title','period','kind','start','end','status'],'考核组织',ALL,HR,checks=[unique('period','scheme'),dict(type='DATE_ORDER',start='start',end='end',message='考核结束不得早于开始'),dict(type='DATE_ORDER',start='self_due',end='review_due',message='主管评价截止不得早于自评截止')],notice='周期统一组织；里程碑日期用于进度核对，特殊延期请在周期说明及审批意见中留痕。')

objective=[f('code','目标编码',required=True),ref('indicator','参考指标','pm_indicator',False),f('objective','目标与验收标准',required=True),num('weight','权重 %',True),f('target','目标值 / 交付物',required=True),f('due','目标截止','date',True)]
objective_keys=[x['key'] for x in objective]
base=[person(),person('manager','直属评价人'),f('department','考核部门','department',True),ref('cycle','考核周期','pm_cycle'),ref('scheme','考核方案','pm_scheme'),f('period','周期编码',required=True)]
goal=model('pm_goal','目标责任书',[*base,table('items','绩效目标与权重',objective),sumf('weight_total','权重合计 %','items','weight'),text('alignment','目标承诺与资源支持'),f('attachments','依据附件','attachment',width=3)],['title','person','department','period','manager','weight_total'],'目标与过程',ALL,ALL,checks=[unique('person','cycle'),actor(),rng('weight_total',100,100),match('items','items',objective_keys)],personal=True,notice='员工制定、主管确认、员工签署。批准后目标冻结；变化通过新责任书或受控退回重议，不覆盖已评分依据。')
src(goal,query('cycle','pm_cycle',[cond('$id','cycle'),cond('status',value='目标制定')],[mp('scheme'),mp('period')],name='读取处于目标制定阶段的周期'))
flow(goal,'绩效目标确认',[('直属主管确认目标',PERSON('manager'),[]),('员工签署目标',PERSON('person'),[])])
goal['schema']['presentation']['rules'] += [dict(id='weight_min',conditions=[dict(field='items.weight',op='LE',value=0)],effects=[dict(type='VALIDATE',field='items.weight',message='单项权重必须大于零')])]
progress=model('pm_progress','过程跟进与辅导',[ref('goal','目标责任书','pm_goal'),*deepcopy(base[:3]),f('period','周期编码',required=True),f('happened','跟进日期','date',True),f('kind','跟进类型','select',True,['进度更新','阶段复盘','绩效辅导','风险预警','资源支持']),num('completion','完成比例 %',True),text('progress','进展事实与业务记录'),text('risk','风险与待解决问题',False),text('next_step','下一步行动'),f('attachments','证据附件','attachment',width=3)],['title','person','period','happened','kind','completion'],'目标与过程',ALL,ALL,checks=[actor(),rng('completion',0,100)],personal=True)
src(progress,approved('目标','pm_goal','goal',[(k,k) for k in ['person','manager','department','period']]))
feedback=model('pm_feedback','协作反馈',[ref('goal','关联目标','pm_goal'),person(),person('reviewer','反馈人'),f('happened','反馈日期','date',True),f('kind','反馈维度','select',True,['跨部门协作','专业贡献','客户服务','执行担当','改进建议']),text('facts','事实与案例'),text('suggestion','建议',False)],['title','person','reviewer','kind','happened'],'目标与过程',ALL,ALL,checks=[actor('reviewer')],personal=True,notice='实名、多来源反馈。用于评价参考，不冒充匿名 360 调研。')
src(feedback,approved('目标','pm_goal','goal',[('person','person')]))

self_cols=objective+[num('self_score','自评得分',True),f('evidence','完成情况与依据',required=True),calc('weighted','自评加权分','weight * self_score / 100')]
selfm=model('pm_self','员工自评',[ref('goal','目标责任书','pm_goal'),*deepcopy(base),table('basis','已确认目标',objective),table('scores','逐项目标自评',self_cols),sumf('total','自评参考总分','scores','weighted'),text('summary','业绩总结与差距'),text('support','需要的支持',False),f('attachments','成果证据','attachment',width=3)],['title','person','department','period','manager','total'],'评价与校准',ALL,ALL,checks=[unique('goal'),actor(),match('scores','basis',objective_keys),rng('total',0,100)],personal=True,notice='从目标责任书的“开始自评”生成草稿。逐项填写实际成果，目标和权重自动核对。自评分不直接决定薪资。')
src(selfm,approved('目标','pm_goal','goal',[(k,k) for k in ['person','manager','department','cycle','scheme','period']]+[('basis','items')]))
flow(selfm,'员工自评与证据核实',[('直属主管核实证据',PERSON('manager'),[])])
draft_action(goal,'pm_self','pm_start_self','开始自评',{'title':S('title'),'goal':{'context':'RECORD'},'scores':S('items')},ALL)

review_cols=objective+[num('score','主管评分',True),f('reason','评分事实依据',required=True),calc('weighted','加权得分','weight * score / 100')]
review=model('pm_review','主管评价',[ref('self_review','员工自评','pm_self'),ref('goal','目标责任书','pm_goal'),*deepcopy(base),table('basis','已确认目标',objective),table('self_scores','员工自评明细',self_cols),table('scores','主管逐项评分',review_cols),sumf('total','主管加权总分','scores','weighted'),text('strengths','主要贡献与优势'),text('gaps','差距与改进建议'),f('attachments','评价证据','attachment',width=3)],['title','person','department','period','manager','total'],'评价与校准',MAN+HR+COM+LEAD,MAN+REV,checks=[unique('self_review'),actor('manager'),match('scores','basis',objective_keys),rng('total',0,100)],notice='只有该员工指定主管可填报；员工在正式结果发布前看不到主管评价草稿。HR 复核事实和评分一致性。')
src(review,approved('自评','pm_self','self_review',[(k,k) for k in ['goal','person','manager','department','cycle','scheme','period','basis']]+[('self_scores','scores')]))
flow(review,'主管评分复核',[('HR 核实评分依据',ROLE('PM_REVIEW'),[])])
draft_action(selfm,'pm_review','pm_start_review','发起主管评价',{'title':S('title'),'self_review':{'context':'RECORD'},'scores':S('basis')},MAN+REV)

def scoring(fs):
 return [*fs,ref('grade_rule','等级标准','pm_grade'),f('grade','确认等级',required=True),num('minimum','等级最低分'),num('maximum','等级最高分'),num('coefficient','绩效系数')]
def grade_source(item):
 item['schema'].setdefault('recordSources',[]).append(query('grade','pm_grade',[cond('$id','grade_rule'),cond('scheme','scheme'),cond('status',value='已生效')],[mp(k) for k in ['grade','minimum','maximum','coefficient']],name='所选方案的已生效等级'))
 item['schema']['constraints'] += [dict(type='FIELD_COMPARE',left='final_score',right='minimum',op='GE',message='确认分数低于所选等级区间'),dict(type='FIELD_COMPARE',left='final_score',right='maximum',op='LE',message='确认分数超过所选等级区间')]
calibration=model('pm_calibration','绩效校准发布',scoring([ref('review','主管评价','pm_review'),ref('goal','目标责任书','pm_goal'),*deepcopy(base),num('manager_score','主管评分'),num('adjustment','校准分值（可正负）',True),calc('final_score','确认得分','manager_score + adjustment'),text('reason','校准依据与会议结论'),text('strengths','主要贡献'),text('development','发展建议'),f('release_on','结果发布日期','date',True)]),['title','person','department','period','manager_score','final_score','grade'],'评价与校准',HR+COM+LEAD,REV,checks=[unique('review'),rng('adjustment',-100,100),rng('final_score',0,100)],notice='复核人发起，绩效委员会批准后生成个人正式结果。任何加减分都需填写事实依据，不默认强制排名或强制分布。')
src(calibration,approved('主管评价','pm_review','review',[(k,k) for k in ['goal','person','manager','department','cycle','scheme','period','strengths']]+[('manager_score','total'),('development','gaps')]))
grade_source(calibration)
draft_action(review,'pm_calibration','pm_start_calibration','发起校准与发布',{'title':S('title'),'review':{'context':'RECORD'},'adjustment':V(0)},REV)
result_fields=[ref('calibration','校准发布依据','pm_calibration'),ref('goal','目标责任书','pm_goal'),*deepcopy(base),num('manager_score','主管评分'),num('adjustment','校准分值'),num('final_score','发布得分'),f('grade','发布等级',required=True),num('coefficient','绩效系数'),text('strengths','主要贡献'),text('development','发展建议'),text('reason','结果依据'),f('release_on','发布日期','date',True),f('status','发布状态','select',True,['已发布'])]
result=model('pm_result','绩效结果',[*result_fields],['title','person','department','period','final_score','grade','release_on'],'结果与发展',ALL,COM,checks=[unique('calibration'),unique('person','cycle'),locked('已发布'),dict(type='CREATION_ACTION',actions=['pm_publish_result'],hookOnly=True,message='正式结果只能由校准发布审批生成')],personal=True,notice='正式结果为不可变发布快照；员工只能查看本人。获批申诉另留更正裁决，奖金核对须采用更正结果，原发布依据保留。')
add_action('pm_calibration','pm_publish_result','批准并发布绩效结果',dict(type='CREATE_RECORD',placement='HOOK',targetModel='pm_result',targetVersion=1,fields={'title':S('title'),**{x['key']:S(x['key']) for x in result_fields if x['key'] not in ['calibration','status']},'calibration':{'context':'RECORD'},'status':V('已发布')}),COM)
flow(calibration,'绩效结果发布审批',[('绩效委员会批准发布',ROLE('PM_COMMITTEE'),[])],hook='pm_publish_result')

def from_result(item):src(item,query('result','pm_result',[cond('$id','result'),cond('status',value='已发布')],[mp(k) for k in ['person','manager','department','cycle','scheme','period']],name='读取正式发布结果'))
ack=model('pm_ack','结果确认与面谈',[ref('result','已发布结果','pm_result'),*deepcopy(base),f('interview_on','面谈日期','date',True),f('attitude','确认意见','select',True,['已知悉并认可','已知悉，另提申诉']),text('summary','面谈内容与员工意见'),text('plan','双方约定的行动')],['title','person','period','manager','interview_on','attitude'],'结果与发展',ALL,ALL,checks=[unique('result'),actor()],personal=True)
from_result(ack);flow(ack,'绩效面谈确认',[('主管确认面谈记录',PERSON('manager'),[])])
appeal=model('pm_appeal','绩效申诉',scoring([ref('result','原发布结果','pm_result'),*deepcopy(base),num('final_score','申请复核得分',True),text('reason','争议事项与客观依据'),f('attachments','申诉证据','attachment',width=3),text('resolution','委员会裁决依据',False)]),['title','person','department','period','final_score','grade'],'结果与发展',ALL,ALL,checks=[unique('result'),actor(),rng('final_score',0,100)],personal=True,notice='申诉获批才形成更正依据；拒绝表示维持原结果。复核与最终裁决分别留痕，原结果不被覆盖。已进入奖金办理的结果须先核对财务调整。')
from_result(appeal);grade_source(appeal)
flow(appeal,'绩效申诉复核',[('HR 核实争议事实',ROLE('PM_REVIEW'),['resolution']),('委员会独立裁决',ROLE('PM_COMMITTEE'),['resolution'])])

improvement=model('pm_improvement','绩效改进计划',[ref('result','绩效结果','pm_result'),*deepcopy(base),f('start','改进开始','date',True),f('end','计划验收','date',True),text('problem','待改进能力与事实'),table('actions','改进行动',[f('item','行动与验收标准',required=True),person('owner','行动负责人'),f('due','截止日期','date',True),f('support','支持资源')]),f('status','计划状态','select',True,['待启动','进行中','待验收','已完成','持续跟进']),text('outcome','验收结论',False)],['title','person','period','manager','end','status'],'结果与发展',ALL,MAN+HR,checks=[unique('result'),dict(type='DATE_ORDER',start='start',end='end',message='验收日期不得早于开始')],personal=True,notice='改善计划与原绩效结果关联，后续辅导留在过程记录中。完成需主管验收，不自动触发解聘或降薪。')
from_result(improvement);flow(improvement,'绩效改进计划确认',[('员工确认改进计划',PERSON('person'),[]),('主管确认支持与验收',PERSON('manager'),[])])
add_action('pm_improvement','pm_progress_update','登记改进进度',dict(type='SET_FIELDS',placement='DETAIL',fields={'status':V('进行中')},afterApprovalFields=['status'],confirm='将状态置为进行中，保留已批准的改进方案。'),MAN+HR)
add_action('pm_improvement','pm_finish','完成改进验收',dict(type='SET_FIELDS',placement='DETAIL',fields={'status':V('已完成')},afterApprovalFields=['status'],conditions=[dict(field='status',op='EQ',value='进行中')],confirm='请先在过程跟进中登记验收依据，再确认完成。'),MAN+HR)

reward=model('pm_reward','绩效奖金核对',[ref('result','发布结果','pm_result'),*deepcopy(base),f('has_appeal','采用申诉裁决','select',True,['否','是']),ref('appeal','已批准申诉','pm_appeal',False),num('original_score','原发布得分'),num('original_coefficient','原绩效系数'),num('corrected_score','申诉更正分数'),num('corrected_coefficient','申诉更正系数'),num('effective_score','本次采用得分'),num('effective_coefficient','本次采用系数'),f('apply_period','工资执行期间',required=True),f('group','工资组',required=True),f('base_amount','绩效奖金基数','money',True),calc('amount','应核绩效奖金','base_amount * effective_coefficient'),text('basis','基数来源及财务核对依据'),f('status','办理状态','select',True,['待核对','已核对'])],['title','person','period','apply_period','effective_score','amount','status'],'奖金衔接',HR+COM+LEAD+['PAYROLL_OPERATOR','PAYROLL_REVIEW'],HR+['PAYROLL_OPERATOR'],checks=[unique('result'),rng('base_amount',0,99999999),dict(type='FORMAT',field='apply_period',format='PERIOD',message='工资执行期间使用 YYYY-MM')],notice='奖金基数必须经财务核实。审批通过形成可追溯的工资调整来源，不直接改写已确认工资或执行银行付款。')
from_result(reward)
reward['schema']['recordSources'][0]['mappings'] += [mp('original_score','final_score'),mp('original_coefficient','coefficient')]
reward['schema']['recordSources'] += [query('appeal','pm_appeal',[cond('$id','appeal'),cond('result','result'),cond('$approval',value='APPROVED')],[mp('corrected_score','final_score'),mp('corrected_coefficient','coefficient')],when={'field':'has_appeal','value':'是'},name='已批准申诉裁决'),query('no_appeal','pm_appeal',[cond('result','result'),cond('$approval',value=['PENDING','APPROVED'],op='IN')],[],mode='ASSERT_EMPTY',when={'field':'has_appeal','value':'否'},name='待处理或生效申诉检查',message='存在进行中或已批准的申诉，须完成裁决并采用正确结果')]
reward['schema']['presentation']['rules'] += [dict(id='original',conditions=[dict(field='has_appeal',op='EQ',value='否')],effects=[dict(type='COPY',field='effective_score',source='original_score'),dict(type='COPY',field='effective_coefficient',source='original_coefficient')]),dict(id='corrected',conditions=[dict(field='has_appeal',op='EQ',value='是')],effects=[dict(type='COPY',field='effective_score',source='corrected_score'),dict(type='COPY',field='effective_coefficient',source='corrected_coefficient')])]
flow(reward,'绩效奖金财务复核',[('薪酬复核人核对来源与金额',ROLE('PAYROLL_REVIEW'),[])])

# Configuration-only cross-links and reusable constraints.
add_action('pm_cycle','pm_delegate','核对考核组织范围',dict(type='SET_FIELDS',placement='DETAIL',fields={'scope':S('scope')},confirm='确认已核对本期考核范围。'),HR)
for item,key in [(selfm,'self_score'),(review,'score')]:
 for op,bound in [('LT',0),('GT',100)]:item['schema']['presentation']['rules'].append(dict(id='score_'+op.lower(),conditions=[dict(field='scores.'+key,op=op,value=bound)],effects=[dict(type='VALIDATE',field='scores.'+key,message='每项目标评分必须在 0–100 分之间')]))
for parent,child,field,cols in [(goal,progress,'goal',['happened','kind','completion']),(goal,feedback,'goal',['reviewer','kind','happened']),(goal,selfm,'goal',['person','total']),(result,ack,'result',['interview_on','attitude']),(result,appeal,'result',['final_score','grade']),(result,improvement,'result',['status','end']),(result,reward,'result',['apply_period','amount'])]:parent['schema']['workspace']['relations'].append(dict(id=child['id'],title=child['name'],model=child['id'],field=field,columns=cols,create=False))
for item in [goal,selfm,review,calibration,result,progress,ack,appeal,improvement]:
 item['schema']['workspace']['ownerField']='person'
 if 'manager' in [f['key'] for f in item['schema']['fields']]:item['schema']['workspace']['views'].append(dict(id='team',name='我负责的考核',type='LIST',columns=[c['field'] for c in item['schema']['view']['columns']],userField='manager'))
for item,k,label in [(selfm,'total','自评平均分'),(review,'total','主管平均分'),(result,'final_score','发布平均分'),(reward,'amount','核对奖金')]:item['schema']['workspace']['metrics'].append(dict(id='score',label=label,source='SELF',op='SUM' if item==reward else 'AVG',field=k,unit='元' if item==reward else '分',icon='chart',tone='teal'))
template=model('pm_template','岗位目标模板',[f('job','适用岗位',required=True),table('items','参考目标与权重',objective),sumf('weight_total','权重合计 %','items','weight'),text('alignment','目标沟通与资源支持'),f('status','模板状态','select',True,['草稿','启用','停用'])],['title','job','weight_total','status'],'制度与指标',ALL,HR,checks=[rng('weight_total',100,100),match('items','items',objective_keys)],notice='选择模板后点击“创建我的目标”，再选择本期周期、主管和部门。参考目标必须按实际岗位沟通，不能把样例标准直接当正式考核制度。')
draft_action(template,'pm_goal','pm_from_template','创建我的目标',{'title':S('title'),'items':S('items'),'alignment':S('alignment'),'person':{'context':'ACTOR'}},ALL)
actions[-1]['definition']['conditions']=[dict(field='status',op='EQ',value='启用')]
for item in models:
 assert len(item['schema']['fields'])<=40,item['id']
 # Rows keep desktop spans on mobile. Symmetric page padding is configured independently.
 item['schema']['presentation'].pop('mobileColumns',None)
manifest=dict(version=1,application='完整绩效管理',roles=ROLES,models=models,actions=actions,flows=flows)
if __name__=='__main__':
 Path(__file__).with_name('manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
 print(f'{len(models)} models, {len(flows)} workflows, {len(actions)} actions')
