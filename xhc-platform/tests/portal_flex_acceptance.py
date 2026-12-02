"""Portal source/visibility contract and calendar concurrency, isolated retained fixtures."""
import json,uuid,base64,os
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from smoke import ROOT,login,call,check,checks
from audit import sql
from access_fixtures import revoked_role_permission
OUT=ROOT/os.environ.get('XHC_PORTAL_REPORT','docs/verification/collaboration');TAG='PF-'+uuid.uuid4().hex[:7]
def main():
 check('Isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 OUT.mkdir(parents=True,exist_ok=True);a=login('admin');e=login('employee');a2=login('admin');created=[];events=[];category=call(a,'POST','/api/admin/engine-categories/portals',json={'name':TAG,'description':'Portal fixture','sortOrder':100}).json()['id']
 def req(s,m,p,b=None):return call(s,m,'/api'+p,**({'json':b} if b is not None else {}))
 def good(name,r,status=200):
  if r.status_code!=status:print(r.status_code,r.text[:160],flush=True)
  check(name,r.status_code==status);return r.json()
 def scope(user):return [{'type':'USER','id':user,'minLevel':0,'maxLevel':100,'descendants':False}]
 def widget(id,type,**kw):return {'id':id,'type':type,'title':TAG+' '+type,'span':8,'mobileVisible':True,'mobileOrder':0,'menuIds':[],**kw}
 try:
  for kind in ['MODEL','MENU','NOTICE_CATEGORY']:
   r=good('Paged source selector '+kind,req(a,'GET','/admin/portals/sources?kind='+kind));check('Source list default 10',r['pageSize']==10 and len(r['items'])<=10)
  good('Employee denied design sources',req(e,'GET','/admin/portals/sources?kind=MODEL'),403)
  image=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRMsAAAAASUVORK5CYII=')
  f=good('Portal image upload',call(a,'POST','/api/files',files={'file':('portal.png',image,'image/png')}))
  c={'name':TAG,'theme':'blue','columns':24,'gap':16,'padding':8,'maxWidth':1600,'background':'#f3f5fa','banner':{'visible':False,'title':'公司工作台','subtitle':'自定义内容','showGreeting':False},'pages':[{'id':'main','title':'我的工作'},{'id':'business','title':'业务'}],'priority':1000,'isDefault':False,'audience':scope('employee'),'widgets':[widget('shared','text',blocks=[{'type':'heading','text':'企业门户'}],pageId='main'),widget('secret','text',audience=scope('admin'),blocks=[{'type':'paragraph','text':'This must not reach employee'}],imageId=f['id'],pageId='main'),widget('business','crmRecords',sourceId='customers',mode='mine',height=360,pageId='business')]}
  p=good('Save flexible portal',req(a,'POST','/admin/portals',{**c,'categoryId':category}));created.append(p['id'])
  good('Publish flexible portal',req(a,'POST','/admin/portals/'+p['id']+'/publish',{'version':p['version']}))
  r=good('Read assigned portal',req(e,'GET','/portal/layout'));cfg=r['configuration'];check('24 columns, pages and banner persisted',cfg['columns']==24 and len(cfg['pages'])==2 and not cfg['banner']['visible']);check('Component audience filtered on server',[w['id'] for w in cfg['widgets']]==['shared','business']);check('Audience metadata omitted','audience' not in cfg and all('audience' not in w for w in cfg['widgets']))
  good('Hidden component image denied',req(e,'GET','/portal/files/'+f['id']),404)
  p=good('Read portal draft',req(a,'GET','/admin/portals/'+p['id']));c=p['configuration'];c['widgets'][1]['audience']=[];p=good('Adjust component audience',req(a,'PUT','/admin/portals/'+p['id'],{'version':p['version'],'configuration':c}));p=good('Publish visible image',req(a,'POST','/admin/portals/'+p['id']+'/publish',{'version':p['version']}));check('Visible portal image served',req(e,'GET','/portal/files/'+f['id']).status_code==200);good('Other assigned portal cannot access image',req(a,'GET','/portal/files/'+f['id']),404)
  with revoked_role_permission(sql,'EMPLOYEE','portals:read'):good('Image current function grant enforced',req(e,'GET','/portal/files/'+f['id']),403)
  for name,mutate in [('unknown endpoint',lambda b:b['widgets'][0].update(endpoint='http://localhost/admin')),('invalid color',lambda b:b.update(background='url(javascript:x)')),('invalid page',lambda b:b['widgets'][0].update(pageId='absent')),('unsupported html block',lambda b:b['widgets'][0].update(blocks=[{'type':'html','text':'<script>x</script>'}])),('overflow span',lambda b:b['widgets'][0].update(span=25)),('unregistered crm',lambda b:b['widgets'][2].update(sourceId='secret'))]:
   bad=deepcopy(c);mutate(bad);good('Reject '+name,req(a,'POST','/admin/portals',{**bad,'categoryId':category}),400)
  empty=deepcopy(c);empty['widgets']=[widget('x','records')];p2=good('Unconfigured source may be drafted',req(a,'POST','/admin/portals',{**empty,'categoryId':category}));created.append(p2['id']);good('Unconfigured source cannot publish',req(a,'POST','/admin/portals/'+p2['id']+'/publish',{'version':p2['version']}),400)
  badfile=good('Non-image file fixture',call(a,'POST','/api/files',files={'file':('test.png',b'<script>bad</script>','image/png')}));invalid=deepcopy(c);invalid['widgets'][0]['imageId']=badfile['id'];good('Image magic validation',req(a,'POST','/admin/portals',{**invalid,'categoryId':category}),400)
  notice=good('Nonmatching category is server filtered',req(e,'GET','/notices?categoryId='+str(uuid.uuid4())));check('Category filter total zero',notice['total']==0)
  start=datetime.now(timezone.utc)+timedelta(days=1);body={'title':TAG+' calendar','startsAt':start.isoformat(),'endsAt':(start+timedelta(hours=1)).isoformat(),'participants':[],'requestId':str(uuid.uuid4())}
  with ThreadPoolExecutor(2) as pool:rs=list(pool.map(lambda s:req(s,'POST','/calendar',body),[a,a2]))
  check('Concurrent calendar command replays one object',all(r.status_code==200 for r in rs) and rs[0].json()['id']==rs[1].json()['id']);event=rs[0].json();events.append(event['id'])
  with ThreadPoolExecutor(2) as pool:rs=list(pool.map(lambda pair:req(pair[0],'PUT','/calendar/'+event['id'],{**body,'version':event['version'],'title':TAG+pair[1]}),[(a,' first'),(a2,' second')]))
  check('Calendar competing edit has one conflict',sorted(r.status_code for r in rs)==[200,409])
  clients=good('Current accessible customers',req(a,'GET','/crm/records/customers'))
  if clients['items']:
   customer=clients['items'][0];linked=good('Calendar link validates customer',req(a,'POST','/calendar',{**body,'requestId':str(uuid.uuid4()),'targetType':'CRM','targetKind':'customers','targetId':customer['id']}));events.append(linked['id']);target=good('Calendar exact customer link',req(a,'GET','/calendar/'+linked['id']+'/target'));check('Exact record route',target['path'].endswith('?record='+customer['id']))
   with revoked_role_permission(sql,'ADMIN','crm:customers:read'):good('Calendar link revoked permission denied',req(a,'GET','/calendar/'+linked['id']+'/target'),403)
 finally:
  for id in created:
   r=req(a,'GET','/admin/portals/'+id);req(a,'DELETE','/admin/portals/'+id+'?version='+str(r.json()['version']))
  for id in events:
   r=req(a,'GET','/calendar/'+id);req(a,'POST','/calendar/'+id+'/status',{'version':r.json()['version'],'status':'CANCELLED'})
  req(a,'DELETE','/admin/engine-categories/portals/'+category+'?version=1')
  (OUT/'portal-flex.json').write_text(json.dumps({'checks':checks},ensure_ascii=False,indent=2),encoding='utf8')
 print(str(len(checks))+' portal flexibility checks passed',flush=True)
if __name__=='__main__':main()
