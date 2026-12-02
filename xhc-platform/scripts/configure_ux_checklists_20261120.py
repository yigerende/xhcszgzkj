"""Install two configuration-only work ledgers. Exact receipts preserve later administrator edits."""
from copy import deepcopy
from pathlib import Path
import json, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import ROOT, login, call
import configure_research as base
base.RECEIPT=ROOT/'.local/ux-20261120-business-config.json'
base.state=json.loads(base.RECEIPT.read_text('utf8')) if base.RECEIPT.exists() else {}
base.a=login('admin')
req=base.request

def field(key,label,kind='text',required=False,**kwargs):
    return dict(key=key,label=label,type=kind,required=required,width=1,options=[],**kwargs)

def ref(key,label,model,required=False):
    return field(key,label,'reference',required,config=dict(source='MODEL',target=model))

def unique(*keys):
    return dict(type='UNIQUE',id='business_key',fields=list(keys),message='相同业务记录已存在，请打开现有记录')

def install(mid,name,description,parent,schema,read,write):
    source=req('GET','/admin/models/'+parent)
    old=req('GET','/admin/models/'+mid,missing=True)
    if old is None:
        old=req('POST','/admin/models',dict(id=mid,name=name,description=description,categoryId=source['category_id'],schema=schema))
    if not old['published_version']:
        assert old['schema']==schema and old['name']==name
        old=req('POST','/admin/models/'+mid+'/publish',dict(version=old['version']))
    if mid not in base.state:
        assert old['schema']==schema and old['name']==name
        base.state[mid]=old['published_version'];base.persist()
    for op in ['read','create','edit','delete']:
        base.grant('model:'+mid+':'+op,read if op=='read' else write if op!='delete' else ['ADMIN'],True)
    menus=req('GET','/admin/menus')
    parent_menu=next(m for m in menus if m['pageKey']=='model:'+parent)
    base.menu(mid,name,'model:'+mid,parent_menu['parentId'],parent_menu['sortOrder']+1,read)
    return old

def relation(parent,item):
    ledger=req('GET','/admin/ledgers/'+parent)
    cfg=deepcopy(ledger['configuration'])
    rel=cfg.setdefault('workspace',{}).setdefault('relations',[])
    if any(x['id']==item['id'] for x in rel):return
    rel.append(item)
    req('PUT','/admin/ledgers/'+parent,dict(configuration=cfg,version=ledger['version'],modelVersion=ledger['modelVersion']))

def rd():
    mid='rd_task_dependency';name='任务依赖与延期'
    managers=['ADMIN','RD_MANAGER'];members=managers+['RD_MEMBER']
    cols=['task','predecessor','project','delay_reason','impact','next_action']
    schema=dict(titleField='title',columns=2,fields=[
        field('title','排期事项','text',True),ref('task','研发任务','rd_task',True),
        ref('project','所属项目','rd_project',True),ref('predecessor','前置任务排期事项',mid),
        field('delay_reason','延期原因','textarea'),field('impact','插单影响','textarea'),
        field('next_action','解除阻塞的下一步','textarea')],
        constraints=[unique('task'),dict(type='REFERENCE_MATCH',reference='task',source='project',target='project',message='所属项目须与任务一致'),
            dict(type='PREDECESSOR',reference='predecessor',field='project',message='请选择同一项目的前置事项，不能循环依赖')],
        workspace=dict(views=[dict(id='main',type='LIST',name=name,columns=cols)]))
    install(mid,name,'按项目登记前置任务、插单影响和延期原因，每项研发任务对应一条排期事项。','rd_task',schema,members,managers)
    for op in ('read','edit'):base.scope(mid,op,'ALL',managers)
    relation('rd_task',dict(id='dependency_plan',title=name,model=mid,field='task',columns=cols[1:],create=True))

def finance():
    mid='pay_person_check';name='工资人员核对清单';roles=['ADMIN','PAYROLL_OPERATOR','PAYROLL_REVIEW']
    current=lambda model:req('GET','/admin/models/'+model)['published_version']
    std=req('GET','/admin/models/pay_calculation')['schema']['recordSources']
    standard=next(q for q in std if q['id']=='standard_values')['conditions']
    overlap=next(q for q in std if q['id']=='standard_overlap')['conditions']
    same=[dict(field=k,op='EQ',source=k) for k in ['person','period']]
    specs=[
        ('standard_count','整月有效标准','pay_standard',standard),
        ('overlap_count','月内有效标准','pay_standard',overlap),
        ('attendance_count','已确认考勤月报','hr_attendance_month',same+[dict(field='status',op='EQ',value='已确认')]),
        ('calc_count','本期核算单','pay_calculation',same),
        ('unchecked_count','待复核政策','pay_calculation',same+[dict(field='policy_check',op='EQ',value='未核对')]),
        ('result_count','已确认工资结果','pay_result',same),
        ('payment_count','本地发放登记','pay_payment',same)]
    sources=[dict(id=k,name=label,modelId=m,version=current(m),mode='AGGREGATE',empty='DEFAULT',requireAll=True,conditions=conds,mappings=[dict(op='COUNT',target=k)]) for k,label,m,conds in specs]
    rules=[('standard_count','缺整月工资标准'),('attendance_count','待补已确认考勤'),('result_count','待确认工资结果'),('payment_count','待核对发放登记')]
    cols=['person','period']+[s[0] for s in specs]
    views=[dict(id='main',type='LIST',name=name,columns=cols)]+[dict(id='no_'+key,type='LIST',name=label,columns=cols,filters={key:0}) for key,label in rules]
    views.append(dict(id='policy_review',type='LIST',name='政策待复核',columns=cols,filters={'unchecked_count':1}))
    schema=dict(titleField='title',columns=2,fields=[field('title','核对事项','text',True),ref('batch','核算批次','pay_batch',True),
        field('period','工资期间','text',True),field('group','工资组','text',True),field('person','员工','person',True)]+[field(k,label+'（条）','number') for k,label,*_ in specs],
        constraints=[unique('batch','person'),dict(type='FORMAT',field='period',format='PERIOD',message='工资期间请填写 YYYY-MM'),
          dict(type='REFERENCE_FIELDS',reference='batch',mappings={'period':'period','group':'group'},message='工资组和期间须与批次一致')],
        recordSources=sources,workspace=dict(views=views,sourceNotice='每次保存按当时授权的本地单据重新核对。月内标准超过一条需复核分段或重叠，已确认考勤为零表示缺资料。发放登记与银行、金蝶回执分开核对。'))
    check=install(mid,name,'逐人核对工资标准、考勤、差异、确认结果和发放证据。','pay_batch',schema,roles,roles)
    for op in ('read','edit'):base.scope(mid,op,'ALL',roles)
    aid='pay_build_checklist'
    action=next((r for r in req('GET','/admin/business-actions?modelId=pay_batch&modelVersion='+str(current('pay_batch'))) if r['id']==aid),None)
    if action is None:
        step=dict(id='checks',targetModel=mid,targetVersion=check['published_version'],query=dict(modelId='hr_profile',version=current('hr_profile'),filters={'group':{'source':'group'},'status':{'value':'在职'}}),fields={'title':{'source':'title'},'batch':{'context':'RECORD'},'person':{'row':'person'},'period':{'source':'period'},'group':{'source':'group'}})
        action=req('POST','/admin/business-actions',dict(id=aid,name='按在职人员生成核对清单',modelId='pay_batch',modelVersion=current('pay_batch'),definition=dict(type='CREATE_BUNDLE',placement='DETAIL',conditions=[dict(field='status',op='EQ',value='核算中')],steps=[step],confirm='按本工资组在职档案生成本地核对清单。已有清单可打开后保存以重新核对。')))
    if not action['published_version']:req('POST','/admin/business-actions/'+aid+'/publish',dict(version=action['version']))
    base.grant('action:'+aid+':execute',roles,True)
    relation('pay_batch',dict(id='person_checks',title=name,model=mid,field='batch',columns=cols,create=True))

if __name__=='__main__':
    rd()
    finance()
    print('Published R&D and payroll checklists through admin configuration.')
