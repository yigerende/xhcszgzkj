"""Real API verification for reusable UX capabilities, exact disposable identities and data."""
import csv,io,json,time,uuid,sys
from datetime import datetime,timedelta,timezone
from smoke import ROOT,call,client
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/completion-api'
def main():
 jobs=[];message=None
 with EngineCase(OUT) as t:
  a=t.a;who,u=t.employee();_,other=t.employee()
  schema=dict(titleField='title',fields=[field('title'),field('amount','money'),field('person','person'),field('state','select')],view=dict(columns=[dict(field='title',width=180),dict(field='amount',width=140)],filters=['state'],sort='number',direction='DESC'),workspace=dict(views=[dict(id='main',name='TEMP 导出视图',type='LIST',columns=['title','amount'],filters={'state':'A'})]))
  model=t.model('export',schema)['id'];menu=t.menu(model)
  for grant in [menu,'records:read','records:write','records:export','model:'+model+':read','model:'+model+':create','model:'+model+':edit']:t.grant(grant,who)
  records=[t.record(model,dict(title='TEMP exported '+str(i),amount=i,person={'id':who,'label':'untrusted'},state='A' if i<7 else 'B'),u) for i in range(12)]
  t.record(model,dict(title='TEMP private administrator',amount=999,person={'id':'admin','label':'admin'},state='A'))
  try:
   t.check('Anonymous search and export rejected',all(call(client(),'GET','/api'+p).status_code==401 for p in ['/search/sources','/exports']))
   sources=t.req('GET','/search/sources',session=u);permissions=t.req('GET','/admin/access/preview/'+who)['permissions'];t.check('Search only advertises authorized CRM',not any(s['kind']=='crm' for s in sources) or 'crm:customers:read' in permissions)
   t.check('Search settings version conflict rejected',call(a,'PUT','/api/admin/search-settings',json={'version':-1,'value':{'disabled':[],'aliases':{}}}).status_code==409)
   cats=t.req('GET','/admin/engine-categories/models?pageSize=100')['items'];t.check('Category counts distinguish direct and descendant content',all(c['subtree_count']>=c['item_count'] for c in cats))
   diag=t.req('GET','/admin/access/preview/'+who);t.check('Menu permission explanations present',bool(diag['diagnostics']))
   rule=dict(id='person_link',name='人员联动试算',trigger='person',source={'type':'DIRECTORY'},matches=[{'source':'id','field':'person'}],conditions=[],match='ALL',mappings=[{'source':'department','target':'department'}],empty='CLEAR',multiple='ERROR')
   trialSchema=dict(titleField='title',fields=[field('title'),field('person','person'),field('department','department')],presentation={'dataLinks':[rule]})
   trial=t.req('POST','/admin/models/linkage-trial',dict(schema=trialSchema,data={'person':{'id':who,'label':'ignored'}},rule='person_link'))
   t.check('Linkage trial returns derived data without persistence',trial['persisted'] is False and trial['matchedCount']==1 and trial['conditionsMet'] and trial['outputs']['department']['id'])
   t.req('POST','/admin/models/linkage-trial',dict(schema=trialSchema,data={},rule='missing'),status=400)
   t.check('Invalid linkage selection rejected',True)
   t.check('Integration readiness reflects actual local configuration',bool(t.req('GET','/admin/integrations/readiness')['addresses']))
   def job(spec,session=u):
    body=dict(requestId=str(uuid.uuid4()),specification=spec);r=t.req('POST','/exports',body,session);jobs.append((r['id'],session));replayed=t.req('POST','/exports',body,session);t.check('Export creation is idempotent',r['id']==replayed['id'])
    for _ in range(40):
     r=t.req('GET','/exports/'+r['id'],session=session)
     if r['status'] not in ['PENDING','RUNNING']:break
     time.sleep(.25)
    assert r['status']=='READY',r
    return r
   spec=dict(source='MODEL',id=model,q='',filters='{}',archived=False)
   r=job(spec);content=call(u,'GET','/api/exports/'+r['id']+'/download');assert content.status_code==200,(content.status_code,content.text[:300]);t.check('Export contains all twelve owned rows across pages',content.status_code==200 and len(list(csv.reader(io.StringIO(content.content.decode('utf-8-sig')))))==13 and b'private administrator' not in content.content)
   t.check('Another employee cannot read or cancel export',call(other,'GET','/api/exports/'+r['id']).status_code==404 and call(other,'POST','/api/exports/'+r['id']+'/cancel').status_code==404)
   t.grant('records:export',who,False);t.check('Revoked export permission blocks old file download',call(u,'GET','/api/exports/'+r['id']+'/download').status_code==403);t.grant('records:export',who)
   first=records[0];t.req('PUT','/models/'+model+'/records/'+first['id'],dict(version=first['version'],data={**first['data'],'amount':100}),u)
   t.check('Changed business data requires regenerating snapshot',call(u,'GET','/api/exports/'+r['id']+'/download').status_code==400)
   p=job({**spec,'page':2,'pageSize':10});content=call(u,'GET','/api/exports/'+p['id']+'/download');t.check('Current page export returns only two remaining rows',content.status_code==200 and len(list(csv.reader(io.StringIO(content.content.decode('utf-8-sig')))))==3)
   t.req('POST','/exports/'+p['id']+'/cancel',session=u);t.check('Cancellation makes file unavailable',call(u,'GET','/api/exports/'+p['id']+'/download').status_code==400)
   r=job({**spec,'source':'WORKSPACE','view':'main'});content=call(u,'GET','/api/exports/'+r['id']+'/download');t.check('Workspace export preserves configured fixed conditions',content.status_code==200 and len(list(csv.reader(io.StringIO(content.content.decode('utf-8-sig')))))==8)
   if '--skip-notifications' not in sys.argv:
    tag='TEMP UX reminder '+uuid.uuid4().hex[:8];t.req('POST','/admin/messages/announce',dict(title=tag,body='Self-only isolated UI verification',recipients=['admin'],requestId=str(uuid.uuid4())))
    message=next(x['id'] for x in t.req('GET','/messages?category=ANNOUNCEMENT')['items'] if x['title']==tag)
    until=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat();t.req('POST','/messages/'+message+'/snooze',dict(until=until))
    t.check('Snoozed message moves out of current reminders',all(r['id']!=message for r in t.req('GET','/messages?category=ANNOUNCEMENT&view=active')['items']) and any(r['id']==message for r in t.req('GET','/messages?view=snoozed')['items']))
    t.req('POST','/messages/'+message+'/snooze',dict(until=None));t.check('Restore reminder preserves unread status',next(r for r in t.req('GET','/messages?category=ANNOUNCEMENT')['items'] if r['id']==message)['read_at'] is None)
  finally:
   for id,session in jobs:
    r=call(session,'POST','/api/exports/'+id+'/cancel');assert r.status_code==200,r.text
   from fixture_cleanup import values
   from cleanup_test_data import sql
   if jobs:sql('DELETE FROM business_export_job WHERE id IN ('+values(id for id,_ in jobs)+') RETURNING id')
   if message:
    sql('DELETE FROM inbox_message WHERE id IN ('+values([message])+') RETURNING id');sql('DELETE FROM notification_job WHERE id IN ('+values([message])+') RETURNING id')
if __name__=='__main__':main()
