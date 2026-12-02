"""Isolated portal view/deadline contract: SQL pagination, current grants and cleanup."""
import json,uuid,sys
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from smoke import ROOT,login,call,client
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows

OUT=ROOT/'docs/verification/flow-density-research';OUT.mkdir(parents=True,exist_ok=True)
checks=[];a=None;fx=FixtureCleanup();categories=[];menu=None;portal=None;grants=[]
def req(method,path,body=None,s=None,status=200):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:350]);return r.json() if r.content else {}
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def grant(resource,user,allow=True):
 old=req('GET','/admin/access/resources/'+resource);rules=[r for r in old['rules'] if not(r['subjectType']=='USER' and r['subjectId']==user)]
 if allow:rules.append(dict(subjectType='USER',subjectId=user,minLevel=0,maxLevel=100,includeDescendants=False))
 req('PUT','/admin/access/resources/'+resource,{**old['resource'],'rules':rules})
 if allow and (resource,user) not in grants:grants.append((resource,user))
def restrict_field(mid,key):
 policy=req('POST','/admin/model-security/'+mid+'/fields',dict(field=key))
 resource=policy['read_resource'];old=req('GET','/admin/access/resources/'+resource)
 req('PUT','/admin/access/resources/'+resource,{**old['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]})
def main(uid,employee):
 global menu,portal
 mid='pv_'+uuid.uuid4().hex[:10]
 for kind in ['models','portals']:
  c=req('POST','/admin/engine-categories/'+kind,dict(name=mid,description='临时门户视图验收',sortOrder=999));categories.append((kind,c['id']))
 def field(key,t='text',options=None):return dict(key=key,label=key,type=t,width=1,required=key=='title',options=options or [])
 schema=dict(titleField='title',fields=[field('title'),field('person','person'),field('status','select',['待办','已完成']),field('due','date'),field('actual','date'),field('note')],workspace=dict(views=[dict(id='mine',name='我的记录',type='LIST',columns=['title','person','status','due','actual','note'],userField='person')]))
 model=req('POST','/admin/models',dict(id=mid,name=mid,description='临时验收后清理',categoryId=categories[0][1],schema=schema));fx.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
 menu=req('POST','/admin/menus',dict(name=mid,kind='TOP_MENU',parentId=None,pageKey='model-view:'+mid+':mine',icon='file',sortOrder=9999,enabled=True,minLevel=0,description='临时门户验收'))
 for key in ['portals:read','records:read','model:'+mid+':read',menu['id']]:grant(key,uid)
 scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL',configuration={}));grant(scope['resourceId'],uid)
 today=datetime.now(timezone(timedelta(hours=8))).date();past=str(today-timedelta(days=2));future=str(today+timedelta(days=2))
 expected=set()
 def record(owner=uid,**kw):
  d=dict(title=mid+' record',person=dict(id=owner,label=owner),status='待办',due=past,note='私密摘要');d.update(kw)
  r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=d));fx.register('records',r['id']);return r['id']
 for _ in range(12):expected.add(record())
 record('admin');record(due=future);record(status='已完成');record(actual=str(today));record(due=None)
 audience=[dict(type='USER',id=u,minLevel=0,maxLevel=100,descendants=False) for u in ['admin',uid]]
 c=dict(name=mid,categoryId=categories[1][1],theme='blue',columns=12,audience=audience,widgets=[dict(id='overdue',type='records',title='延期记录',span=12,sourceId=mid,recordView='mine',appearance=dict(density='compact'),recordDisplay=dict(fields=['person','note'],statusField='status',dueField='due',completedField='actual',closedValues=['已完成'],overdueOnly=True))])
 c['widgets'].append(dict(id='self_total',type='kpi',title='仅本人汇总',span=12,analysis=dict(metrics=[dict(id='self_count',label='本人记录',domain='sales',sourceType='model',sourceId=mid,schemaVersion=1,aggregation='count',scopeMode='currentUser',scopePersonField='person',timeMode='snapshot',unit='条')])))
 portal=req('POST','/admin/portals',c);portal=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=portal['version']))
 path='/portal/'+portal['id']+'/records/overdue'
 first=req('GET',path,s=employee);second=req('GET',path+'?page=2',s=employee)
 check('Mine and deadline filters precede count and pagination',first['total']==12 and len(first['items'])==10 and len(second['items'])==2 and {r['id'] for r in first['items']+second['items']}==expected)
 for size in [10,50,100,1000]:
  p=req('GET',path+'?pageSize='+str(size),s=employee);check('Supported SQL page size '+str(size),p['total']==12 and p['pageSize']==size and len(p['items'])==min(size,12))
 check('Admin mine view cannot see another assignee as own',req('GET',path)['total']==1)
 metric_path='/portal/'+portal['id']+'/analytics/self_total?from=2026-01-01&to=2026-12-31'
 check('Personal aggregate filters assignee, not record creator',req('GET',metric_path,s=employee)['metrics'][0]['value']==16)
 check('Administrator still sees only own personal aggregate',req('GET',metric_path)['metrics'][0]['value']==1)
 req('GET',metric_path+'&person=admin',s=employee,status=400)
 check('Caller cannot choose another employee in personal-only page',True)
 invalid=deepcopy(c);invalid['widgets'][1]['analysis']['metrics'][0]['scopePersonField']='';req('POST','/admin/portals',invalid,status=400)
 check('Personal aggregate requires an attribution field',True)
 
 req('GET',path+'?pageSize=20',s=employee,status=400);req('GET',path,s=client(),status=401)
 check('Invalid page size and anonymous read rejected',True)
 grant(menu['id'],uid,False);req('GET',path,s=employee,status=403);grant(menu['id'],uid)
 check('Menu revocation immediately denies direct portal data access',True)
 for title,change in [
  ('unknown view',lambda w:w.update(recordView='missing')),
  ('unknown summary field',lambda w:w['recordDisplay'].update(fields=['missing'])),
  ('date type',lambda w:w['recordDisplay'].update(dueField='title')),
  ('missing completion rule',lambda w:w['recordDisplay'].update(completedField='',closedValues=[]))]:
  invalid=deepcopy(c);change(invalid['widgets'][0]);req('POST','/admin/portals',invalid,status=400);check('Reject '+title,True)
 current=req('GET','/admin/portals/'+portal['id']);hidden=deepcopy(current['configuration']);hidden['widgets'][0]['audience']=[audience[0]]
 saved=req('PUT','/admin/portals/'+portal['id'],dict(version=current['version'],configuration=hidden));saved=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=saved['version']))
 req('GET',path,s=employee,status=404);check('Hidden component endpoint cannot bypass audience',True)
 saved=req('PUT','/admin/portals/'+portal['id'],dict(version=saved['version'],configuration=current['configuration']));req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=saved['version']))
 restrict_field(mid,'note')
 redacted=req('GET',path,s=employee)
 check('Restricted summaries and values are removed',all(f['key']!='note' for f in redacted['summaryFields']) and all('note' not in r['data'] for r in redacted['items']))
 restrict_field(mid,'due');req('GET',path,s=employee,status=403)
 check('Hidden deadline cannot leak record counts',True)
 restrict_field(mid,'person');check('Hidden identity also denies personal aggregate',req('GET',metric_path,s=employee)['metrics'][0]['status']=='DENIED')
 check('New reads are audited',rows("SELECT count(*) n FROM audit_event WHERE actor='"+uid+"' AND action='portal:read' AND stage='RESULT'")[0]['n']>0)

if __name__=='__main__':
 a=login('admin')
 try:
  with employee_identity(a) as (uid,employee):main(uid,employee)
 finally:
  for resource,user in reversed(grants):grant(resource,user,False)
  if portal:
   p=req('GET','/admin/portals/'+portal['id']);req('DELETE','/admin/portals/'+portal['id']+'?version='+str(p['version']))
  if menu:
   m=req('GET','/admin/menus/'+menu['id']);req('DELETE','/admin/menus/'+menu['id']+'?version='+str(m['version']))
  fx.cleanup()
  for kind,id in reversed(categories):
   c=req('GET','/admin/engine-categories/'+kind+'/'+id);req('DELETE','/admin/engine-categories/'+kind+'/'+id+'?version='+str(c['version']))
  (OUT/'portal-record-checks.json').write_text(json.dumps(dict(checks=checks,fixture=fx.id),ensure_ascii=False,indent=2),'utf-8')
