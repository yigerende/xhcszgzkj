"""Explicit, retained finance demo via audited business APIs, never portal numeric fixtures.

Configurations are installed once with fingerprints; administrator changes are preserved.
Run install, seed, portals separately. No external connection or accounting posting.
"""
import sys, json, uuid, calendar
from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
import smoke
import configure_research as base

TAG = 'DEMO-FIN-LINK-20261030'
FILE = ROOT/'.local/finance-linkage-demo-20261030.json'
OUT = ROOT/'docs/verification/portal-business-linkage'
OUT.mkdir(parents=True, exist_ok=True)
state = json.loads(FILE.read_text('utf-8')) if FILE.exists() else dict(tag=TAG, retain=True, objects={}, requests={}, operations={})
base.RECEIPT = ROOT/'.local/finance-linkage-configuration.json'
base.state = json.loads(base.RECEIPT.read_text('utf-8')) if base.RECEIPT.exists() else {}
CEO = 'ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
FIN = 'ea2e2fe3-f9db-479d-9939-42f847ba3a79'
HR = '502c2f64-4b60-44b8-8514-ea88d20aa17a'
READ = ['ADMIN', 'FINANCE_OPERATOR', 'FINANCE_REVIEW', 'PEOPLE_EXECUTIVE']
WRITE = ['ADMIN', 'FINANCE_OPERATOR']
REVIEW = ['ADMIN', 'FINANCE_REVIEW']
sessions = {}

def persist():
    FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), 'utf-8')

def rid(key):
    if key not in state['requests']:
        state['requests'][key] = str(uuid.uuid4()); persist()
    return state['requests'][key]

def login(user):
    if user not in sessions:
        if user.startswith('demo_'): smoke.credentials[user] = 'admin'
        sessions[user] = smoke.login(user)
    return sessions[user]

def req(method, path, body=None, user='admin'):
    r = smoke.call(login(user), method, '/api'+path, **({'json':body} if body is not None else {}))
    if r.status_code != 200: raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:700]}')
    return r.json() if r.content else None

def field(key, label, type='money', required=True, width=1, options=None, expression=None):
    f = dict(key=key, label=label, type=type, required=required, width=width, options=options or [])
    if expression: f['calculation'] = dict(op='EXPRESSION', expression=expression, scale=2)
    return f

def definitions():
    common = [field('title','核对单名称','text',width=3), field('company','核算主体','text'), field('currency','币种','select',options=['CNY'])]
    tail = [field('basis','取数依据与复核说明','textarea',width=3), field('attachments','核对资料','attachment',False,3)]
    profit = common + [field('period','会计期间（月首日）','date'),field('business_line','业务板块','select',options=['PD 快充','GaN 快充','工控电源'])]
    profit += [field(k,l) for k,l in [('revenue','营业收入（不含税）'),('operating_cost','营业成本'),('selling_expense','销售费用'),('admin_expense','管理费用'),('research_expense','研发费用'),('finance_expense','财务费用'),('other_income','其他收益'),('income_tax','所得税费用')]]
    profit += [field('period_expense','期间费用','number',False,expression='selling_expense + admin_expense + research_expense + finance_expense'),field('gross_profit','毛利','number',False,expression='revenue - operating_cost'),field('net_profit','净利润','number',False,expression='revenue - operating_cost - selling_expense - admin_expense - research_expense - finance_expense + other_income - income_tax')] + tail
    position = common + [field('as_of','报表时点','date')]
    position += [field(k,l) for k,l in [('cash','货币资金'),('receivables','应收账款'),('inventory','存货'),('other_current_assets','其他流动资产'),('noncurrent_assets','非流动资产'),('current_liabilities','流动负债'),('noncurrent_liabilities','非流动负债')]]
    position += [field('assets','资产合计','number',False,expression='cash + receivables + inventory + other_current_assets + noncurrent_assets'),field('liabilities','负债合计','number',False,expression='current_liabilities + noncurrent_liabilities'),field('equity','所有者权益','number',False,expression='cash + receivables + inventory + other_current_assets + noncurrent_assets - current_liabilities - noncurrent_liabilities')] + tail
    specs = [('fin_profit','经营损益核对',profit,['company','period','business_line'],['period','business_line','revenue','operating_cost','gross_profit','net_profit'],'period'),('fin_position','资产负债与资金快照',position,['company','as_of'],['as_of','company','cash','assets','liabilities','equity'],'as_of')]
    models, flows = [], []
    for mid,name,fields,unique,columns,date in specs:
        schema = dict(titleField='title',columns=3,fields=fields,
            presentation=dict(columns=3,density='comfortable',rules=[]),
            view=dict(columns=[dict(field=k,width=160) for k in columns],filters=['company',date],sort='updated_at',direction='DESC'),
            constraints=[dict(id='unique_report',type='UNIQUE',fields=unique,message='同一核算主体、期间与业务口径不能重复登记')],
            workspace=dict(eyebrow='财务管理 / 经营报表',subtitle='财务录入、审批复核，门户按已批准业务记录汇总',createLabel='新增核对单',workflowId=mid+'_review',summaryFields=columns,
                sourceNotice='人工财务核对台账；当前演示资料明确标注，不代表金蝶同步、凭证过账或正式财务报表。',
                metrics=[dict(id='count',op='COUNT',unit='份',label='授权核对单',source='SELF')],relations=[],views=[dict(id='main',name=name,type='LIST',columns=columns)]))
        models.append(dict(id=mid,name=name,description='通过通用建模与审批配置维护，供财务门户和 CEO 同源取数。',schema=schema))
        flow = dict(modelId=mid,modelVersion=1,nodes=[dict(id='nfinance_review',name='财务复核',approver=dict(type='ROLE',id='FINANCE_REVIEW',includeDescendants=False),approverPolicy=dict(self='EXCLUDE'),fields={f['key']:'READ' for f in fields},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],approvalMode='ANY')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
        flows.append(dict(id=mid+'_review',name=name+'审批',definition=flow))
    return dict(models=models,flows=flows)

def category(kind, name, parent=None):
    key = f'category:{kind}:{name}'
    if key in base.state: return base.state[key]
    items = base.request('GET','/admin/engine-categories/'+kind+'?pageSize=1000'+('&parentId='+parent if parent else ''))['items']
    c = next((x for x in items if x['name']==name and x.get('parentId')==parent),None)
    if not c: c = base.request('POST','/admin/engine-categories/'+kind,dict(name=name,parentId=parent,sortOrder=50,description='财务经营核对配置'))
    base.state[key] = c['id']; base.persist(); return c['id']

def definition(kind, item, cid):
    key = kind+':'+item['id']; prop = 'schema' if kind=='models' else 'definition'
    desired = base.fingerprint(item)
    old = base.request('GET','/admin/'+kind+'/'+item['id'],missing=True)
    if old:
        prior = base.state.get(key)
        if not prior or prior['desired']!=desired or prior['actual']!=base.fingerprint(old[prop]):
            raise RuntimeError('Existing configuration preserved; review before update: '+key)
    else:
        old = base.request('POST','/admin/'+kind,{**item,'categoryId':cid})
        base.state[key] = dict(desired=desired,actual=base.fingerprint(old[prop]));base.persist()
    if not old['published_version']: old = base.request('POST','/admin/'+kind+'/'+item['id']+'/publish',{'version':old['version']})
    return old

def menu(key, name, page, parent, sort, icon):
    tag = 'menu:'+key
    if tag in base.state: return base.state[tag]
    m = base.request('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=parent,pageKey=page,icon=icon,sortOrder=sort,enabled=True,minLevel=0,description='财务管理 · 配置经营报表'))
    base.state[tag] = m['id'];base.persist();base.grant(m['id'],READ,True);return m['id']

def install():
    base.a = login('admin')
    roles = base.request('GET','/admin/roles')
    for code,name in [('FINANCE_OPERATOR','经营财务维护'),('FINANCE_REVIEW','经营财务复核')]:
        if not any(x['code']==code for x in roles): base.request('POST','/admin/roles',dict(code=code,name=name,description='经营财务核对；与工资核算职责独立。'))
    cats = {k:category(k,'经营报表',category(k,'财务管理')) for k in ['models','flows']}
    m = definitions()
    manifest = ROOT/'configurations/finance-reporting/manifest.json';manifest.parent.mkdir(parents=True,exist_ok=True)
    manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf-8')
    for item in m['models']: definition('models',item,cats['models'])
    for item in m['flows']: definition('flow-designs',item,cats['flows'])
    for perm in ['records:read','directory:select','portals:read','workflow:read']: base.grant(perm,READ)
    for perm in ['records:write','workflow:start']: base.grant(perm,WRITE)
    for perm in ['workflow:approve','workflow:tasks']: base.grant(perm,REVIEW)
    root = 'menu:custom:aaf21a6427174383b755867f915a6f84'
    base.grant(root,READ)
    parent = menu('reports','经营报表','workspace',root,60,'chart')
    for index,item in enumerate(m['models']):
        mid = item['id']
        for op,roles in [('read',READ),('create',WRITE),('edit',WRITE),('delete',WRITE)]: base.grant('model:'+mid+':'+op,roles,True)
        base.scope(mid,'read','ALL',READ);base.scope(mid,'edit','ALL',WRITE)
        base.grant('flow:'+mid+'_review:start',WRITE,True)
        menu(mid,item['name'],'model:'+mid,parent,index*10,'chart' if index==0 else 'wallet')
    for username,role in [('demo_finance','FINANCE_OPERATOR'),('demo_manager','FINANCE_REVIEW')]:
        key = 'role:'+username+':'+role
        if state['operations'].get(key): continue
        current = next(x for x in req('GET','/admin/users') if x['username']==username)
        req('PUT','/admin/access/users/'+username,dict(version=current['version'],orgId=current['orgId'],securityLevel=current['securityLevel'],roles=list(dict.fromkeys(current['roleIds']+[role])),positions=current['positionIds']))
        state['operations'][key]=True;persist()
    print('Installed two finance ledgers, reviews, menus and scoped roles.',flush=True)

def create(key, mid, data, user='demo_finance'):
    if key in state['objects']: return req('GET','/models/'+mid+'/records/'+state['objects'][key]['id'],user=user)
    r = req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=rid(key),data=data,draft=False),user)
    state['objects'][key]=dict(id=r['id'],kind='model_record',modelId=mid);persist();return r

def approve(key, mid, record, user='demo_finance', reviewer='demo_manager', flow=None):
    runkey = key+':review'
    if runkey not in state['objects']:
        f = next(x for x in req('GET',f'/flows/catalog?modelId={mid}&modelVersion=1',user=user) if x['id']==(flow or mid+'_review'))
        run = req('POST','/flows/runs',dict(workflowId=f['id'],workflowVersion=f['version'],workflowRevision=f.get('revision'),recordId=record['id'],recordVersion=record['version'],requestId=rid(runkey)),user)
        state['objects'][runkey]=dict(id=run['id'],kind='workflow_run',modelId=mid,recordId=record['id']);persist()
    path='/flows/runs/'+state['objects'][runkey]['id']
    for _ in range(6):
        r=req('GET',path,user=user)
        if r['status']!='PENDING': break
        d=req('GET',path,user=reviewer)
        req('POST',path+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment=TAG+'：演示业务复核，数据为模拟，不作实际经营依据。',patch={}),reviewer)
    assert req('GET',path,user=user)['status']=='APPROVED'
    return req('GET','/models/'+mid+'/records/'+record['id'],user=user)

def seed():
    company='芯华超演示核算主体'
    basis=TAG+'：模拟财务按月核对数据，CNY、不含税、非金蝶同步；经审批后供门户汇总。'
    for month in range(5,11):
        for index,line in enumerate(['PD 快充','GaN 快充','工控电源']):
            revenue=[480000,620000,350000][index]+(month-5)*[28000,46000,21000][index]
            cost=round(revenue*[.71,.64,.68][index],2)
            data=dict(title=f'【演示】2026-{month:02d} {line}损益核对',company=company,currency='CNY',period=f'2026-{month:02d}-01',business_line=line,revenue=revenue,operating_cost=cost,selling_expense=12000+index*3000,admin_expense=16000+index*2000,research_expense=26000+index*8000,finance_expense=3500+index*500,other_income=3000,income_tax=9000+index*2000,basis=basis)
            key=f'profit:{month}:{index}';r=create(key,'fin_profit',data);approve(key,'fin_profit',r)
        day=30 if month==10 else calendar.monthrange(2026,month)[1]
        data=dict(title=f'【演示】2026-{month:02d} 资产负债与资金核对',company=company,currency='CNY',as_of=f'2026-{month:02d}-{day:02d}',cash=1350000+(month-5)*120000,receivables=1900000+(month-5)*85000,inventory=2200000-(month-5)*40000,other_current_assets=250000,noncurrent_assets=4200000+(month-5)*30000,current_liabilities=2900000-(month-5)*50000,noncurrent_liabilities=1800000,basis=basis)
        key=f'position:{month}';r=create(key,'fin_position',data);approve(key,'fin_position',r)
        print('Finance entries and reviews completed: 2026-'+str(month),flush=True)

def performance():
    """HR submits its own labelled monthly evaluations through the existing review."""
    old=json.loads((ROOT/'.local/system-demo-20261030.json').read_text('utf-8'))
    for i,name in enumerate(['sales','engineer','store','buyer','quality','hr','finance']):
        original=old['objects']['performance:'+name]['id'];key='hr-reviewed:'+name
        r=req('GET','/models/hr_performance/records/'+original,user='demo_hr')
        score=84+i*2
        data={**r['data'],'title':'【演示】2026-09 '+r['data']['person']['label']+'绩效复核','period':'2026-09','total_score':score,'grade':'A' if score>=90 else 'B','targets':[dict(target='岗位任务交付',weight=60,score=score,evidence='演示任务记录'),dict(target='质量与协作',weight=40,score=score,evidence='演示复核记录')],'review':TAG+'：人事填报、管理人员复核的模拟绩效；不代表真实员工考核。'}
        r=create(key,'hr_performance',data,user='demo_hr')
        approve(key,'hr_performance',r,user='demo_hr',flow='hr_performance_approval')
    print('Seven HR-created performance evaluations reviewed.',flush=True)

def metric(id,label,mid,field,domain='finance',ag='sum',second='',snapshot=False,unit='元',**kw):
    return dict(id=id,label=label,domain=domain,sourceType='model',sourceId=mid,schemaVersion=1,aggregation=ag,valueField=field,secondField=second,dateField='as_of' if snapshot else 'period',timeMode='snapshot' if snapshot else 'period',snapshotMode='latest' if snapshot else 'all',snapshotGroupField='company' if snapshot else '',statuses=['APPROVED'],currency='CNY',unit=unit,precision=2,target=None,warning=None,direction='higher',description=('财务管理 → 资产负债与资金快照；截至结束日按核算主体取最新已复核报表。' if snapshot else '财务管理 → 经营损益核对；按会计期间合计已复核数据，CNY、不含税。')+' 当前含明确标记的虚构演示记录，可打开来源核对。',**kw)

def bindings():
    d={}
    for id,label,f,domain in [('revenue','营业收入','revenue','finance'),('cost','营业成本','operating_cost','cost'),('gross_profit','毛利','gross_profit','profit'),('net_profit','净利润','net_profit','profit'),('expense','期间费用','period_expense','cost'),('research_spend','研发费用','research_expense','research')]:d[id]=metric(id,label,'fin_profit',f,domain)
    d['gross_margin']=metric('gross_margin','毛利率','fin_profit','revenue','profit','margin','operating_cost',unit='%')
    for id,label in [('assets','资产合计'),('liabilities','负债合计'),('cash','货币资金'),('receivables','报表应收余额')]:d[id]=metric(id,label,'fin_position',id,'assets' if id in ['assets','liabilities'] else 'finance',snapshot=True)
    d['debt_ratio']=metric('debt_ratio','资产负债率','fin_position','liabilities','assets','ratio','assets',snapshot=True,unit='%')
    d['labor_cost']=dict(metric('labor_cost','已核算人工成本','pay_calculation','company_cost','salary'),schemaVersion=2,dateField='@created',description='财务管理 → 工资核算明细；已批准核算记录的公司成本合计，按记录创建日期统计；不是全部期间费用。')
    return d

def publish(pid, c, baseline):
    key='portal:'+pid
    current=req('GET','/admin/portals/'+pid)
    if state['operations'].get(key):
        if base.fingerprint(current['configuration'])!=state['operations'][key]['fingerprint']:raise RuntimeError('Portal changed after installation; preserved '+pid)
        return current
    if base.fingerprint(current['configuration'])!=base.fingerprint(baseline['configuration']):raise RuntimeError('Portal changed since backup; preserved '+pid)
    saved=req('PUT','/admin/portals/'+pid,dict(version=current['version'],configuration=c))
    saved=req('POST','/admin/portals/'+pid+'/publish',{'version':saved['version']})
    state['operations'][key]=dict(version=saved['publishedVersion'],fingerprint=base.fingerprint(saved['configuration']));persist();return saved

def portals():
    before=json.loads((ROOT/'.local/portal-business-linkage-before.json').read_text('utf-8'))
    mapped=bindings();c=deepcopy(before[CEO]['configuration'])
    for w in c['widgets']:
        for i,m in enumerate(w.get('analysis',{}).get('metrics',[])):
            if m['id'] in mapped:
                v=deepcopy(mapped[m['id']]);v.update(target=m.get('target'),warning=m.get('warning'),direction=m.get('direction','higher'));w['analysis']['metrics'][i]=v
        if w['id']=='cost_mix':w['title']='期间费用 · 业务板块';w['analysis']['dimension']='business_line'
        if w['id']=='performance_rank':w['analysis']['dimension']='person'
    publish(CEO,c,before[CEO])
    c=deepcopy(before[FIN]['configuration'])
    c['audience'] += [dict(type='ROLE',id=r,descendants=False,minLevel=0,maxLevel=100) for r in ['FINANCE_OPERATOR','FINANCE_REVIEW'] if not any(a.get('id')==r for a in c['audience'])]
    def widget(id,type,title,span=12,metrics=None,**extra):
        return dict(id=id,type=type,title=title,span=span,pageId='reports',mobileVisible=True,desktopVisible=True,mobileOrder=len(c['widgets']),**({'analysis':dict(metrics=metrics,dimension='business_line',chart='area',accent='#3563e9')} if metrics else {}),**extra)
    c['pages'].append(dict(id='reports',title='经营报表'))
    for id,type,title,keys,span in [('financial_kpis','kpi','经营损益',['revenue','cost','gross_profit','gross_margin','net_profit','cash'],12),('financial_revenue','trend','营业收入趋势',['revenue'],7),('financial_expense','composition','期间费用 · 业务板块',['expense'],5),('financial_balance','kpi','资产负债与资金',['assets','liabilities','debt_ratio','receivables'],12)]:
        c['widgets'].append(widget(id,type,title,span,[deepcopy(mapped[k]) for k in keys]))
    for mid,title in [('fin_profit','经营损益核对'),('fin_position','资产负债与资金快照')]:c['widgets'].append(widget(mid+'_records','records',title,6,sourceId=mid))
    publish(FIN,c,before[FIN])
    print('CEO and finance published with shared business sources; other portals preserved.',flush=True)

def main():
    action=sys.argv[1] if len(sys.argv)>1 else 'inspect'
    if action=='install':install()
    elif action=='seed':seed()
    elif action=='portals':portals()
    elif action=='performance':performance()
    elif action=='inspect':print(json.dumps(state,ensure_ascii=False,indent=2))
    else:raise ValueError(action)

if __name__=='__main__':main()
