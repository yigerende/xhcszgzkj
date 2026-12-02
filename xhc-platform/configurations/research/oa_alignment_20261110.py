"""Old-OA field alignment expressed only as reviewed platform configuration.

Source snapshots stay private in .local/rd-oa-20261110. No source business
records, pricing, passwords, source HTML or executable scripts are embedded.
"""
from copy import deepcopy as cp
from optimize_20261110 import f,ref,new,view,add,source,eq,relation,metric,unique,MANAGERS,LEADERS,MEMBERS,ALL

DICT_MODELS={'rd_power':'功率规格','rd_protocol':'协议','rd_product_line':'推广产品线','rd_solution_family':'方案分类'}

def link(key,model,version,mappings):
    return dict(id='lookup_'+key,name='选择后带出对应资料',trigger=key,
        source=dict(type='MODEL',modelId=model,version=version),
        matches=[dict(source='$id',field=key)],conditions=[dict(field=key,op='NOT_EMPTY')],
        match='ALL',mappings=[dict(source=v,target=k) for k,v in mappings.items()],empty='KEEP',multiple='ERROR')

def group(schema,groups):
    """An ordered, section-based form; existing widths and symmetric padding survive."""
    p=schema.setdefault('presentation',{});p['groupDisplay']='sections';p['order']=[]
    p.setdefault('fields',{})
    seen=set()
    for name,keys in groups:
        for key in keys:
            if key not in {f['key'] for f in schema['fields']}:continue
            p['fields'].setdefault(key,{})['group']=name;p['order'].append(key);seen.add(key)
    for field in schema['fields']:
        if field['key'] not in seen:
            p['fields'].setdefault(field['key'],{})['group']='补充说明';p['order'].append(field['key'])

def shared_fields():
    return [
        f('internal_code','内部方案代码'),f('customer_code','客户项目代码'),f('sales','负责业务员','person'),
        ref('customer_contact','客户联系人','contacts','CRM',False),f('contact_name','技术联系人姓名'),f('contact_phone','技术联系人电话'),
        f('urgency','紧急程度','select',False,['特急','加急','平急']),f('key_project','重点项目','boolean'),
        f('pm','项目经理 / PM','person'),f('sample_engineer','制样工程师','person'),
        f('insert_start','插单期望开始','datetime'),f('insert_end','插单期望结束','datetime'),
        f('customer_due','客户要求完成日期','date'),f('trial_date','预计试产日期','date'),f('volume_date','预计量产日期','date'),
        f('order_date','预计订单日期','date'),f('monthly_potential','月需求潜力（K pcs）','number'),
        ref('power_choice','选择功率规格','rd_power',required=False),ref('protocol_choice','选择协议','rd_protocol',required=False),
        ref('product_line','推广产品线','rd_product_line',required=False),ref('reuse_solution','复用已有方案','rd_solution',required=False),
        f('design_spec','产品设计规格书','attachment',width=3),f('order_commitment','订单承诺 / 客户依据','attachment',width=3),
        f('support_mode','技术支持方式','select',False,['内部处理','原厂支持','联合开发']),
        f('outsourced','是否外协','boolean'),f('outsource_partner','外协单位 / 支持联系人'),
        f('input_range','输入电压范围','select',False,['90–180VAC','180–264VAC','90–264VAC','90–330VAC','其他']),
        f('pdo_5v','PDO 5V','multiselect',False,['5V3A']),f('pdo_9v','PDO 9V','multiselect',False,['9V2.22A','9V3A']),
        f('pdo_12v','PDO 12V','multiselect',False,['12V1.67A','12V2.5A','12V2.91A','12V3A']),
        f('pdo_15v','PDO 15V','multiselect',False,['15V2A','15V2.33A','15V3A']),
        f('pdo_20v','PDO 20V','multiselect',False,['20V1.5A','20V1.75A','20V2.25A','20V3.25A']),
        f('pdo_other','其他 PDO / EPR 档位'),f('pps_spec','PPS 电压电流范围'),
        f('efficiency_target','效率目标与测试条件'),f('ripple_target','纹波目标与测试条件'),
        f('certification','认证要求','multiselect',False,['UL','CCC','CE','其他','无认证要求']),f('certification_note','认证 / 安规补充说明'),
        f('mechanical_spec','结构尺寸 / 接口 / 散热约束','textarea',width=3),
        f('thermal_protection','温升 / EMC / 保护验证要求','textarea',width=3),
        f('cost_target','目标 BOM 成本','money'),f('cost_currency','目标成本币种','select',False,['CNY','USD','HKD','EUR']),
        f('chip_requirement','客户指定芯片 / 替代限制','textarea',width=3),
        f('required_chip_roles','需要选型的芯片','multiselect',False,['主控','同步','协议','MOS']),
        f('pwm_model','主控型号'),f('sr_model','同步型号'),f('protocol_model','协议芯片型号'),f('mos_model','MOS 型号'),
        f('difficulty','项目难度','select',False,['A','AA','AAA']),
        f('deliverable_requirements','客户要求交付物','multiselect',False,['PCB线路图','BOM表','DEMO','变压器参数','特殊原理图','测试报告','其他']),
        f('customer_attention','客户重视程度','select',False,['高度重视','中度重视','低度重视','愿意投入','投入较低','期望非常高','期望一般']),
        f('customer_attention_note','客户重视程度说明','textarea',width=3),
        f('layout_review','Layout 原厂审核','select',False,['不适用','待审核','通过','需整改']),
        f('layout_review_evidence','Layout 审核记录','attachment',width=3),
    ]

COMMON_GROUPS=[
    ('项目与客户',['title','request','demand','customer','customer_contact','contact_name','contact_phone','internal_code','customer_code','sales','applicant','manager','pm','sample_engineer','key_project','work_type','priority','urgency']),
    ('需求与排期',['urgent_reason','insert_start','insert_end','customer_due','plan_start','plan_end','trial_date','volume_date','order_date','monthly_potential','customer_attention','customer_attention_note','requirements','design_spec','order_commitment']),
    ('电源规格与方案',['power_choice','power','protocol_choice','protocol','product_line','reuse_solution','application','chip_platform','input_range','input_spec','output_spec','pdo_5v','pdo_9v','pdo_12v','pdo_15v','pdo_20v','pdo_other','pps_spec','efficiency_target','ripple_target','certification','certification_note','mechanical_spec','thermal_protection','cost_target','cost_currency','target_requirements']),
    ('选型与技术支持',['required_chip_roles','pwm_model','sr_model','protocol_model','mos_model','chip_requirement','support_mode','outsourced','outsource_partner','difficulty','layout_review','layout_review_evidence']),
    ('任务与交付',['selected_tasks','estimated_hours','deliverable_requirements','attachments']),
    ('项目结果',['status','technical_result','commercial_stage','actual_start','actual_end','result_date','result_evidence','loss_reason','trial_quantity','volume_quantity','actual_order_date','followup','next_followup','notes']),
]

def build(before):
    models=cp(before['models']);versions={k:v['published_version']+1 for k,v in models.items()}
    # Dictionaries are editable models. Reference IDs are stable; snapshot labels
    # remain compatible with historical four-dimensional points rules.
    for mid,name in DICT_MODELS.items():
        item=new(mid,name,[f('source_key','旧 OA 来源标识'),f('description','说明','textarea',width=3),f('status','使用状态','select',True,['启用','停用'])],['title','status','description'],'settings')
        item['schema']['presentation']['rules']=[]
        item['schema']['constraints']=[unique('name',['title'])]
        item['schema']['workspace']['subtitle']='公司研发基础资料；新增、修改与停用均通过后台配置台账管理。'
        models[mid]=item;versions[mid]=1
    solution=new('rd_solution','方案资料库',[
        f('solution_code','方案代码',required=True),ref('family','方案分类','rd_solution_family',required=False),
        ref('product_line','推广产品线','rd_product_line',required=False),ref('power_choice','功率规格','rd_power',required=False),ref('protocol_choice','协议','rd_protocol',required=False),
        f('power','功率规格快照'),f('protocol','协议快照'),f('brand','品牌 / 原厂'),f('pwm_model','PWM 主控'),f('pwm_package','PWM 封装'),
        f('sr_model','SR 同步控制器'),f('sr_package','SR 封装'),f('protocol_model','协议芯片型号'),f('protocol_package','协议封装'),f('mos_model','MOS 型号'),
        f('input_spec','输入规格'),f('output_spec','输出规格'),f('version_label','资料版本',required=True),
        f('internal_package','公司内部资料包','attachment',width=3),f('customer_package','客户交付资料包','attachment',width=3),
        ref('document','受控文档与固定版本','documents','DOCUMENT',False),ref('project','来源项目','rd_project',required=False),
        f('owner','维护工程师','person',True),f('validated_on','验证日期','date'),f('validation_note','适用范围与验证结论','textarea',width=3),
        f('status','资料状态','select',True,['草稿','已验证','停用'])],['solution_code','power','protocol','version_label','owner','status'],'folderOpen')
    solution['schema']['presentation']['rules']=[]
    solution['schema']['constraints']=[unique('code_version',['solution_code','version_label'])]
    solution['schema']['workspace']['subtitle']='复用经过验证的电源方案；公司资料和客户交付资料分开授权，保留版本。'
    solution['schema']['workspace']['relations']=[]
    models['rd_solution']=solution;versions['rd_solution']=1
    # Clone version-bound actions, keeping running flows and old records usable.
    actions=[];action_ids={}
    for mid,items in before['actions'].items():
        for old in items:
            aid=old['id']+'_o4';assert len(aid)<=40
            action_ids[old['id']]=aid
            actions.append(dict(id=aid,name=old['name'],modelId=mid,modelVersion=versions[mid],definition=cp(old['definition']),copyPermission='action:'+old['id']+':execute'))
    def replace(value):
        if isinstance(value,dict):return {k:replace(v) for k,v in value.items()}
        if isinstance(value,list):return [replace(v) for v in value]
        if isinstance(value,str):
            for old,newid in action_ids.items():
                if value=='action:'+old+':execute':return 'action:'+newid+':execute'
        return value
    for mid,m in models.items():
        m['schema']=replace(m['schema']);s=m['schema'];w=s['workspace']
        w.setdefault('appearance',{}).update(showViewTabs=False,showCounts=False)
        s.setdefault('presentation',{}).setdefault('horizontalPadding',24)
        s['presentation'].setdefault('mobileHorizontalPadding',12)
        for src in s.get('recordSources',[]):
            if src.get('modelId') in versions:src['version']=versions[src['modelId']]
    for mid in ['rd_request','rd_project']:
        s=models[mid]['schema'];add(s,*shared_fields())
        if mid=='rd_project':add(s,f('urgent_reason','插单原因','textarea',width=3),f('attachments','需求附件','attachment',width=3),f('trial_quantity','试产数量','number'),f('volume_quantity','量产数量','number'),f('actual_order_date','实际订单日期','date'),f('followup','最新跟进情况','textarea',width=3),f('next_followup','下次跟进日期','date'))
        for field in s['fields']:
            if field['key']=='priority':field['label']='排期类型（正常 / 插单）'
            if field['key']=='work_type':field['label']='研发类型（新研 / 复用）'
        s['presentation'].setdefault('dataLinks',[]).extend([
            link('power_choice','rd_power',1,{'power':'title'}),link('protocol_choice','rd_protocol',1,{'protocol':'title'}),
            link('reuse_solution','rd_solution',1,{k:k for k in ['pwm_model','sr_model','protocol_model','mos_model','input_spec','output_spec']})])
        s['presentation']['rules'].append(dict(id='outsource_required',conditions=[dict(field='outsourced',op='EQ',value=True)],effects=[dict(type='REQUIRED',field='outsource_partner')]))
        group(s,COMMON_GROUPS)
    project=models['rd_project']['schema'];project['workspace']['sourceNotice']='技术验收、客户采用、销售收入分别追踪；金额以核对后的财务来源为准。'
    project['workspace']['views'][0]['columns']=['customer','internal_code','status','commercial_stage','priority','manager','plan_end']
    project['workspace']['relations'].append(relation('solutions','已沉淀方案','rd_solution',['solution_code','power','protocol','version_label','status']))
    # Task fields present in the old ledger, with dates and hours kept distinct.
    task=models['rd_task']['schema']
    add(task,f('internal_code','内部方案代码'),f('customer_code','客户项目代码'),f('sales','负责业务员','person'),f('key_project','重点项目','boolean'),f('insert_start','插单期望开始','datetime'),f('insert_end','插单期望结束','datetime'),f('urgent_reason','插单原因','textarea',width=3),f('reschedule_reason','排期调整原因','textarea',width=3),f('attachments','任务附件','attachment',width=3),f('task_note','任务备注','textarea',width=3),f('pwm_model','主控型号'),f('sr_model','同步型号'),f('protocol_model','协议芯片型号'),f('mos_model','MOS 型号'))
    dims=task['recordSources'][0]
    dims['mappings'] += [dict(target=k,field=k,op='VALUE') for k in ['internal_code','customer_code','sales','key_project','insert_start','insert_end','urgent_reason','pwm_model','sr_model','protocol_model','mos_model']]
    task['workspace']['sourceNotice']='实际投入由已确认工时归集；开始到结束是历时，不能直接计为工时。日期与字段修改保留业务历史。'
    task['workspace']['views'][0]['columns']=['project','task_type','status','assignee','plan_start','plan_end','actual_start','actual_end','estimated_hours','points_budget']
    group(task,[('任务与分派',['title','project','task_type','assignee','reviewer','status','priority','internal_code','customer_code','sales','key_project']),('排期与执行',['plan_start','plan_end','estimated_hours','actual_start','actual_end','insert_start','insert_end','urgent_reason','reschedule_reason','block_type','risk','next_action']),('要求与交付',['acceptance','document','delivery_note','attachments','rework_reason','task_note']),('技术与难度积分',['work_type','power','protocol','pwm_model','sr_model','protocol_model','mos_model','score_state','score_rule','points_budget'])])
    for mid in ['rd_request','rd_project','rd_task']:
        s=models[mid]['schema'];s['constraints'] += [dict(type='DATE_ORDER',start='insert_start',end='insert_end',message='插单结束时间不能早于开始时间。')]
    for mid in ['rd_request','rd_project']:
        models[mid]['schema']['constraints'] += [dict(type='RANGE',field='monthly_potential',min=0,max=100000000,message='月需求潜力不能为负数。')]
    # Source ledgers are ready for real reconciliation but remain disconnected.
    rev=models['rd_revenue']['schema']
    add(rev,f('material_code','物料代码'),f('product_model','产品型号'),f('quantity','出库数量','number'),f('shipment_date','出库日期','date'),f('shipment_no','出库单号'),f('order_no','销售订单号'),f('recognition_date','收入 / 成本确认日期','date'),f('base_amount','本位币金额','money'),f('base_currency','本位币','select',False,['CNY']),f('accounting_basis','会计确认 / 冲销依据','textarea',width=3))
    rev['workspace']['views'][0]['name']='项目销售与回款来源'
    rev['workspace']['views'][0]['columns']=['project','customer','material_code','product_model','quantity','shipment_date','amount_type','amount','currency','sync_state']
    rev['workspace']['sourceNotice']='金蝶云星空暂未接入。出库、收入确认、回款分开记录；只能使用可追溯且已核对的来源计算金额。'
    rev['constraints'] += [dict(type='REFERENCE_MATCH',reference='project',source='customer',target='customer',message='销售来源客户必须与项目客户一致。')]
    for a in actions:
        for step in a['definition'].get('steps',[]):
            if step.get('targetModel') in versions:step['targetVersion']=versions[step['targetModel']]
        if a['modelId']=='rd_request':
            step=a['definition']['steps'][0];step['fields'].update({x['key']:{'source':x['key']} for x in shared_fields()})
            step['fields']['urgent_reason']={'source':'urgent_reason'}
            step['fields']['attachments']={'source':'attachments'}
    flow=cp(before['flows']['rd_initiation']);d=flow['definition'];d['modelVersion']=versions['rd_request']
    fields=models['rd_request']['schema']['fields'];present=models['rd_request']['schema']['presentation']
    for node in [d['application'],*d['nodes'],d['archive']]:
        for field in fields:node['fields'].setdefault(field['key'],'READ' if node is d['archive'] else 'EDIT')
        for hooks in node.get('hooks',{}).values():
            for hook in hooks:
                if hook['id'] in action_ids:hook['id']=action_ids[hook['id']];hook['version']=1
        old=node.get('formView',{}).get('config',{})
        cfg=cp(present);cfg['horizontalPadding']=old.get('horizontalPadding',24);cfg['mobileHorizontalPadding']=old.get('mobileHorizontalPadding',12)
        node['formView']={'mode':'CUSTOM','config':cfg}
    # Mapping preserves business owner fallback if a sales owner is not supplied.
    return dict(models=list(models.values()),versions=versions,actions=actions,flows=[flow],newModels=[*DICT_MODELS,'rd_solution'])
