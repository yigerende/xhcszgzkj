"""Cross-version aggregate correctness and field authorization, isolated fixtures."""
import json,uuid,sys
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity
sys.path.insert(0,str(ROOT/'configurations/research'))
from optimize_20261110 import f,ref
OUT=ROOT/'docs/verification/research-optimization-20261110'
checks=[];fx=FixtureCleanup();a=None;portal=None
def req(method,path,body=None,s=None):
    r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:700]);return r.json()
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    (OUT/'analytics-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8');assert ok,name
def grant(resource,roles):
    old=req('GET','/admin/access/resources/'+resource);r=old['resource'];return req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],version=r['version'],enabled=r['enabled'],minLevel=r['minLevel'],rules=[dict(subjectType='ROLE',subjectId=role,minLevel=0,maxLevel=100,includeDescendants=False) for role in roles]))
def main(employee_id,employee):
    global a,portal
    tag=uuid.uuid4().hex[:8]
    before=json.loads((ROOT/'.local/research-optimization-20261110/before.json').read_text('utf-8'))
    target='rdref_'+tag
    reference_model=req('POST','/admin/models',dict(id=target,name='RD-VERIFY 引用来源',description='临时验收',schema=dict(titleField='title',columns=1,fields=[f('title','名称',required=True)]),categoryId=before['models']['rd_project']['category_id']));fx.register('models',target)
    reference_model=req('POST','/admin/models/'+target+'/publish',{'version':reference_model['version']})
    customer=[]
    for i in range(2):
        name='RD-VERIFY 客户 '+str(i)
        row=req('POST','/models/'+target+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':name}));fx.register('records',row['id']);customer.append(dict(id=row['id'],name=name))
    fields=[f('title','名称',required=True),f('status','确认状态','select',True,['待确认','已确认']),f('hours','工时','number',True),f('person','人员','person',True),ref('customer','客户',target),f('start','开始','date'),f('finish','完成','date'),f('planned','计划','date'),f('phase','阶段')]
    schema=dict(titleField='title',columns=3,fields=fields)
    mid='rdana_'+tag
    m=req('POST','/admin/models',dict(id=mid,name='RD-VERIFY 门户版本汇总',description='临时验收',schema=schema,categoryId=before['models']['rd_project']['category_id']));fx.register('models',mid)
    m=req('POST','/admin/models/'+mid+'/publish',{'version':m['version']})
    def record(version,hours,status,who,index,extra=None):
        r=req('POST','/models/'+mid+'/records',dict(schemaVersion=version,requestId=str(uuid.uuid4()),data=dict(title='RD-VERIFY '+tag,status=status,hours=hours,person=dict(id=who,label=who),customer=dict(id=customer[index]['id'],label=customer[index]['name']),**(extra or {}))));fx.register('records',r['id'])
    record(1,2,'已确认','admin',0,{'phase':'取样','start':'2026-11-10','finish':'2026-11-11','planned':'2026-11-11'});record(1,98,'待确认','admin',0)
    v2=cp(schema);v2['fields'].append(f('bonus','新版本指标','number'))
    m=req('PUT','/admin/models/'+mid,dict(id=mid,name=m['name'],description='临时验收',schema=v2,version=m['version']));m=req('POST','/admin/models/'+mid+'/publish',{'version':m['version']})
    record(2,3,'已确认',employee_id,1,{'phase':'客户确认','bonus':3,'start':'2026-11-10','finish':'2026-11-13','planned':'2026-11-12'})
    for i in range(12):record(2,0,'待确认','admin',0,{'phase':'未配置阶段'+str(i)})
    grant('model:'+mid+':read',['ADMIN','EMPLOYEE'])
    sc=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL',configuration={}));grant(sc['resourceId'],['ADMIN','EMPLOYEE'])
    def metric(id,field='hours',version_scope='compatible',filters=None):
        return dict(id=id,label=id,domain='research',sourceType='model',sourceId=mid,schemaVersion=2,versionScope=version_scope,filters=filters if filters is not None else [dict(field='status',value='已确认')],aggregation='sum',valueField=field,timeMode='snapshot',dateField='@created',unit='h')
    combined=metric('combined');combined.update(scopePersonField='person',scopeNote='按工时人员归属')
    widgets=[dict(id='summary',type='kpi',title='汇总',span=12,analysis=dict(metrics=[combined,metric('exact',version_scope='exact'),metric('incompatible','bonus')])),dict(id='customer',type='ranking',title='客户',span=6,analysis=dict(dimension='customer',chart='bar',metrics=[metric('grouped')])),dict(id='people',type='ranking',title='人员',span=6,analysis=dict(dimension='person',chart='bar',metrics=[metric('grouped_people')])),dict(id='records',type='records',title='明细',span=12,sourceId=mid,recordScope={'scopePersonField':'person'})]
    staged=metric('staged',filters=[]);staged.update(aggregation='count',unit='条',scopePersonField='person')
    widgets.append(dict(id='stages',type='composition',title='业务阶段',span=12,analysis=dict(dimension='phase',chart='stages',stageOrder=['客户确认','取样','仿真','设计','调试','试产','量产','停产'],metrics=[staged])))
    widgets[0]['analysis']['kpiLayout']='rows'
    duration=metric('duration','start');duration.update(aggregation='durationDays',secondField='finish',unit='天',formulaNote='结束 − 开始 ＋ 1')
    ontime=metric('ontime','finish');ontime.update(aggregation='onTimeRate',secondField='planned',unit='%',formulaNote='实际完成不晚于计划的占比')
    widgets[0]['analysis']['metrics'] += [duration,ontime]
    audience=[dict(type='ROLE',id=x,minLevel=0,maxLevel=100,descendants=False) for x in ['ADMIN','EMPLOYEE']]
    c=dict(name='RD-VERIFY '+tag,theme='blue',widgets=widgets,pages=[dict(id='main',title='分析',scopeEnabled=True)],audience=audience,priority=0,isDefault=False,autoAssign=False,categoryId=before['researchPortal']['categoryId'])
    portal=req('POST','/admin/portals',c);(OUT/'analytics-fixtures.json').write_text(json.dumps(dict(portal=portal['id'],model=mid)),'utf-8');portal=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=portal['version']))
    def analytics(id,s=None,size=10):return req('GET',f'/portal/{portal["id"]}/analytics/{id}?from=2026-11-01&to=2026-11-30&pageSize={size}',s=s)
    stages=analytics('stages')['metrics'][0];pts=stages['points']
    check('Stage grouping includes more than ten raw categories before pagination',stages['value']==15 and pts['total']==3 and sum(p['value'] for p in pts['items'])==15)
    check('Unconfigured and empty stages merge without losing counts',next(p for p in pts['items'] if p['id']=='__other')['value']==13)
    check('Stage display order and compact metric layout survive publication',portal['configuration']['widgets'][-1]['analysis']['stageOrder'][:2]==['客户确认','取样'] and portal['configuration']['widgets'][0]['analysis']['kpiLayout']=='rows')
    filtered=req('GET',f'/portal/{portal["id"]}/analytics/stages?from=2026-11-01&to=2026-11-30&person={employee_id}')['metrics'][0]
    check('Stage distribution applies person scope before grouping',filtered['value']==1 and filtered['points']['items'][0]['id']=='客户确认')
    invalid=cp(portal['configuration']);invalid['widgets'][-1]['analysis']['stageOrder']=['取样','取样']
    bad=call(a,'PUT','/api/admin/portals/'+portal['id'],json=dict(version=portal['version'],configuration=invalid))
    check('Duplicate stage names rejected before config mutation',bad.status_code==400)
    invalid['widgets'][-1]['analysis']['stageOrder']=['__other']
    bad=call(a,'PUT','/api/admin/portals/'+portal['id'],json=dict(version=portal['version'],configuration=invalid))
    check('Reserved other-stage identity cannot collide',bad.status_code==400)
    ms={x['id']:x for x in analytics('summary')['metrics']}
    check('Compatible versions include old and new confirmed records',ms['combined']['value']==5 and ms['combined']['includedVersions']==[1,2])
    check('Original exact-version behavior retained',ms['exact']['value']==3 and ms['exact']['includedVersions']==[2])
    check('Missing historical field is excluded and disclosed',ms['incompatible']['value']==3 and ms['incompatible']['includedVersions']==[2] and bool(ms['incompatible'].get('versionWarning')))
    check('Average elapsed calendar days computed from actual dates',ms['duration']['value']==3 and ms['duration']['formulaNote']=='结束 − 开始 ＋ 1')
    check('On-time rate uses paired actual and planned dates',ms['ontime']['value']==50)
    scoped=req('GET',f'/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&person={employee_id}')['metrics']
    check('Person slice selects actual contributor not recording administrator',scoped[0]['value']==3)
    check('Unattributed metric never substitutes company total',scoped[1]['status']=='UNATTRIBUTED' and scoped[1]['value'] is None)
    records=req('GET',f'/portal/{portal["id"]}/subject-records/records?person={employee_id}&pageSize=10')
    check('Subject ledger filters on backend before pagination',records['total']==1 and len(records['items'])==1)
    people=req('GET',f'/portal/{portal["id"]}/subjects/main/people?q=RD-VERIFY&pageSize=10')
    check('Subject chooser paginates actual active directory',any(r['id']==employee_id for r in people['items']) and people['pageSize']==10)
    org=next(u['orgId'] for u in req('GET','/admin/users') if u['username']=='admin')
    scoped=req('GET',f'/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&organization={org}')['metrics']
    check('Department includes contributors in current organization',scoped[0]['value']==5)
    r=call(a,'GET',f'/api/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&person={employee_id}&organization={org}')
    check('Organization and person filters intersect',r.status_code==200 and r.json()['metrics'][0]['value']==3)
    position=next(p for p in req('GET','/admin/positions') if p['enabled'])
    scoped=req('GET',f'/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&position={position["id"]}')['metrics']
    check('Position selects actual assigned people without multiplying rows',scoped[0]['value']==3)
    people=req('GET',f'/portal/{portal["id"]}/subjects/main/people?position={position["id"]}&q={employee_id}')
    check('Person keyword search intersects position membership',people['total']==1 and people['items'][0]['id']==employee_id)
    positions=req('GET',f'/portal/{portal["id"]}/subjects/main/positions?q={position["name"][:2]}')
    check('Position fuzzy search paginates real directory',positions['total']>=1 and positions['pageSize']==10)
    records=req('GET',f'/portal/{portal["id"]}/subject-records/records?position={position["id"]}&organization={org}')
    check('Combined position and department ledger scope runs before pagination',records['total']==1)
    r=call(a,'GET',f'/api/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&position=does-not-exist')
    check('Unknown position is rejected',r.status_code==400)
    r=call(a,'GET',f'/api/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&person=does-not-exist')
    check('Unknown subject cannot silently return company totals',r.status_code==400)
    points=analytics('customer')['metrics'][0]['points']
    check('Customer references can group by stable record IDs',points['total']==2 and {p['id'] for p in points['items']}=={x['id'] for x in customer})
    check('Reference grouped totals agree',sum(p['value'] for p in points['items'])==5)
    points=analytics('people')['metrics'][0]['points']
    check('People grouped with stable usernames',{p['id'] for p in points['items']}=={'admin',employee_id})
    check('Authorized employee receives same permitted aggregate',analytics('summary',employee)['metrics'][0]['value']==5)
    policy=req('POST','/admin/model-security/'+mid+'/fields',{'field':'person'});grant(policy['read_resource'],['ADMIN'])
    scoped=req('GET',f'/portal/{portal["id"]}/analytics/summary?from=2026-11-01&to=2026-11-30&position={position["id"]}',s=employee)['metrics']
    check('Hidden attribution field cannot leak position totals',scoped[0]['status']=='DENIED' and scoped[0]['value'] is None)
    denied=call(employee,'GET',f'/api/portal/{portal["id"]}/subject-records/records?position={position["id"]}')
    check('Hidden attribution field also blocks scoped detail records',denied.status_code in [403,404])
    policy=req('POST','/admin/model-security/'+mid+'/fields',{'field':'status'});grant(policy['read_resource'],['ADMIN'])
    check('Hidden filter field denies aggregate instead of leaking counts',all(m['status']=='DENIED' and m['value'] is None for m in analytics('summary',employee)['metrics']))
    for size in [10,50,100,1000]:check('Grouped results use real backend pagination '+str(size),analytics('people',size=size)['metrics'][0]['points']['pageSize']==size)
    policy=req('POST','/admin/model-security/'+mid+'/fields',{'field':'phase'});grant(policy['read_resource'],['ADMIN'])
    restricted=analytics('stages',employee)['metrics'][0]
    check('Hidden stage field denies all totals and classification values',restricted['status']=='DENIED' and restricted['value'] is None and not restricted.get('points',{}).get('items'))
    # A hidden dependency in any included frozen release must deny the aggregate.
    v3=cp(v2);v3['presentation']=dict(fields={'hours':{'mode':'HIDDEN'}})
    m=req('PUT','/admin/models/'+mid,dict(id=mid,name=m['name'],description='临时验收',schema=v3,version=m['version']));m=req('POST','/admin/models/'+mid+'/publish',{'version':m['version']})
    m=req('PUT','/admin/models/'+mid,dict(id=mid,name=m['name'],description='临时验收',schema=v2,version=m['version']));m=req('POST','/admin/models/'+mid+'/publish',{'version':m['version']})
    latest=req('GET','/admin/portals/'+portal['id']);config=latest['configuration']
    for w in config['widgets']:
        for metric in w.get('analysis',{}).get('metrics',[]):metric['schemaVersion']=4
    saved=req('PUT','/admin/portals/'+portal['id'],dict(version=latest['version'],configuration=config));portal=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=saved['version']))
    ms=analytics('summary')['metrics']
    check('Frozen historical hidden fields remain protected',ms[0]['status']=='DENIED' and ms[0]['value'] is None and ms[1]['status']=='EMPTY')
if __name__=='__main__':
    try:
        a=login('admin')
        with employee_identity(a,with_position=True) as (uid,session):main(uid,session)
    finally:
        try:
            if portal:
                p=req('GET','/admin/portals/'+portal['id']);req('DELETE','/admin/portals/'+p['id']+'?version='+str(p['version']))
        finally:fx.cleanup()
