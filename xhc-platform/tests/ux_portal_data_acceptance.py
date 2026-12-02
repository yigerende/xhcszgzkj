"""Portal drilldown and HR overview must use the exact authorized business dataset."""
import json
from smoke import ROOT,call
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/portal-data'

def main():
 pid=None
 with EngineCase(OUT) as t:
  who,u=t.employee();other,v=t.employee()
  schema=dict(titleField='title',fields=[field('title'),field('amount','money'),field('person','person'),field('date','date'),field('state','select')],workspace=dict(views=[dict(id='main',name='TEMP 档案',type='LIST',columns=['title','amount','date'])]))
  m=t.model('portal',schema);mid=m['id'];menu=t.menu(mid)
  for grant in [menu,'records:read','records:write','portals:read','directory:read','model:'+mid+':read','model:'+mid+':create','model:'+mid+':edit']:t.grant(grant,who)
  for i in range(12):t.record(mid,dict(title='TEMP own '+str(i),amount=1,person={'id':who,'label':'ignored'},date='2026-11-01' if i%2==0 else '2026-11-20',state='A'),u)
  t.record(mid,dict(title='TEMP previous period',amount=500,person={'id':who,'label':'ignored'},date='2026-10-01'),u)
  t.record(mid,dict(title='TEMP private administrator',amount=1000,person={'id':who,'label':'ignored'},date='2026-11-01'))
  try:
   metric=dict(id='amount',label='金额',domain='finance',sourceType='model',sourceId=mid,schemaVersion=1,aggregation='sum',valueField='amount',secondField='',dateField='date',timeMode='period',statuses=[],currency='CNY',unit='元',precision=2,direction='higher',description='TEMP')
   widgets=[dict(id='kpi',type='kpi',title='TEMP 同源指标',span=12,mobileOrder=0,mobileVisible=True,analysis=dict(metrics=[metric],chart='line',dimension='@status',accent='#3563e9')),dict(id='directory',type='directory',title='TEMP 档案',span=12,mobileOrder=1,mobileVisible=True,directoryProfile=dict(overview=True,accountActions=False,sections=[dict(id='profile',title='TEMP 员工记录',model=mid,view='main',personField='person',eventDateField='date',allowCreate=False)]))]
   widgets.append(dict(id='due',type='records',title='TEMP 到期',span=12,sourceId=mid,recordView='main',recordDisplay=dict(fields=['date'],dueField='date',statusField='state',closedValues=['B'],dueWithinDays=30)))
   category=t.req('GET','/admin/engine-categories/portals?pageSize=10')['items'][0]['id']
   p=t.req('POST','/admin/portals',dict(categoryId=category,name='TEMP 数据同源 '+t.tag,theme='blue',isDefault=False,autoAssign=False,audience=[dict(type='USER',id=who,descendants=False,minLevel=0,maxLevel=100)],widgets=widgets));pid=p['id'];(OUT/'fixture.json').write_text(json.dumps({'portal':pid}),'utf8');p=t.req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']))
   base='/portal/'+pid;qs='?from=2026-11-01&to=2026-11-30'
   result=t.req('GET',base+'/analytics/kpi'+qs,session=u)
   t.check('Metric sum excludes previous period and other owner',result['metrics'][0]['value']==12)
   details=t.req('GET',base+'/analytics/kpi/records'+qs+'&metric=amount&page=1&pageSize=10',session=u)
   t.check('Drilldown total matches exact metric dataset',details['total']==12 and len(details['items'])==10 and all(x['value']==1 for x in details['items']))
   second=t.req('GET',base+'/analytics/kpi/records'+qs+'&metric=amount&page=2&pageSize=10',session=u)
   t.check('Drilldown genuinely pages server-side',len(second['items'])==2 and not ({r['id'] for r in details['items']}&{r['id'] for r in second['items']}))
   t.check('Portal audience protects direct drilldown',call(v,'GET','/api'+base+'/analytics/kpi/records'+qs+'&metric=amount').status_code in [403,404])
   overview=t.req('GET',base+'/directory/directory/people/'+who+'/overview',session=u)
   t.check('HR overview counts authorized person records',overview['sections'][0]['total']==13 and len(overview['recent'])==10 and all(x['title']!='TEMP private administrator' for x in overview['recent']))
   t.check('Business timeline orders across all rows by configured date, not last update',overview['recent'][0]['eventAt']=='2026-11-20' and all(e['timeKind']=='BUSINESS' for e in overview['recent']) and len([e for e in overview['recent'] if e['eventAt']=='2026-11-20'])==6)
   upcoming=t.req('GET',base+'/records/due',session=u);t.check('Upcoming dates filtered before pagination and ownership',upcoming['total']==6 and len(upcoming['items'])==6)
   policy=t.req('POST','/admin/model-security/'+mid+'/fields',dict(field='date'));old=t.req('GET','/admin/access/resources/'+policy['read_resource']);t.req('PUT','/admin/access/resources/'+policy['read_resource'],{**old['resource'],'rules':[]})
   hidden=t.req('GET',base+'/directory/directory/people/'+who+'/overview',session=u);t.check('Hidden business date cannot be inferred through timeline ordering or values',hidden['sections'][0]['total']==13 and not hidden['recent'])
   t.grant('model:'+mid+':read',who,False)
   overview=t.req('GET',base+'/directory/directory/people/'+who+'/overview',session=u)
   t.check('Revoked HR source disappears from counts and recent updates',not overview['sections'] and not overview['recent'])
   denied=call(u,'GET','/api'+base+'/analytics/kpi/records'+qs+'&metric=amount');t.check('Revoked metric source cannot drill',denied.status_code in [400,403,404])
  finally:
   if pid:
    p=t.req('GET','/admin/portals/'+pid);t.req('DELETE','/admin/portals/'+pid+'?version='+str(p['version']))
if __name__=='__main__':main()
