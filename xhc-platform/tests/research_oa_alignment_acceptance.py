"""Real approval/field propagation, navigation and authorization regression.
Temporary business IDs are recorded immediately and cleaned in finally.
"""
import json,sys,uuid
from pathlib import Path
from copy import deepcopy
from smoke import login,call,ROOT
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity
OUT=ROOT/'docs/verification/research-oa-alignment-20261110'
OUT.mkdir(parents=True,exist_ok=True)
checks=[];fixtures=FixtureCleanup();a=None
tag='RDALIGN-'+uuid.uuid4().hex[:8]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
    print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def req(method,path,body=None,s=None):
    r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}));r.encoding='utf-8'
    assert r.status_code==200,(path,r.status_code,r.text[:800]);return r.json() if r.content else None
def create(mid,data,s=None):
    v=req('GET','/models/'+mid,s=s)['version']
    out=req('POST','/models/'+mid+'/records',dict(schemaVersion=v,requestId=str(uuid.uuid4()),data=data),s)
    fixtures.register('records',out['id']);return out
def ref(r):return dict(id=r['id'],label=r.get('title',r.get('name','测试记录')))
def detail(mid,r,s=None):return req('GET',f'/models/{mid}/records/{r["id"]}',s=s)
def edit(mid,r,patch,s=None):
    old=detail(mid,r,s);return req('PUT',f'/models/{mid}/records/{r["id"]}',dict(version=old['version'],data={**old['data'],**patch}),s)
def action(mid,r,name,s=None):
    old=detail(mid,r,s);opts=req('GET',f'/models/{mid}/records/{r["id"]}/actions',s=s);op=next(x for x in opts if x['name']==name)
    req('POST',f'/models/{mid}/records/{r["id"]}/actions/{op["id"]}',dict(actionVersion=op['version'],recordVersion=old['version'],requestId=str(uuid.uuid4())),s)
    return detail(mid,r,s)
def person(uid):return dict(id=uid,label=uid)

def main():
    global a
    a=login('admin')
    before=json.loads((ROOT/'.local/rd-oa-20261110/current-before.json').read_text('utf-8'))
    receipt=json.loads((ROOT/'.local/rd-oa-20261110/install-receipt.json').read_text('utf-8'))
    for mid,m in before['models'].items():
        old=req('GET',f'/admin/models/{mid}/versions/{m["published_version"]}')
        check('Historical release preserved '+mid,old['schema']==m['schema'])
        check('Single navigation configured '+mid,req('GET','/models/'+mid)['schema']['workspace']['appearance']['showViewTabs'] is False)
    menus=req('GET','/admin/menus');root=next(m for m in menus if m['name']=='研发管理' and m['parentId'] is None)
    top=sorted([m for m in menus if m['parentId']==root['id']],key=lambda m:m['sortOrder'])
    check('Five directories and restricted global view', [m['name'] for m in top]==['项目管理','任务执行','资料与变更','积分管理','基础配置','全局项目管理'])
    check('Directories have no duplicate landing route',all(m['path'] is None and m['pageKey'] is None for m in top[:-1]))
    for old in before['menus']:
        if old['pageKey'] and 'rd_' in old['pageKey'] and old['pageKey']!='model-view:rd_score:main':
            now=next(m for m in menus if m['id']==old['id']);check('Existing menu route preserved '+old['name'],now['path']==old['path'] and now['pageKey']==old['pageKey'])
    # The source has one duplicate power label; normalize only the vocabulary.
    for mid,count in [('rd_power',47),('rd_protocol',9),('rd_product_line',17),('rd_solution_family',17)]:
        out=req('GET',f'/models/{mid}/workspaces/main/records');check('Formal vocabulary '+mid,out['total']==count and out['pageSize']==10 and len(out['items'])<=10)
    for size in [10,50,100,1000]:
        r=req('GET','/models/rd_power/workspaces/main/records?pageSize='+str(size));check('Real pagination '+str(size),r['pageSize']==size and len(r['items'])==min(size,47))
    powers=req('GET','/models/rd_power/records?pageSize=100')['items'];protocols=req('GET','/models/rd_protocol/records?pageSize=100')['items']
    power=next(x for x in powers if x['title']=='PD20W');protocol=next(x for x in protocols if x['title']=='1C')
    customer=req('GET','/crm/records/customers?pageSize=10')['items'][0]
    doc=req('GET','/documents?pageSize=10')['items'][0];docref={**ref(doc),'revision':doc['revision']}
    with employee_identity(a,['EMPLOYEE','RD_MEMBER']) as (uid,engineer):
        with employee_identity(a,['EMPLOYEE']) as (_,outsider):
            check('Unrelated employee cannot open R&D data',call(outsider,'GET','/api/models/rd_project/workspaces/main').status_code in [403,404])
        data=dict(title=tag+' 电源项目',customer=ref(customer),manager=person('admin'),sales=person('admin'),work_type='从零到一',priority='加急插单',urgent_reason='临时验收，测试结束清理',urgency='特急',power_choice=ref(power),protocol_choice=ref(protocol),power='待带出',protocol='待带出',internal_code=tag,customer_code='VERIFY',plan_start='2026-11-10',plan_end='2026-11-20',insert_start='2026-11-10T09:00',insert_end='2026-11-11T10:00',requirements='验收通过后只创建选中的两项任务',input_spec='90–264VAC',output_spec='20W',pdo_5v=['5V3A'],pdo_9v=['9V2.22A'],pps_spec='3.3–11V / 2A',pwm_model='VERIFY-PWM',protocol_model='VERIFY-PD',required_chip_roles=['主控','协议'],monthly_potential=10,selected_tasks=[dict(name=tag+' '+name,task_type=name,assignee=person(uid),reviewer=person('admin'),plan_start='2026-11-10',plan_end='2026-11-15',estimated_hours=4,acceptance='提供固定版本文档与验收说明') for name in ['原理图','Layout']])
        invalid=deepcopy(data);invalid['insert_end']='2026-11-09T08:00'
        r=call(a,'POST','/api/models/rd_request/records',json=dict(schemaVersion=4,requestId=str(uuid.uuid4()),data=invalid))
        if r.status_code==200:fixtures.register('records',r.json()['id'])
        check('Server rejects reversed insertion dates',r.status_code==400)
        application=create('rd_request',data)
        check('Dictionary reference fills readable specification',application['data']['power']=='PD20W' and application['data']['protocol']=='1C')
        flow=req('GET','/admin/flow-designs/rd_initiation')
        run=req('POST','/flows/runs',dict(workflowId='rd_initiation',workflowVersion=flow['published_version'],recordId=application['id'],recordVersion=application['version'],requestId=str(uuid.uuid4())))
        fixtures.register('runs',run['id']);run=req('GET','/flows/runs/'+run['id'])
        req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='临时配置链路验收',patch={}))
        projects=req('GET','/models/rd_project/workspaces/main/records?q='+tag)['items']
        for x in projects:fixtures.register('records',x['id'])
        check('Approval creates exactly one project',len(projects)==1)
        project=detail('rd_project',projects[0]);tasks=req('GET',f'/models/rd_project/records/{project["id"]}/relations/tasks')['items']
        for x in tasks:fixtures.register('records',x['id'])
        check('Only selected tasks are created',len(tasks)==2 and {x['data']['task_type'] for x in tasks}=={'原理图','Layout'})
        check('Technical specifications survive approval transfer',all(project['data'][k]==application['data'][k] for k in ['internal_code','customer_code','urgency','insert_start','insert_end','power_choice','protocol_choice','pdo_5v','pdo_9v','pps_spec','pwm_model','protocol_model','required_chip_roles','monthly_potential']))
        task=detail('rd_task',next(x for x in tasks if x['data']['task_type']=='原理图'))
        check('Task inherits project technical context',all(task['data'][k]==project['data'][k] for k in ['internal_code','power','protocol','pwm_model','protocol_model','insert_start','insert_end']))
        rule=create('rd_score_rule',dict(title=tag+' 规则',rule_code=tag,work_type='从零到一',power='PD20W',protocol='1C',task_type='原理图',base_points=10,basis='临时测试，非公司正式分值',effective_on='2026-11-10',status='待确认'))
        rule=action('rd_score_rule',rule,'确认积分规则')
        task=edit('rd_task',task,dict(score_state='已定标',score_rule=ref(rule),points_budget=999))
        check('Four-dimensional points remain server derived',task['data']['points_budget']==10)
        task=action('rd_task',task,'确认分配');task=action('rd_task',task,'开始任务',engineer)
        hour=create('rd_hours',dict(title=tag+' 工时',project=ref(project),task=ref(task),person=person(uid),work_date='2026-11-10',hours=2.5,work_kind='首次开发',work_note='临时验证实际投入',status='待确认'),engineer)
        hour=action('rd_hours',hour,'确认工时')
        task=edit('rd_task',task,dict(document=docref,delivery_note='固定文档版本验收'))
        task=action('rd_task',task,'提交验收');task=action('rd_task',task,'验收通过')
        score=create('rd_score',dict(title=tag+' 积分',task=ref(task),person=person(uid),awarded_points=10,contribution='临时验收贡献',status='待确认'))
        score=action('rd_score',score,'复核确认积分')
        metrics=req('GET',f'/models/rd_project/records/{project["id"]}/metrics')['items']
        check('Confirmed hours and points come from business records',next(x for x in metrics if x['id']=='hours')['value']==2.5 and next(x for x in metrics if x['id']=='points')['value']==10)
        check('No invented ERP revenue',next(x for x in metrics if x['id']=='sales')['status']=='WAITING_SOURCE')
        solution=create('rd_solution',dict(title=tag+' 方案',solution_code=tag,project=ref(project),owner=person('admin'),version_label='VERIFY',status='草稿',power='PD20W',protocol='1C',pwm_model='VERIFY-PWM',input_spec='90–264VAC',output_spec='20W'))
        reuse=create('rd_request',{**data,'title':tag+' 复用','priority':'正常项目','work_type':'成熟项目','reuse_solution':ref(solution),'pwm_model':'待带出'})
        check('Reusable solution fills technical fields',reuse['data']['pwm_model']=='VERIFY-PWM')
        ps=req('GET','/portal/ffa1d6fc-8f91-4aa1-a165-47483d07f2c7/analytics/research_overview?from=2026-11-01&to=2026-11-30&pageSize=10')
        check('Portal reads current published R&D data',all(x['status'] not in ['INVALID','DENIED'] for x in ps['metrics']))
    (OUT/'fixture-cleanup.json').write_text(json.dumps(dict(manifest=str(fixtures.path),testAccountsDisabled=True),indent=2),'utf-8')

if __name__=='__main__':
    try:main()
    finally:fixtures.cleanup()
