"""Isolated HTTP verification: latest-batch snapshots, ratios, field authorization. Always clean fixtures."""
import sys,json,uuid
from copy import deepcopy
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity
OUT=ROOT/'docs/verification/ceo-overview';OUT.mkdir(exist_ok=True)
checks=[];fixture=FixtureCleanup();a=None;portal=None
def req(method,path,body=None,session=None):
 r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:500]);return r.json()
def check(name,passed):
 checks.append(dict(name=name,passed=bool(passed)));(OUT/'http-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if passed else 'FAIL ')+name,flush=True);assert passed,name
def grant(resource):
 v=req('GET','/admin/access/resources/'+resource)['resource'];req('PUT','/admin/access/resources/'+resource,dict(name=v['name'],version=v['version'],enabled=v['enabled'],minLevel=v['minLevel'],rules=[dict(subjectType='ROLE',subjectId=r,minLevel=0,maxLevel=100,includeDescendants=False) for r in ['ADMIN','EMPLOYEE']]))
def main(employee):
 global portal
 tag=uuid.uuid4().hex[:8];mid='ceo_verify_'+tag
 category=req('GET','/admin/models/sc_aging')['category_id']
 def field(k,t='number',required=False):return dict(key=k,label=k,type=t,required=required,width=1,options=[])
 schema=dict(titleField='title',fields=[field('title','text',True),field('date','date',True),field('kind','text',True),field('amount'),field('cost'),field('expense')])
 m=req('POST','/admin/models',dict(id=mid,name='临时经营指标验收 '+tag,categoryId=category,schema=schema,description='验收后按精确ID清理'));fixture.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 for data in [dict(date='2026-10-31',kind='slow',amount=900,cost=500,expense=100),dict(date='2026-11-01',kind='normal',amount=100,cost=60,expense=20),dict(date='2026-11-01',kind='slow',amount=200,cost=100,expense=20),dict(date='2026-11-30',kind='future',amount=999,cost=0,expense=0)]:
  r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title=tag,**data)));fixture.register('records',r['id'])
 def metric(id,field='amount',filters=None):return dict(id=id,label=id,domain='finance',sourceType='model',sourceId=mid,schemaVersion=1,aggregation='sum',valueField=field,timeMode='snapshot',snapshotMode='batch',dateField='date',unit='元',filters=filters or [])
 def calc(id,op,top,bottom):return dict(id=id,label=id,domain='finance',sourceType='calculated',aggregation='sum',timeMode='snapshot',unit='倍' if op=='divide' else '%',calculation=dict(operation=op,numerator=top,denominator=bottom))
 metrics=[metric('total'),metric('slow',filters=[dict(field='kind',value='slow')]),metric('cost','cost'),metric('expense','expense'),calc('rate','percentage',['slow'],['total']),calc('roi','divide',['total'],['cost','expense']),metric('absent',filters=[dict(field='kind',value='absent')])]
 config=dict(name='临时指标验收 '+tag,theme='blue',widgets=[dict(id='overview',type='kpi',title='临时汇总',span=12,analysis=dict(metrics=metrics,kpiLayout='overview')),dict(id='groups',type='composition',title='临时分类',span=12,analysis=dict(metrics=[metric('stock')],dimension='kind',chart='bar'))],audience=[dict(type='ROLE',id=r,minLevel=0,maxLevel=100,descendants=False) for r in ['ADMIN','EMPLOYEE']],autoAssign=False,isDefault=False,categoryId=json.loads((ROOT/'.local/ceo-overview-20261110/before.json').read_text('utf8'))['categoryId'])
 portal=req('POST','/admin/portals',config);portal=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=portal['version']))
 def results(end='2026-11-11',who=None):return {x['id']:x for x in req('GET',f'/portal/{portal["id"]}/analytics/overview?from=2026-01-01&to={end}',session=who)['metrics']}
 ms=results();check('Latest complete batch excludes old and future balances',ms['total']['value']==300 and ms['total']['recordCount']==2 and ms['total']['snapshotDate']=='2026-11-01')
 check('Risk filtered only after selecting common batch',ms['slow']['value']==200)
 check('No qualifying risk in existing batch is actual zero',ms['absent']['value']==0 and ms['absent']['status']=='CONNECTED')
 check('Same-batch percentage and multi-input return calculated correctly',abs(ms['rate']['value']-200/3)<1e-8 and ms['roi']['value']==1.5)
 old=results('2026-10-31');check('Date cutoff returns historical batch',old['total']['value']==900 and old['slow']['value']==900)
 empty=results('2026-10-01');check('No snapshot is null rather than zero',empty['total']['value'] is None and empty['roi']['value'] is None)
 for size in [10,50,100,1000]:
  groups=req('GET',f'/portal/{portal["id"]}/analytics/groups?from=2026-01-01&to=2026-11-11&pageSize={size}')['metrics'][0]['points'];check('Server pagination '+str(size),groups['total']==2 and sum(p['value'] for p in groups['items'])==300)
 check('Invalid page size rejected',call(a,'GET',f'/api/portal/{portal["id"]}/analytics/groups?from=2026-01-01&to=2026-11-11&pageSize=20').status_code==400)
 denied=results(who=employee);check('Derived aggregate cannot bypass source read permission',denied['roi']['status']=='DENIED' and denied['roi']['value'] is None)
 grant('model:'+mid+':read');scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL',configuration={}));grant(scope['resourceId'])
 check('Authorized source is readable',results(who=employee)['roi']['value']==1.5)
 permission=req('POST','/admin/model-security/'+mid+'/fields',dict(field='cost'))
 resource=permission['read_resource'];v=req('GET','/admin/access/resources/'+resource)['resource']
 req('PUT','/admin/access/resources/'+resource,dict(name=v['name'],version=v['version'],enabled=v['enabled'],minLevel=v['minLevel'],rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]))
 hidden_results=results(who=employee);check('Hidden dependency blocks result and comparison',hidden_results['roi']['status']=='DENIED' and hidden_results['roi']['value'] is None and hidden_results['roi']['previous'] is None)
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title=tag,date='2026-11-02',kind='normal',amount=400,cost=200)));fixture.register('records',r['id'])
 partial=results();check('Incomplete latest batch never falls back to older amounts',partial['total']['value']==400 and partial['expense']['status']=='PARTIAL' and partial['roi']['value'] is None)
 check('No slow stock in newer batch does not resurrect old slow stock',partial['slow']['value']==0 and partial['slow']['snapshotDate']=='2026-11-02' and partial['rate']['value']==0)
 invalid=deepcopy(portal['configuration']);invalid['widgets'][0]['analysis']['metrics'][5]['calculation']['numerator']=['roi']
 check('Circular calculation refused before saving',call(a,'PUT','/api/admin/portals/'+portal['id'],json=dict(version=portal['version'],configuration=invalid)).status_code==400)

if __name__=='__main__':
 try:
  a=login('admin')
  with employee_identity(a) as (_,employee):main(employee)
 finally:
  try:
   if portal:
    p=req('GET','/admin/portals/'+portal['id']);req('DELETE','/admin/portals/'+p['id']+'?version='+str(p['version']))
  finally:fixture.cleanup()
