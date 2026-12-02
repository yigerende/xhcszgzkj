"""Actual API lifecycle and scoring integrity, exact-ID disposable business fixtures.

Uses an existing customer/document only as references. Never changes their data,
global policy or service processes. Accounts created here are disabled in finally.
"""
import json,uuid,secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from smoke import ROOT,login,call,client
from fixture_cleanup import FixtureCleanup

OUT=ROOT/'docs/verification/research-optimization-20261110'
OUT.mkdir(parents=True,exist_ok=True)
checks=[];a=None;fixtures=FixtureCleanup();users=[]
tag='RD-VERIFY-'+uuid.uuid4().hex[:10]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    (OUT/'api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
    print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    assert ok,name
def req(method,path,body=None,s=None,expected=200):
    r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
    if r.status_code!=expected:raise AssertionError(f'{method} {path}: {r.status_code} {r.text[:700]}')
    return r.json() if r.content else {}
def create(mid,data,s=None):
    v=req('GET','/models/'+mid,s=s)['version']
    r=req('POST',f'/models/{mid}/records',dict(schemaVersion=v,requestId=str(uuid.uuid4()),data=data),s)
    fixtures.register('records',r['id']);return r
def detail(mid,r,s=None):return req('GET',f'/models/{mid}/records/{r["id"]}',s=s)
def edit(mid,r,patch,s=None):
    r=detail(mid,r,s);return req('PUT',f'/models/{mid}/records/{r["id"]}',dict(version=r['version'],data={**r['data'],**patch}),s)
def act(mid,r,id,s=None):
    r=detail(mid,r,s);opts=req('GET',f'/models/{mid}/records/{r["id"]}/actions',s=s);opt=next(x for x in opts if x['id']==id)
    req('POST',f'/models/{mid}/records/{r["id"]}/actions/{id}',dict(actionVersion=opt['version'],recordVersion=r['version'],requestId=str(uuid.uuid4())),s)
    return detail(mid,r,s)
def denied_edit(mid,r,patch,name,s=None):
    r=detail(mid,r,s);out=call(s or a,'PUT',f'/api/models/{mid}/records/{r["id"]}',json=dict(version=r['version'],data={**r['data'],**patch}))
    check(name,out.status_code in [400,403,409])
def deny_create(mid,data,name,s=None):
    v=req('GET','/models/'+mid,s=s)['version'];r=call(s or a,'POST',f'/api/models/{mid}/records',json=dict(schemaVersion=v,requestId=str(uuid.uuid4()),data=data))
    if r.status_code==200:fixtures.register('records',r.json()['id'])
    check(name,r.status_code in [400,403,409])
def person(id):return dict(id=id,label=id)
def ref(r):return dict(id=r['id'],label=r.get('title',r.get('name',r.get('data',{}).get('title','验收记录'))))
def new_user():
    id='rdv_'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(22)
    req('POST','/admin/users',dict(username=id,displayName=tag+' 工程师',orgId='example',securityLevel=30,roles=['EMPLOYEE','RD_MEMBER'],positions=[],password=password));users.append(id)
    (OUT/'fixture-accounts.json').write_text(json.dumps(users),'utf-8')
    s=client();csrf=call(s,'GET','/api/auth/csrf').json()
    out=call(s,'POST','/api/auth/login',data={'username':id,'password':password},headers={csrf['headerName']:csrf['token']});assert out.status_code==200
    csrf=call(s,'GET','/api/auth/csrf').json();s.headers[csrf['headerName']]=csrf['token'];return id,s
def main():
    global a
    a=login('admin');uid,e=new_user()
    old=json.loads((ROOT/'.local/research-optimization-20261110/before.json').read_text('utf-8'))
    for mid,b in old['models'].items():
        release=req('GET',f'/admin/models/{mid}/versions/{b["published_version"]}')
        check('Historical release preserved '+mid,release['schema']==b['schema'])
    customer=req('GET','/crm/records/customers?pageSize=10')['items'][0]
    doc=req('GET','/documents?pageSize=10')['items'][0]
    dr={**ref(doc),'revision':doc['revision']}
    rule_data=dict(title=tag+' 规则',rule_code=tag,work_type='从零到一',power='20W',protocol='PD3.0',task_type='原理图',base_points=10,basis='仅临时验收分值，不代表公司正式制度',effective_on='2026-11-10',status='待确认')
    rule=create('rd_score_rule',rule_data)
    denied_edit('rd_score_rule',rule,{'status':'已确认'},'Rule status requires audited action')
    rule=act('rd_score_rule',rule,'rd_rule_confirm')
    check('Rule confirmation records actor',rule['data']['confirmed_by']['id']=='admin')
    denied_edit('rd_score_rule',rule,{'base_points':99},'Confirmed rule immutable')
    deny_create('rd_score_rule',rule_data,'Duplicate rule version rejected')
    data=dict(title=tag+' PD20W',customer=ref(customer),priority='正常项目',work_type='从零到一',manager=person('admin'),power='20W',protocol='PD3.0',application='充电适配器',chip_platform='临时测试平台',input_spec='AC 90–264V',output_spec='20W',target_requirements='仅用于临时验证',plan_start='2026-11-10',plan_end='2026-11-20',requirements='按既定任务交付与验收',selected_tasks=[dict(name=tag+' 原理图',task_type='原理图',assignee=person(uid),reviewer=person('admin'),plan_start='2026-11-10',plan_end='2026-11-15',estimated_hours=8,acceptance='交付固定文档版本并完成评审')])
    application=create('rd_request',data)
    flow=req('GET','/flows/catalog?modelId=rd_request&modelVersion=3');fv=next(x['version'] for x in flow if x['id']=='rd_initiation')
    run=req('POST','/flows/runs',dict(workflowId='rd_initiation',workflowVersion=fv,recordId=application['id'],recordVersion=application['version'],requestId=str(uuid.uuid4())));fixtures.register('runs',run['id'])
    run=req('GET','/flows/runs/'+run['id'])
    req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='研发优化临时验收',patch={}))
    projects=req('GET','/models/rd_project/workspaces/main/records?q='+tag)['items']
    for r in projects:fixtures.register('records',r['id'])
    check('One approval creates exactly one project',len(projects)==1)
    project=projects[0]
    tasks=req('GET',f'/models/rd_project/records/{project["id"]}/relations/tasks')['items']
    for r in tasks:fixtures.register('records',r['id'])
    check('Only selected task created',len(tasks)==1 and tasks[0]['data']['task_type']=='原理图')
    task=detail('rd_task',tasks[0]);project=detail('rd_project',project)
    check('Industry dimensions propagate to project and task',all(task['data'][k]==data[k] and project['data'][k]==data[k] for k in ['work_type','power','protocol']))
    task=edit('rd_task',task,{'score_state':'已定标','score_rule':ref(rule),'points_budget':999})
    check('Server derives standard points; forged value ignored',task['data']['points_budget']==10)
    wrong=create('rd_score_rule',{**rule_data,'title':tag+' 不匹配规则','rule_code':tag+'-wrong','power':'65W'})
    wrong=act('rd_score_rule',wrong,'rd_rule_confirm')
    denied_edit('rd_task',task,{'score_rule':ref(wrong)},'Mismatched power rule rejected')
    denied_edit('rd_task',task,{'score_state':'待定标'},'Engineer cannot change scoring decision',e)
    claim=dict(title=tag+' 积分',task=ref(task),person=person(uid),awarded_points=6,contribution='验收测试贡献说明',status='待确认')
    deny_create('rd_score',claim,'Unaccepted task cannot allocate points')
    task=act('rd_task',task,'rd_task_ready_r3');task=act('rd_task',task,'rd_task_start_r3',e)
    hdata=dict(title=tag+' 工时',project=ref(project),task=ref(task),person=person(uid),work_date='2026-11-10',hours=2.5,work_kind='首次开发',work_note='原理图设计与核查',status='待确认')
    h=create('rd_hours',hdata,e)
    h=act('rd_hours',h,'rd_hours_confirm_v2_r3')
    denied_edit('rd_hours',h,{'hours':4},'Confirmed hours immutable even for manager')
    task=edit('rd_task',task,{'document':dr,'delivery_note':'测试交付固定文档版本'})
    delivery=create('rd_delivery',dict(title=tag+' 交付',project=ref(project),task=ref(task),document=dr,revision_note='临时验证，未修改原文件',submitted_by=person(uid),delivered_on='2026-11-10',deliverable_type='原理图',acceptance_note='评审记录与电路核查'))
    task=act('rd_task',task,'rd_task_submit_r3');task=act('rd_task',task,'rd_task_accept_r3')
    score=create('rd_score',claim)
    check('Score derives project and budget',score['data']['project']['id']==project['id'] and score['data']['points_budget']==10)
    deny_create('rd_score',claim,'Same task and person cannot receive duplicate points')
    version=req('GET','/models/rd_score')['version']
    bodies=[dict(schemaVersion=version,requestId=str(uuid.uuid4()),data={**claim,'person':person(p),'awarded_points':4}) for p in ['admin','employee']]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda body:call(a,'POST','/api/models/rd_score/records',json=body),bodies))
    for r in results:
        if r.status_code==200:fixtures.register('records',r.json()['id'])
    check('Concurrent allocations cannot exceed one task budget',sorted(r.status_code for r in results)[0]==200 and sum(r.status_code==200 for r in results)==1 and all(r.status_code in [200,400,409] for r in results))
    score=act('rd_score',score,'rd_score_confirm')
    denied_edit('rd_score',score,{'awarded_points':7},'Confirmed score cannot be overwritten')
    check('Engineer can read own score',detail('rd_score',score,e)['data']['awarded_points']==6)
    other=next(r.json() for r in results if r.status_code==200)
    denied=call(e,'GET',f'/api/models/rd_score/records/{other["id"]}')
    check('Engineer cannot read other persons score',denied.status_code in [403,404])
    validation=create('rd_validation',dict(title=tag+' 客户反馈',project=ref(project),owner=person('admin'),feedback_on='2026-11-10',result='客户采用',feedback='仅测试客户验证路径',next_action='确认试产批次',next_date='2026-11-20',status='待确认'))
    validation=act('rd_validation',validation,'rd_validation_confirm')
    check('Customer feedback derives exact CRM customer',validation['data']['customer']['id']==customer['id'])
    metrics=req('GET',f'/models/rd_project/records/{project["id"]}/metrics')['items']
    check('Project confirmed hours from actual records',next(x for x in metrics if x['id']=='hours')['value']==2.5)
    check('Project counts confirmed points only',next(x for x in metrics if x['id']=='points')['value']==6)
    check('Financial sources remain explicitly disconnected',next(x for x in metrics if x['id']=='sales')['status']=='WAITING_SOURCE')
    for mid in ['rd_project','rd_task','rd_hours','rd_score_rule','rd_score','rd_validation']:
        r=req('GET',f'/models/{mid}/workspaces/main/records')
        check(mid+' defaults to real 10-row pagination',r['pageSize']==10 and len(r['items'])<=10)
    for size in [10,50,100,1000]:
        r=req('GET','/models/rd_score/workspaces/main/records?pageSize='+str(size));check('Score pagination '+str(size),r['pageSize']==size and len(r['items'])<=size)
    pid=old['researchPortal']['id']
    for wid in ['rd_current','rd_type_mix','rd_outcome_mix','rd_person_hours','rd_hour_mix']:
        r=req('GET',f'/portal/{pid}/analytics/{wid}?from=2026-11-01&to=2026-11-30&pageSize=10')
        check('Portal widget reads valid live sources '+wid,all(x['status'] not in ['INVALID','DENIED'] for x in r['metrics']))
    (OUT/'verified-fixture-ids.json').write_text(json.dumps(dict(run=run['id'],project=project['id'],task=task['id'],hours=h['id'],score=score['id']),indent=2),'utf-8')
if __name__=='__main__':
    try:main()
    finally:
        try:fixtures.cleanup()
        finally:
            for id in users:
                u=next(x for x in req('GET','/admin/users') if x['username']==id)
                req('PUT','/admin/users/'+id+'/state',dict(version=u['version'],enabled=False))
            (OUT/'fixture-cleanup.json').write_text(json.dumps(dict(manifest=str(fixtures.path),accountsDisabled=users),indent=2),'utf-8')
