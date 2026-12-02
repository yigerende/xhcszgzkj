"""Typed records, permissions, versions, pagination and ten concurrent sessions."""
import json,time,uuid
from copy import deepcopy as cp
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from smoke import ROOT,call,client
from fixture_cleanup import rows
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/engines-full-regression-20261117/records'


def main():
 with EngineCase(OUT) as t:
  fs=[field('title'),field('notes','textarea'),field('quantity','number'),field('price','money'),field('total','money',calculation=dict(op='MULTIPLY',left='quantity',right='price',scale=2)),field('date','date'),field('instant','datetime'),field('time','time'),field('month','month'),field('choice','select'),{**field('many','multiselect'),'options':['A','B']},field('flag','boolean'),field('person','person'),field('dept','department'),field('files','attachment'),field('place','location'),field('lines','subtable',config=dict(fields=[field('item'),field('count','number')]))]
  schema=dict(titleField='title',columns=3,fields=fs,view=dict(columns=[dict(field=k,width=140) for k in ['title','quantity','price','total','choice']],filters=['choice'],sort='quantity',direction='ASC',detailLinks=['title']),workspace=dict(views=[dict(id='main',name='回归台账',type='LIST',columns=['title','quantity','price','total','choice'])],metrics=[dict(id='total_count',label='单据数量',source='SELF',op='COUNT'),dict(id='sum_amount',label='总金额',source='SELF',op='SUM',field='total')],relations=[]))
  m=t.model('typed',schema);mid=m['id'];endpoint='/models/'+mid+'/records';menu=t.menu(mid)
  who,e=t.employee();who2,e2=t.employee()
  for user in [who,who2]:
   for res in [menu,'records:read','records:write','records:export','model:'+mid+':read','model:'+mid+':create','model:'+mid+':edit','model:'+mid+':delete']:t.grant(res,user)
  data=dict(title='TEMP Typed values',notes='PRIVATE-'+t.tag,quantity=3,price=12.35,date='2026-11-17',instant='2026-11-17T09:30',time='09:30',month='2026-11',choice='A',many=['A','B'],flag=False,person=dict(id=who,label='forged'),dept=dict(id=t.req('GET','/auth/me',session=e)['orgId'],label='forged'),files=[],lines=[dict(item='USB PD',count=2)],place=dict(latitude=22.5,longitude=114.1,accuracy=10,capturedAt='2026-11-17T01:00:00Z',address='TEMP 手工地点'))
  for label,patch in [('required',dict(title='')),('text-length',dict(title='x'*201)),('number-type',dict(quantity='2')),('money-precision',dict(price=1.234)),('date',dict(date='2026-02-30')),('datetime',dict(instant='2026-02-30T09:00')),('time',dict(time='25:01')),('month',dict(month='2026-13')),('option',dict(choice='C')),('duplicate-multi',dict(many=['A','A'])),('boolean',dict(flag='false')),('person',dict(person=dict(id='missing-user',label='fake'))),('location',dict(place={**data['place'],'latitude':91})),('detail-type',dict(lines='bad')),('detail-unknown',dict(lines=[dict(item='A',admin=True)])),('unknown',dict(unknown=True))]:
   t.req('POST',endpoint,dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={**data,**patch}),e,status=400);t.check('Backend rejects invalid '+label,True)
  key=str(uuid.uuid4());body=dict(schemaVersion=1,requestId=key,data=data)
  r=t.req('POST',endpoint,body,e);t.fx.register('records',r['id'])
  t.check('Typed booleans dates detail rows and exact calculations persist',r['data']['total']==37.05 and r['data']['flag'] is False and r['data']['lines']==data['lines'] and r['data']['person']['label']!='forged')
  t.check('Idempotent create returns same record',t.req('POST',endpoint,body,e)['id']==r['id'])
  t.req('POST',endpoint,{**body,'data':{**data,'title':'changed'}},e,status=409);t.check('Idempotency key cannot be reused for other content',True)
  for user in [t.a,e2]:t.req('GET',endpoint+'/'+r['id'],session=user,status=404)
  t.check('Admin and another employee cannot bypass record ownership',t.req('GET',endpoint,session=e2)['total']==0)
  bare=client();bare.cookies.update(e.cookies)
  t.check('Missing CSRF cannot write a record',call(bare,'PUT','/api'+endpoint+'/'+r['id'],json=dict(version=r['version'],data=data)).status_code==403)
  t.check('Anonymous cannot read record APIs',call(client(),'GET','/api'+endpoint).status_code==401)
  for i in range(22):t.record(mid,{**data,'title':'TEMP page '+str(i),'quantity':i+10,'choice':'A' if i%2 else 'B'},e)
  one=t.req('GET',endpoint,session=e);two=t.req('GET',endpoint+'?page=2',session=e);last=t.req('GET',endpoint+'?page=3',session=e)
  t.check('Default ten and genuine disjoint second/third pages',one['total']==23 and len(one['items'])==10 and len(two['items'])==10 and len(last['items'])==3 and len({x['id'] for x in one['items']+two['items']+last['items']})==23)
  for size in [10,50,100,1000]:t.check('Supported page size '+str(size),len(t.req('GET',endpoint+'?pageSize='+str(size),session=e)['items'])==min(size,23))
  for query in ['pageSize=20','page=0','page=-1']:t.req('GET',endpoint+'?'+query,session=e,status=400)
  t.check('Invalid pagination rejected',True)
  for q in ["' OR 1=1 --",'%_','unknown-'+t.tag]:t.check('Literal search stays scoped '+q,t.req('GET',endpoint+'?'+urlencode(dict(q=q)),session=e)['total']==0)
  filtered=t.req('GET',endpoint+'?'+urlencode(dict(filters=json.dumps(dict(choice='B')),pageSize=100)),session=e)
  t.check('Backend enum filters and numeric ordering',filtered['total']==11 and [x['data']['quantity'] for x in filtered['items']]==sorted(x['data']['quantity'] for x in filtered['items']))
  metric=t.req('GET','/models/'+mid+'/workspaces/main/metrics',session=e)['items'];t.check('Statistics cover every authorized record, not current page',metric[0]['value']==23)
  policy=t.req('POST','/admin/model-security/'+mid+'/fields',dict(field='price'))
  for res in [policy['read_resource'],policy['write_resource']]:
   cfg=t.req('GET','/admin/access/resources/'+res);t.req('PUT','/admin/access/resources/'+res,{**cfg['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',includeDescendants=False,minLevel=0,maxLevel=100)]})
  for res in [policy['read_resource'],policy['write_resource']]:t.grant(res,who)
  t.grant(policy['write_resource'],who,False)
  detail=t.req('GET',endpoint+'/'+r['id'],session=e)
  t.check('Field policy makes editable form read-only',next(f for f in detail['schema']['fields'] if f['key']=='price')['readOnly'])
  t.req('PUT',endpoint+'/'+r['id'],dict(version=r['version'],data={**detail['data'],'price':99}),e,status=403)
  t.grant(policy['read_resource'],who,False)
  for path in [endpoint,endpoint+'/'+r['id'],'/models/'+mid+'/workspaces/main/records']:
   payload=t.req('GET',path,session=e);records=payload['items'] if 'items' in payload else [payload];t.check('Hidden field removed from '+path.split('/')[-1],all('price' not in x['data'] for x in records))
  export=call(e,'GET','/api/models/'+mid+'/export');t.check('CSV export enforces same field policy',export.status_code==200 and 'price' not in export.content.decode('utf8').splitlines()[0])
  for res in [policy['read_resource'],policy['write_resource']]:t.grant(res,who)
  # Ten distinct authenticated sessions for one employee; the shared record version serializes edits.
  sessions=[]
  for _ in range(10):
   s=client();s.cookies.update(e.cookies);s.headers.update(e.headers);sessions.append(s)
  def update(i):
   start=time.perf_counter();response=call(sessions[i],'PUT','/api'+endpoint+'/'+r['id'],json=dict(version=r['version'],data={**data,'title':'TEMP parallel '+str(i)}));return dict(status=response.status_code,ms=round((time.perf_counter()-start)*1000,2))
  with ThreadPoolExecutor(max_workers=10) as pool:results=list(pool.map(update,range(10)))
  t.check('Ten competing updates commit once and reject nine stale versions',sorted(x['status'] for x in results)==[200]+[409]*9)
  def reads(i):
   start=time.perf_counter();response=call(sessions[i%10],'GET','/api'+endpoint+'?pageSize=10');return dict(status=response.status_code,ms=round((time.perf_counter()-start)*1000,2))
  with ThreadPoolExecutor(max_workers=10) as pool:readings=list(pool.map(reads,range(100)))
  t.check('Ten concurrent sessions complete 100 paginated reads without errors',all(x['status']==200 for x in readings))
  (OUT/'concurrency.json').write_text(json.dumps(dict(updates=results,reads=readings,note='Local small-fixture 10-session regression; not production capacity acceptance'),indent=2),'utf8')
  for s in sessions:s.close()
  m=t.req('GET','/admin/models/'+mid);changed=cp(schema);changed['fields'].append(field('new_field'))
  m=t.req('PUT','/admin/models/'+mid,dict(name=m['name'],description=m['description'],version=m['version'],schema=changed));t.req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  old=t.req('GET',endpoint+'/'+r['id'],session=e);t.check('Historical record uses original form version',old['schema_version']==1 and all(f['key']!='new_field' for f in old['schema']['fields']))
  t.req('POST',endpoint,dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data),e,status=409)
  t.check('Direct new record rejects obsolete form version',True)
  t.req('POST',endpoint+'/'+r['id']+'/archive',dict(version=old['version']),e)
  t.check('Archive removes active list item and keeps history',t.req('GET',endpoint,session=e)['total']==22 and t.req('GET',endpoint+'?archived=true',session=e)['total']==1)
  archived=t.req('GET',endpoint+'/'+r['id'],session=e);t.req('PUT',endpoint+'/'+r['id'],dict(version=archived['version'],data=data),e,status=409)
  t.check('Archived record cannot be edited',True)
  events=rows("SELECT action,details FROM audit_event WHERE resource_id='"+r['id']+"'")
  t.check('Business operations audited without raw form text',any(x['action']=='record:edit' for x in events) and 'PRIVATE-'+t.tag not in json.dumps(events))
if __name__=='__main__':main()
