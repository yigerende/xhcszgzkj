"""Real PostgreSQL aggregates, authorization and configurable publication. Local fixtures only."""
import json,uuid,datetime
from copy import deepcopy
from smoke import ROOT,login,call,check,checks
from audit import sql,literal,events
from category_fixtures import category_id
from access_fixtures import revoked_role_permission
OUT=ROOT/'docs/verification/executive-dashboard';OUT.mkdir(parents=True,exist_ok=True)

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='ceotest_'+tag;pid=None;records=[]
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}));check(method+' '+path+' '+str(status),r.status_code==status)
  return r.json()
 def field(k,t):return dict(key=k,label=k,type=t,required=k=='title',width=1,options=[])
 def resource(id,rules):
  p='/admin/access/resources/'+id;r=req('GET',p);return req('PUT',p,{**r['resource'],'rules':rules})
 rules=[dict(subjectType='USER',subjectId=x,includeDescendants=False,minLevel=0,maxLevel=100) for x in ['admin','employee']]
 today=datetime.date.today();year=today.year;qs=f'?from={year}-01-01&to={year}-12-31'
 try:
  schema=dict(titleField='title',fields=[field('title','text'),field('amount','number'),field('cost','number'),field('date','date'),field('grouping','text')])
  req('POST','/admin/models',dict(categoryId=category_id('models'),id=mid,name='驾驶舱聚合验收 '+tag,description='隔离验收，非真实经营数据',schema=schema));req('POST','/admin/models/'+mid+'/publish',dict(version=1))
  for op in ['read','create','edit','delete']:resource('model:'+mid+':'+op,rules)
  for i in range(1,16):
   date=f'{year if i<=13 else year-1}-01-{i:02d}'
   data=dict(title='CEO PRIVATE '+tag+' '+str(i),amount=i if i!=13 else None,cost=1,date=date,grouping='Group '+str(i))
   records.append(req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data)))
  req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='Employee-only private record',amount=99999,cost=1,date=f'{year}-01-01',grouping='PRIVATE GROUP')),session=e)
  metric=dict(id='sum',label='验收金额',domain='finance',sourceType='model',sourceId=mid,schemaVersion=1,aggregation='sum',valueField='amount',secondField='cost',dateField='date',timeMode='period',statuses=[],currency='CNY',unit='元',precision=2,target=100,warning=90,direction='higher',description='Synthetic validation ledger, not company figures.')
  def w(id,type,**m):return dict(id=id,type=type,title=id,span=12,analysis=dict(metrics=[{**metric,**m}],dimension='grouping',chart='line',accent='#3563e9'))
  config=dict(categoryId=category_id('portals'),name='驾驶舱验收 '+tag,theme='blue',isDefault=False,autoAssign=False,priority=0,audience=[dict(type='USER',id='admin',minLevel=0,maxLevel=100,descendants=False)],dashboard=dict(enabled=True,defaultPeriod='year'),widgets=[w('kpi','kpi'),w('ratio','kpi',aggregation='ratio'),w('margin','kpi',aggregation='margin'),w('difference','kpi',aggregation='difference'),w('rank','ranking'),w('trend','trend'),w('snapshot','kpi',timeMode='snapshot'),w('pending','kpi',sourceType='pending',sourceId='')])
  p=req('POST','/admin/portals',config);pid=p['id'];p=req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']));base='/portal/'+pid+'/analytics/'
  req('GET',base+'kpi'+qs,session=e,status=404)
  def data(w='kpi',suffix=''):return req('GET',base+w+qs+suffix)['metrics'][0]
  result=data();check('SQL aggregates all visible records, not current first ten',result['value']==78 and result['recordCount']==13 and result['previous']==29)
  check('Missing numeric values marked partial, not zero',result['status']=='PARTIAL' and result['missingValues']==1)
  check('Ratio uses paired valid rows',float(data('ratio')['value'])==650)
  check('Difference is aggregate income minus cost',float(data('difference')['value'])==66)
  check('Margin is weighted ratio, not average of ratios',abs(float(data('margin')['value'])-66/78*100)<1e-8)
  check('Snapshot excludes time filters and historical comparison',data('snapshot')['value']==107 and data('snapshot')['previous'] is None)
  one=data('rank')['points'];two=data('rank','&page=2')['points'];check('Group pagination is real and disjoint',one['total']==13 and len(one['items'])==10 and len(two['items'])==3 and not {r['label'] for r in one['items']}&{r['label'] for r in two['items']})
  for size in [10,50,100,1000]:check('Size '+str(size),data('rank','&pageSize='+str(size))['points']['pageSize']==size)
  req('GET',base+'rank'+qs+'&pageSize=20',status=400);req('GET',base+'kpi?from=2020-01-01&to=2026-12-01',status=400)
  check('Trend grouped by real business date',data('trend')['points']['items'][0]['label']==f'{year}-01')
  check('Pending source does not masquerade as zero',data('pending')['value'] is None and data('pending')['status']=='PENDING')
  # Existing audience and component rules also guard data endpoints, independent of client visibility.
  c=deepcopy(p['configuration']);c['widgets'][0]['audience']=[dict(type='USER',id='employee',minLevel=0,maxLevel=100,descendants=False)]
  p=req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=c));check('Draft changes do not affect published aggregation',data()['value']==78)
  p=req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']));req('GET',base+'kpi'+qs,status=404)
  c['widgets'][0]['audience']=[];p=req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=c));p=req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']))
  policy=req('POST','/admin/model-security/'+mid+'/fields',dict(field='amount'));key=policy['read_resource'];original=req('GET','/admin/access/resources/'+key)
  try:
   resource(key,[]);hidden=data();check('Current field withdrawal removes values, totals and grouped points',hidden['status']=='DENIED' and hidden['value'] is None and hidden['previous'] is None and hidden['points']['total']==0 and 'recordCount' not in hidden)
   md=req('GET','/admin/portals/analytics/fields?sourceType=model&sourceId='+mid+'&schemaVersion=1');check('Source picker hides unauthorized fields','amount' not in {f['key'] for f in md['fields']})
  finally:resource(key,original['rules'])
  with revoked_role_permission(sql,'ADMIN','portals:read'):req('GET',base+'kpi'+qs,status=403)
  # Reject SQL injection and expressions during draft validation.
  malicious=deepcopy(p['configuration']);malicious['widgets'][0]['analysis']['metrics'][0]['valueField']="amount')::numeric; SELECT 1--";req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=malicious),status=400)
  malicious=deepcopy(p['configuration']);malicious['widgets'][0]['analysis']['sql']='SELECT * FROM app_user';req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=malicious),status=400)
  malicious=deepcopy(p['configuration']);malicious['widgets'][0]['analysis']['metrics'][0]['target']=-1;req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=malicious),status=400)
  r=call(a,'GET','/api'+base+'kpi'+qs);ev=events(r);check('Every analytics read classified and audited',any(x['action']=='portal:read' for x in ev));check('Generic audit never contains business fields','CEO PRIVATE' not in json.dumps(ev))
  # The official layout is fully declarative and every type executes against authorized sources.
  preset=req('GET','/admin/portals/executive-preset');check('Six tabs and six reusable analytic components',len(preset['pages'])==6 and {'kpi','trend','ranking','composition','targets','risks'}<={w['type'] for w in preset['widgets']})
  p=req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=preset));p=req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']))
  for w in preset['widgets']:
   if w['type'] not in ['work','calendar','notices','crmRecords']:req('GET',base+w['id']+qs)
  (OUT/'fixtures.json').write_text(json.dumps(dict(model=mid,portal=pid,tag=tag),indent=2),'utf8')
 finally:
  if pid:
   p=req('GET','/admin/portals/'+pid);req('DELETE','/admin/portals/'+pid+'?version='+str(p['version']))
  for record in records:
   req('POST','/models/'+mid+'/records/'+record['id']+'/archive',dict(version=record['version']))
  for op in ['read','create','edit','delete']:resource('model:'+mid+':'+op,[rules[0]])
  (OUT/'acceptance.json').write_text(json.dumps(dict(checks=checks),ensure_ascii=False,indent=2),'utf8')
 print(str(len(checks))+' executive dashboard checks passed')
if __name__=='__main__':main()
