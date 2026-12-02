"""Install the explicitly requested local portal demonstration from registered business samples.

Historical records keep their original amounts, approvals, people and timestamps. Only
IDs from the earlier demo receipts can be reinstated. Published reports still read the
ordinary permission-checked business sources. No account, workflow or connector is run.
"""
import argparse
import json
import sys
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'scripts'))
from cleanup_test_data import guard, lit, rows, sql, tx, values

BATCH = 'portal-overview-demo-20261123'
DEST = ROOT / '.local' / 'portal-single-screen-20261123'
HISTORICAL_MODELS = set("""
rd_task rd_hours rd_project rd_change mk_demand mk_sample mk_person_target mk_department_target
sc_shortage sc_order sc_request sc_delivery sc_stock sc_aging sc_receipt sc_issue sc_arrival
pay_calculation pay_batch pay_payment pay_result hr_profile hr_contract hr_training_plan
hr_attendance_month hr_probation hr_transfer hr_offboarding hr_onboarding fin_profit fin_position
""".split())
CRM_KINDS = set('customers products opportunities activities orders quotes receivables payments service contacts'.split())
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,BATCH+'/'+key))

def js(v):
    return lit(json.dumps(v,ensure_ascii=False))+'::jsonb'

def receipt(name):
    return json.loads((ROOT / '.local' / name).read_text('utf8'))['objects']

def audit(key, details):
    return """INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,
      stage,outcome,trust,actor_type,source,request_id,details) VALUES
      ('system:demo-seed','maintenance:demo-seed',%s,'config','门户演示数据','登记授权的本地业务演示样本',
      'business-record','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system',%s,%s);""" % (
        lit(uid(key)), lit(uid(key)), js(dict(batch=BATCH,synthetic=True,externalConnected=False,**details)))

def historic_plan():
    registered=list(receipt('system-demo-20261030.json').items())+list(receipt('finance-linkage-demo-20261030.json').items())
    models={v['id'] for k,v in registered if v['kind']=='model_record' and v['modelId'] in HISTORICAL_MODELS}
    crm={v['id'] for k,v in registered if v['kind']=='crm_record' and v['crmKind'] in CRM_KINDS and not k.startswith('pool-')}
    model_links=rows('SELECT record_id,model_target,crm_target,document_target FROM model_record_reference')
    while True:
        n=len(models)
        models.update(r['model_target'] for r in model_links if r['record_id'] in models and r['model_target'])
        if n==len(models):break
    for link in model_links:
        if link['record_id'] in models:
            if link['document_target']:raise ValueError('Unexpected document reference')
            if link['crm_target']:crm.add(link['crm_target'])
    crm_links=rows('SELECT record_id,target_id FROM crm_reference UNION SELECT id,customer_id FROM crm_record WHERE customer_id IS NOT NULL UNION SELECT id,source_id FROM crm_record WHERE source_id IS NOT NULL')
    while True:
        n=len(crm)
        crm.update(r['target_id'] for r in crm_links if r['record_id'] in crm)
        if n==len(crm):break
    known={v['id'] for _,v in registered}
    if (models|crm)-known:raise ValueError('An unregistered dependency exists')
    return sorted(models),sorted(crm)

def restore_history(apply):
    models,crm=historic_plan()
    sample=rows(f"select id,model_id,data->>'title' title,archived,approval_status from model_record where id in ({values(models)})")
    trade=rows(f"select id,kind,name title,archived,owner from crm_record where id in ({values(crm)})")
    if len(sample)!=len(models) or len(trade)!=len(crm) or any(not x['title'].startswith('【演示】') for x in sample+trade):raise ValueError('Incomplete or unmarked historical sample')
    if any(x['approval_status']=='PENDING' for x in sample):raise ValueError('An approval is still running')
    key='historical'
    complete=sql(f"select count(*) from audit_event where request_id={lit(uid(key))} and actor='system:demo-seed'")!='0'
    if complete:return
    if any(not x['archived'] for x in sample+trade):raise ValueError('Previously active business record')
    result={'models':models,'crm':crm,'modelCounts':dict(Counter(x['model_id'] for x in sample)),'crmCounts':dict(Counter(x['kind'] for x in trade))}
    print('Registered historical models and CRM:',len(models),len(crm),flush=True)
    if not apply:return
    target=DEST/'historical-demo.json'; target.write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    # Unique keys are rebuilt by the normal model integrity trigger.
    body=f"select set_config('xhc.fixture_cleanup_ids',{lit(json.dumps(models))},true);\n"
    body+=guard(f"EXISTS(SELECT 1 FROM model_record WHERE id IN ({values(models)}) AND (NOT archived OR data->>'title' NOT LIKE '【演示】%'))",'Demo records changed')
    body+=guard(f"EXISTS(SELECT 1 FROM crm_record WHERE id IN ({values(crm)}) AND (NOT archived OR name NOT LIKE '【演示】%' OR pool_id IS NOT NULL))",'CRM samples changed')
    body+=f"UPDATE model_record SET archived=false,version=version+1 WHERE id IN ({values(models)}) AND archived;\n"
    # The demo portfolio is managed by the local administrator after its original
    # demo sales account was retired. The original creation and approval actors remain intact.
    body+=f"UPDATE crm_record SET archived=false,version=version+1,owner='admin',owner_org=(SELECT org_id FROM app_user WHERE username='admin') WHERE id IN ({values(crm)}) AND archived;\n"
    tx(body+audit(key, result))

def current_samples(apply):
    """Insert labelled local planning examples. No flow, approval, payment or stock posting is created."""
    if sql("select count(*) from audit_event where actor='system:demo-seed' and request_id="+lit(uid('november')))!='0':return
    history=json.loads((DEST/'historical-demo.json').read_text('utf8'))
    templates=rows(f"select id,model_id,data,schema_version from model_record where not archived and id in ({values(history['models'])}) order by number")
    catalog={r['id']:r for r in rows("select id,schema,published_version from business_model where deleted_at is null and published_version is not null")}
    templates_by_model={}
    for r in templates:templates_by_model.setdefault(r['model_id'],[]).append(r)
    planned=[]
    admin={'id':'admin','label':'平台管理员'}
    dept={'id':'company','label':'芯华超'}
    def add(mid,key,title,day,data):
        title='【演示】'+title.removeprefix('【演示】')
        item=dict(id=uid(mid+'/'+key),model=mid,data={**data,'title':title},date=day)
        planned.append(item)
        return {'id':item['id'],'label':title}
    def date(d):return f'2026-11-{d:02d}'
    specs=[
        ('rd_task','assignee','plan_end',['进行中','待验收','待开始','需返工'],['样机复测','小批验证','兼容性验证','B版迭代']),
        ('rd_change','owner','due_date',['待处理','处理中','待复核'],['优化评审','参数复核','样机整改']),
        ('sc_delivery','owner','promised_date',['待确认交期','供应商已确认','催交中'],['首批交期核对','分批交货确认','剩余数量跟单']),
        ('sc_shortage','owner','required_date',['待核实','已确认缺口','采购处理中'],['首批需求核对','交期缺口确认','研发补料跟进']),
        ('hr_training_plan','owner','start',['筹备中','报名中','进行中','已结课'],['实操课','专题研讨','班组复训','案例复盘']),
        ('mk_demand','owner','plan_end',['待评估','已确认','研发跟进'],['第二批试制','规格确认','客户联调'])]
    for mid,who,due,states,actions in specs:
        pool=templates_by_model[mid]
        for i,day in enumerate([2,5,9,12,17,20]):
            src=pool[i%len(pool)];d=dict(src['data'])
            state=states[i%len(states)]
            d.update({who:admin,'status':state,due:date(min(28,day+6))})
            if 'attachments' in d:d['attachments']=[]
            if mid=='rd_task':
                d.update(plan_start=date(day),actual_start=None if state=='待开始' else date(day),actual_end=None,score_state='待定标')
            if mid=='hr_training_plan':d['end']=d['start']
            if mid=='mk_demand':d['plan_start']=date(day)
            add(mid,str(i),d['title']+' · '+actions[i%len(actions)],date(day),d)
    for i,r in enumerate(templates_by_model['sc_stock']):
        d=r['data'];qty=int(d['quantity'])//4
        add('mk_responsibility_stock',str(i),d['material']['label']+'责任库存',date(21),dict(owner=admin,allocation_id=BATCH+'-ALLOC-'+str(i),material=d['material'],warehouse=d['warehouse'],unit='个',quantity=qty,reserved=10,available=qty-10,idle=qty//4 if i%2 else 0,value=round(d['value']/4,2),currency='CNY',as_of=date(21),source_id='LOCAL-DEMO-'+str(i)))
    for i,title in enumerate(['电源方案应用工程师','采购跟单员','硬件测试工程师']):
        add('hr_recruit_request',str(i),title+'招聘需求',date(4+i*6),dict(person=admin,department=dept,position=title,headcount=1,expected_date='2026-12-10',kind='新增编制',requirements='支持电源方案交付，有跨部门协作经验。',reason='演示岗位需求'))
        add('hr_service',str(i),['在职证明申请','培训政策咨询','档案资料核验'][i],date(9+i*5),dict(person=admin,kind=['在职证明','政策咨询','信息核验'][i],purpose='本地演示服务流程查看',due_date=date(25)))
    # Complete model-to-model performance chain, using a separate synthetic scheme.
    # Only a platform account and retired demo identities participate. No salary input is created.
    scheme=add('pm_scheme','scheme','岗位项目交付考核方案','2026-07-01',dict(code=BATCH,method='KPI + 目标管理',status='已生效',audience='本地演示对象',rules='质量占六成，按期交付占四成。',self_weight=0,manager_weight=100,bonus_policy='仅演示，不生成薪资凭据'))
    grades={}
    for grade,low,high,coeff in [('A',90,100,1.2),('B',80,89.99,1)]:
        grades[grade]=add('pm_grade',grade,'交付考核 '+grade+' 级','2026-07-01',dict(scheme=scheme,grade=grade,minimum=low,maximum=high,coefficient=coeff,status='启用',meaning='本地演示评级'))
    import calendar
    for i,month in enumerate([8,9,10]):
        period=f'2026-{month:02d}'; end=period+'-'+str(calendar.monthrange(2026,month)[1])
        release=f'2026-{month+1:02d}-03'
        cycle=add('pm_cycle',period,period+'月度考核',period+'-01',dict(scheme=scheme,period=period,kind='月度',start=period+'-01',end=end,goal_due=period+'-05',self_due=end,review_due=release,appeal_due=f'2026-{month+1:02d}-10',scope='岗位交付演示',status='已关闭'))
        for j,person in enumerate([admin,{'id':'demo_engineer','label':'周砚秋（演示）'}]):
            common=dict(person=person,manager=admin,department=dept,cycle=cycle,scheme=scheme,period=period)
            key=period+'-'+str(j); title=period+' '+person['label']+' · '
            score=[84,87,91][i]+j
            items=[dict(code=k,objective=t,target=g,weight=w,due=end) for k,t,g,w in [('quality','样机验证质量','首轮验证通过',60),('delivery','项目交付及时性','按计划交付',40)]]
            goal=add('pm_goal',key,title+'目标责任书',period+'-02',dict(**common,alignment='交付节点与项目计划一致',items=items,weight_total=100))
            add('pm_progress',key,title+'阶段复盘',period+'-15',dict(person=person,manager=admin,department=dept,period=period,goal=goal,happened=period+'-15',kind='阶段复盘',completion=75,progress='样机电性验证已完成',next_step='完成交付资料与评审'))
            scores=[{**k,'self_score':score,'weighted':round(score*k['weight']/100,2),'evidence':'样机复测与项目交付演示记录'} for k in items]
            self_review=add('pm_self',key,title+'个人回顾',end,dict(**common,goal=goal,basis=items,scores=scores,total=score,summary='按计划完成样机验证'))
            reviewed=[{**k,'score':score,'weighted':round(score*k['weight']/100,2),'reason':'按项目记录核对'} for k in items]
            review=add('pm_review',key,title+'主管评价',release,dict(**common,self_review=self_review,goal=goal,basis=items,self_scores=scores,scores=reviewed,total=score,strengths='问题跟进及时',gaps='提前确认物料交期'))
            grade='A' if score>=90 else 'B'; factors=dict(manager_score=score,adjustment=0,final_score=score,grade=grade,coefficient=1.2 if grade=='A' else 1,strengths='项目验证完整',development='缩短异常处理周期',reason='演示口径按加权总分评级',release_on=release)
            calibration=add('pm_calibration',key,title+'评级校准',release,dict(**common,goal=goal,review=review,grade_rule=grades[grade],minimum=90 if grade=='A' else 80,maximum=100 if grade=='A' else 89.99,**factors))
            add('pm_result',key,title+'绩效结果',release,dict(**common,goal=goal,calibration=calibration,status='已发布',**factors))
    print('New labelled source records:',len(planned),flush=True)
    if not apply:return
    body=[]
    for r in planned:
        mid=r['model'];d=r['data'];version=catalog[mid]['published_version']
        fields=catalog[mid]['schema']['fields']
        required=[f['key'] for f in fields if f.get('required') and not f.get('calculation') and d.get(f['key']) is None]
        if required:raise ValueError((mid,required))
        rid=lit(r['id']);created=lit(r['date']+' 10:00:00+08')
        body.append(f"INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key,created_at,updated_at) VALUES({rid},{lit(mid)},{version},'admin','company',{js(d)},{rid},{created},{created});")
        for f in fields:
            k=f['key'];ref=d.get(k)
            if f['type']=='reference' and isinstance(ref,dict):
                mode=f['config']['source']
                column={'MODEL':'model_target','CRM':'crm_target'}[mode]
                body.append(f"INSERT INTO model_record_reference(record_id,field_path,{column}) VALUES({rid},{lit(k)},{lit(ref['id'])});")
    summary={'records':[{k:r[k] for k in ['id','model']} for r in planned]}
    # Assign the existing unprocessed sample receipt rather than consuming its inspection quantity twice.
    open_receipts=[r['id'] for r in templates_by_model['sc_receipt'] if r['data'].get('status')=='待上架']
    summary['assignedOpenReceipts']=open_receipts
    body.append(f"UPDATE model_record SET data=jsonb_set(data,'{{owner}}',{js(admin)}),version=version+1,updated_at=now() WHERE id IN ({values(open_receipts)}) AND NOT archived AND data->>'status'='待上架';")
    body.append(audit('november',summary))
    tx('\n'.join(body))
    (DEST/'november-demo.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf8')

def crm_examples():
    from smoke import call,login
    old=receipt('system-demo-20261030.json')
    session=login('admin');dest=DEST/'crm-demo.json'
    created=json.loads(dest.read_text('utf8')) if dest.exists() else {}
    def create(key,kind,title,d,customer):
        if key in created:return
        result=call(session,'POST','/api/crm/records/'+kind,json=dict(requestId=uid('crm/'+key),name='【演示】'+title,customerId=customer,securityLevel=0,data={**d,'notes':BATCH+' 本地业务场景演示'}))
        if result.status_code!=200:raise RuntimeError((kind,result.status_code,result.text[:220]))
        created[key]={'id':result.json()['id'],'kind':kind}
        dest.write_text(json.dumps(created,ensure_ascii=False,indent=2),'utf8')
    products=['PD20W协议板','65W氮化镓双口电源','24V工业电源','100W车载适配器']
    for i,product in enumerate(products):
        customer=old['customer:'+str(i)]['id']
        create('aging'+str(i),'receivables',product+'分期应收',dict(amount=[32800,17500,23600,9200][i],currency='CNY',due_date=['2026-12-10','2026-11-08','2026-10-15','2026-09-01'][i]),customer)
        create('op'+str(i),'opportunities',product+'新平台导入',dict(currency='CNY',amount=[86000,175000,96500,241000][i],need='样品测试和兼容性评估',expected_date='2026-12-15',probability=40+i*5),customer)
        create('visit'+str(i),'activities',product+'样品进度回访',dict(method='拜访',due_date='2026-11-'+str(24+i),result='已寄送样机，等待客户反馈'),customer)
        create('order'+str(i),'orders',product+'小批试制订单',dict(currency='CNY',expected_date='2026-12-0'+str(i+2),items=[dict(product=old['product:'+str(i)]['id'],quantity=800+i*120,price=[12.8,38.6,26.5,48][i],discount=0,tax=13)]),customer)
        for j in range(2):
            create('payment'+str(i)+'-'+str(j),'payments',product+['首批回款','尾批回款'][j],dict(receivable=old['receivable:'+str(i)]['id'],amount=[1600,2400,1800,3000][i]*(j+1),currency='CNY',paid_date=f'2026-11-{2+i*3+j*7:02d}'),customer)
    print('November CRM examples:',len(created),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if sql("select current_database()||':'||inet_server_port()")!='xhc_enterprise:15432':raise ValueError('Local database required')
    DEST.mkdir(exist_ok=True)
    restore_history(args.apply)
    if (DEST/'historical-demo.json').exists():current_samples(args.apply)
    if args.apply:crm_examples()

if __name__=='__main__':main()
