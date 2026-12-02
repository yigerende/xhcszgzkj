"""Reviewed incremental R&D configuration. No business-specific runtime code."""
from copy import deepcopy as cp

MANAGERS=['ADMIN','RD_MANAGER']
LEADERS=MANAGERS+['RD_EXECUTIVE']
MEMBERS=MANAGERS+['RD_MEMBER']
ALL=MEMBERS+['RD_SALES','RD_FINANCE','RD_EXECUTIVE']
STEPS=['选型立项','原理图','Layout','制样','首次调试','二次调试','技术资料报告']
WORK_TYPES=['从零到一','成熟项目']

def f(key,label,kind='text',required=False,options=None,**kw):
    return dict(key=key,label=label,type=kind,required=required,width=kw.pop('width',1),options=options or [],**kw)
def ref(key,label,target,source='MODEL',required=True):
    return f(key,label,'reference',required,config=dict(source=source,target=target))
def view(id,name,cols,**kw):return dict(id=id,name=name,type='LIST',columns=cols,**kw)
def metric(id,label,field=None,source='SELF',filters=None,unit='项'):
    return dict(id=id,label=label,source=source,op='SUM' if field else 'COUNT',unit=unit,**({'field':field} if field else {}),**({'filters':filters} if filters else {}))
def check(kind,message,**kw):return dict(type=kind,message=message,**kw)
def unique(id,keys):return check('UNIQUE','该业务组合已存在，请打开原记录处理。',id=id,fields=keys)
def lock(states):return check('IMMUTABLE_AFTER','已确认记录不可改写，请保留历史并按更正制度处理。',field='status',values=states)
def initial(state):return dict(id='initial_status',conditions=[dict(field='status',op='EMPTY')],effects=[dict(type='SET',field='status',value=state)])
def action(id,name,mid,mv,from_states,to,fields=None,roles=None):
    return dict(id=id,name=name,modelId=mid,modelVersion=mv,roles=roles or MANAGERS,definition=dict(type='SET_FIELDS',placement='DETAIL',match='ANY',confirm='确认'+name+'？',conditions=[dict(field='status',op='EQ',value=s) for s in from_states],fields={'status':{'value':to},**(fields or {})}))
def transition(edges):
    return check('TRANSITION','请使用有权限的业务按钮完成状态变更。',field='status',initial='待确认',actionOnly=True,rules=[{'from':a,'to':b,'permission':'action:'+c+':execute'} for a,b,c in edges])
def source(id,model,version,conditions,mappings,**kw):
    return dict(id=id,name=id,modelId=model,version=version,mode='ONE',empty='ERROR',conditions=conditions,mappings=[dict(target=t,field=s,op='VALUE') for t,s in mappings.items()],**kw)
def eq(field,source=None,value=None):return dict(field=field,op='EQ',**({'source':source} if source is not None else {'value':value}))
def relation(id,name,model,cols,field='project',create=True):return dict(id=id,title=name,model=model,field=field,columns=cols,create=create)
def appearance(icon):return dict(icon=icon,accent='blue',density='comfortable',showCounts=True,metricRows=1,mobileMetricRows=2,metricsVisible=True)
def add(s,*fields):
    known={x['key'] for x in s['fields']}
    s['fields'].extend(x for x in fields if x['key'] not in known)
def new(mid,name,fields,cols,icon,read=ALL,write=MANAGERS):
    return dict(id=mid,name=name,description='电源方案代理商研发管理；通用后台配置，保留版本与审计。',readRoles=read,writeRoles=write,schema=dict(titleField='title',columns=3,fields=[f('title',name+'名称',required=True,width=3),*fields],view=dict(columns=[dict(field=k,width=170) for k in cols],filters=['status'],sort='updated_at',direction='DESC'),presentation=dict(columns=3,mobileColumns=1,horizontalPadding=24,mobileHorizontalPadding=12,density='comfortable',rules=[initial('待确认')]),constraints=[],workspace=dict(eyebrow='研发管理',subtitle='',views=[view('main',name,cols)],relations=[],metrics=[],summaryFields=cols[:8],statusField='status',createLabel='新增'+name,appearance=appearance(icon))))

def build(before):
    ids=['rd_request','rd_project','rd_task','rd_hours','rd_delivery','rd_change']
    models={k:cp(before['models'][k]) for k in ids}
    versions={k:v['published_version']+1 for k,v in models.items()}
    versions.update(rd_score_rule=1,rd_score=1,rd_validation=1)
    actions=[]; replaced={}
    # Version-specific actions leave historic records and in-flight approvals untouched.
    for mid in ids:
        for old in before['actions'][mid]:
            aid=old['id']+'_r3'
            replaced[old['id']]=aid
            actions.append(dict(id=aid,name=old['name'],modelId=mid,modelVersion=versions[mid],definition=cp(old['definition']),copyPermission='action:'+old['id']+':execute'))
    def replace_permissions(value):
        if isinstance(value,dict):return {k:replace_permissions(v) for k,v in value.items()}
        if isinstance(value,list):return [replace_permissions(v) for v in value]
        if isinstance(value,str) and value.startswith('action:'):
            for old,newid in replaced.items():
                if value=='action:'+old+':execute':return 'action:'+newid+':execute'
        return value
    for mid,m in models.items():
        m['schema']=replace_permissions(m['schema']);s=m['schema']
        s['workspace']['eyebrow']='芯华超 · 电源方案研发'
        s['workspace']['appearance']=appearance({'rd_request':'clipboardCheck','rd_project':'chip','rd_task':'clipboardCheck','rd_hours':'clock','rd_delivery':'folderOpen','rd_change':'shield'}[mid])
        s['presentation'].setdefault('horizontalPadding',24);s['presentation'].setdefault('mobileHorizontalPadding',12)
        # Legacy mobileColumns is retained for schema compatibility; the shared
        # renderer uses the PC grid, with independent symmetric mobile padding.
    for mid in ['rd_request','rd_project']:
        s=models[mid]['schema']
        for x in s['fields']:
            if x['key']=='priority':x['label']='优先级（正常 / 加急）'
            if x['key']=='power':x['label']='功率段 / 规格'
            if x['key']=='protocol':x['label']='协议'
        add(s,f('work_type','项目类型','select',True,WORK_TYPES),f('application','终端应用 / 使用场景'),f('chip_platform','芯片 / 方案平台'),f('input_spec','输入规格'),f('output_spec','输出规格'),f('target_requirements','效率 / 温升 / 保护 / 安规目标','textarea',width=3))
        s['view']['filters']=list(dict.fromkeys(s['view']['filters']+['work_type']))
    req=models['rd_request']['schema']
    req['workspace']['subtitle']='业务员提出客户需求，研发负责人选择实际要做的步骤、分配人员与交付日期。'
    req['workspace']['createLabel']='申请研发立项'
    proj=models['rd_project']['schema']
    add(proj,f('technical_result','技术交付结果','select',False,['待验收','通过','需整改','终止']),f('commercial_stage','客户采用阶段','select',False,['待验证','验证中','客户采用','小批试产','批量应用','客户取消','暂停']),f('result_date','结果确认日期','date'),f('result_evidence','客户反馈 / 结果依据','textarea',width=3),f('loss_reason','未采用 / 暂停原因','select',False,['技术未达标','客户需求变更','价格或交期','客户项目取消','竞争方案','等待客户','其他']))
    proj['workspace']['subtitle']='同时跟踪技术交付和客户采用；从项目穿透到任务、工时、积分、交付及经营来源。'
    proj['workspace']['summaryFields']=['customer','work_type','power','protocol','manager','priority','plan_start','plan_end','technical_result','commercial_stage']
    proj['view']['columns']=[dict(field=k,width=165) for k in ['customer','status','commercial_stage','work_type','priority','manager','plan_end']]
    proj['view']['filters']+=['technical_result','commercial_stage']
    proj['workspace']['views'] += [view('customer','客户项目跟踪',['customer','commercial_stage','technical_result','manager','plan_end']),view('review','待技术验收',['customer','manager','plan_end'],filters={'technical_result':'待验收'})]
    proj['workspace']['relations'] += [relation('scores','人员积分','rd_score',['person','awarded_points','status','confirmed_on'],create=False),relation('validation','客户验证记录','rd_validation',['result','feedback_on','owner','next_date'])]
    proj['workspace']['metrics'] += [metric('points','已确认积分','awarded_points','scores',{'status':'已确认'},'分'),metric('validations','客户反馈次数',source='validation')]
    proj['workspace']['sourceNotice']='技术通过与客户采用分别确认。项目数、任务数不混用；实际工时须复核。客户和员工金额归因待工资成本与金蝶云星空对账，当前不计算虚假 ROI。'
    task=models['rd_task']['schema']
    add(task,f('work_type','项目类型','select',False,WORK_TYPES),f('power','功率段 / 规格'),f('protocol','协议'),f('score_state','积分定标','select',True,['待定标','已定标']),ref('score_rule','积分规则版本','rd_score_rule',required=False),f('points_budget','任务标准积分','number'),f('block_type','阻塞类型','select',False,['无','等待客户','等待物料','等待原厂支持','技术问题','资源冲突','需求变更']),f('next_action','下一步与解除阻塞措施','textarea',width=3))
    task['serialization']=dict(group='rd_scoring',field='project')
    task['recordSources']=[source('project_dimensions','rd_project',versions['rd_project'],[eq('$id','project')],{k:k for k in ['work_type','power','protocol']}),source('confirmed_score_rule','rd_score_rule',1,[eq('$id','score_rule'),eq('status',value='已确认'),*[eq(k,k) for k in ['work_type','power','protocol','task_type']]],{'points_budget':'base_points'},when={'field':'score_state','value':'已定标'},message='请选择已确认、与项目类型/功率段/协议/研发步骤完全一致的积分规则。')]
    task['presentation']['rules'] += [dict(id='initial_score',conditions=[dict(field='score_state',op='EMPTY')],effects=[dict(type='SET',field='score_state',value='待定标')]),dict(id='rule_required',conditions=[dict(field='score_state',op='EQ',value='已定标')],effects=[dict(type='REQUIRED',field='score_rule')])]
    task['workspace']['subtitle']='以步骤拆解工作，先明确负责人、交付物和日期；标准积分衡量难度，工时记录实际投入。'
    task['workspace']['summaryFields']+=['work_type','power','protocol','score_state','points_budget']
    task['workspace']['views'] += [view('acceptance','待验收任务',['project','assignee','reviewer','actual_end'],filters={'status':'待验收'}),view('scoring','待积分定标',['project','task_type','work_type','power','protocol'],filters={'score_state':'待定标'})]
    task['workspace']['relations'].append(relation('scores','积分分配与确认','rd_score',['person','awarded_points','status'],'task'))
    task['workspace']['metrics'].append(metric('points','已确认积分','awarded_points','scores',{'status':'已确认'},'分'))
    hrs=models['rd_hours']['schema']
    add(hrs,f('work_kind','投入性质','select',True,['首次开发','复用适配','内部返工','客户变更','技术支持','客户验证']),f('block_note','等待 / 返工原因','textarea',width=3))
    hrs['workspace']['subtitle']='按项目和任务登记实际投入；区分正常研发、返工、客户变更与技术支持。'
    hrs['view']['filters']+=['work_kind']
    hrs['workspace']['metrics']=[metric('confirmed','已确认工时','hours',filters={'status':'已确认'},unit='h'),metric('pending','待确认记录',filters={'status':'待确认'})]
    hrs['constraints'].append(lock(['已确认']))
    delivery=models['rd_delivery']['schema']
    add(delivery,f('deliverable_type','交付物类型','select',True,['选型评估','原理图','PCB / Layout','BOM','样机','测试报告','技术资料','客户验证记录','其他']),f('acceptance_note','验证方法 / 结论','textarea',width=3))
    delivery['workspace']['subtitle']='原理图、Layout、样机、测试和技术资料关联到任务，固定文档版本并保留附件。'
    delivery['view']['filters']=['deliverable_type'];delivery['workspace']['metrics']=[metric('deliveries','交付记录')]
    changes=models['rd_change']['schema']
    add(changes,f('cause','原因分类','select',False,['技术设计','物料供应','客户需求','原厂支持','质量验证','排期资源','其他']),f('impact_hours','预计增加工时','number'),f('closed_on','关闭日期','date'))
    changes['workspace']['subtitle']='记录客户变更、技术问题和返工原因，解释工时增加与交付延误。'
    changes['view']['filters']=list(dict.fromkeys(changes['view']['filters']+['cause']))
    # Rules are versioned business records; no invented industry point values are seeded.
    rule=new('rd_score_rule','研发积分规则',[f('rule_code','规则版本号',required=True),f('work_type','项目类型','select',True,WORK_TYPES),f('power','功率段 / 规格',required=True),f('protocol','协议',required=True),f('task_type','研发步骤','select',True,STEPS),f('base_points','标准积分','number',True),f('basis','定标依据 / 难度说明','textarea',True,width=3),f('effective_on','适用起始日期','date',True),f('status','规则状态','select',True,['待确认','已确认']),f('confirmed_by','确认人','person'),f('confirmed_on','确认日期','date')],['rule_code','work_type','power','protocol','task_type','base_points','status'],'settings')
    rule['schema']['workspace']['subtitle']='项目类型 × 功率段 × 协议 × 研发步骤；确认后冻结，新制度创建新规则版本。'
    rule['schema']['view']['filters']+=['work_type','task_type']
    rule['schema']['constraints']=[unique('rule_version',['rule_code']),check('RANGE','标准积分须大于零。',field='base_points',min=0.01,max=100000),transition([('待确认','已确认','rd_rule_confirm')]),lock(['已确认'])]
    actions.append(action('rd_rule_confirm','确认积分规则','rd_score_rule',1,['待确认'],'已确认',{'confirmed_by':{'context':'ACTOR'},'confirmed_on':{'context':'TODAY'}}))
    score=new('rd_score','研发积分确认',[ref('task','已验收任务','rd_task'),ref('project','所属项目','rd_project'),f('person','积分归属人员','person',True),f('points_budget','任务标准积分','number'),f('awarded_points','本人员分配积分','number',True),f('contribution','贡献说明与验收依据','textarea',True,width=3),f('status','确认状态','select',True,['待确认','已确认']),f('confirmed_by','复核人','person'),f('confirmed_on','确认日期','date')],['project','task','person','awarded_points','status','confirmed_on'],'award',read=ALL)
    score['schema']['serialization']=dict(group='rd_scoring',field='task')
    score['schema']['recordSources']=[source('accepted_task','rd_task',versions['rd_task'],[eq('$id','task'),eq('status',value='已完成'),eq('score_state',value='已定标')],{'project':'project','points_budget':'points_budget'},message='只能为已完成验收且已定标的任务分配积分。')]
    score['schema']['constraints']=[unique('task_person',['task','person']),check('RANGE','积分不能为负数。',field='awarded_points',min=0,max=100000),transition([('待确认','已确认','rd_score_confirm')]),lock(['已确认']),check('REFERENCE_GUARD','只能对已验收任务确认积分。',reference='task',stateField='status',states=['已完成']),check('REFERENCE_LIMIT','同一任务所有人员累计分配不得超过标准积分；草稿及归档分配仍保留额度。',reference='task',source='points_budget',field='awarded_points')]
    score['schema']['workspace']['subtitle']='一项任务按实际贡献分配，累计不超过标准积分；复核后计入人效，不等同于工资金额。'
    score['schema']['workspace']['views'].append(view('mine','我的已确认积分',['project','task','awarded_points','confirmed_on'],userField='person',filters={'status':'已确认'}))
    score['schema']['workspace']['metrics']=[metric('points','已确认积分','awarded_points',filters={'status':'已确认'},unit='分')]
    actions.append(action('rd_score_confirm','复核确认积分','rd_score',1,['待确认'],'已确认',{'confirmed_by':{'context':'ACTOR'},'confirmed_on':{'context':'TODAY'}}))
    validation=new('rd_validation','客户验证跟进',[ref('project','所属研发项目','rd_project'),ref('customer','客户','customers','CRM'),f('owner','跟进人员','person',True),f('feedback_on','反馈日期','date',True),f('result','本次客户结论','select',True,['待验证','验证中','客户采用','小批试产','批量应用','客户取消','暂停']),f('feedback','反馈与验证依据','textarea',True,width=3),f('next_action','下一步行动','textarea',width=3),f('next_date','下次跟进日期','date'),f('attachments','客户反馈附件','attachment',width=3),f('status','确认状态','select',True,['待确认','已确认'])],['customer','project','result','owner','feedback_on','next_date','status'],'handshake',write=MANAGERS+['RD_SALES'])
    validation['schema']['recordSources']=[source('project_customer','rd_project',versions['rd_project'],[eq('$id','project')],{'customer':'customer'})]
    validation['schema']['constraints']=[transition([('待确认','已确认','rd_validation_confirm')]),lock(['已确认']),check('DATE_ORDER','下次跟进不能早于本次反馈。',start='feedback_on',end='next_date')]
    validation['schema']['workspace']['subtitle']='技术交付后的客户验证、试产与采用证据；客户取消须复盘原因，不能直接抹掉已完成的研发贡献。'
    validation['schema']['view']['filters']+=['result']
    actions.append(action('rd_validation_confirm','确认客户反馈','rd_validation',1,['待确认'],'已确认'))
    for m in [rule,score,validation]:models[m['id']]=m
    # Upgrade the existing approved bundle; never change existing releases.
    bundle=next(a for a in actions if a['definition']['type']=='CREATE_BUNDLE')
    for step in bundle['definition']['steps']:
        step['targetVersion']=versions[step['targetModel']]
        if step['targetModel']=='rd_project':
            step['fields'].update({k:{'source':k} for k in ['work_type','application','chip_platform','input_spec','output_spec','target_requirements']})
            step['fields'].update(technical_result={'value':'待验收'},commercial_stage={'value':'待验证'})
        elif step['targetModel']=='rd_task':step['fields']['score_state']={'value':'待定标'}
    flow=cp(before['flows']['rd_initiation']);definition=flow['definition'];definition['modelVersion']=versions['rd_request']
    newkeys=[x['key'] for x in req['fields'] if x['key'] not in {f['key'] for f in before['models']['rd_request']['schema']['fields']}]
    for node in [definition['application'],*definition['nodes'],definition['archive']]:
        node['fields'].update({k:'READ' if node['id']=='narchive' else 'EDIT' for k in newkeys})
        if node.get('formView',{}).get('mode')=='CUSTOM':
            c=node['formView']['config'];order=c.setdefault('order',[])
            for k in newkeys:
                if k not in order:order.insert(order.index('selected_tasks') if 'selected_tasks' in order else len(order),k)
                c.setdefault('fields',{}).setdefault(k,{})
        for hooks in node.get('hooks',{}).values():
            for hook in hooks:
                if hook['id'] in replaced:hook.update(id=replaced[hook['id']],version=1)
    return dict(models=list(models.values()),actions=actions,flows=[flow],versions=versions)

