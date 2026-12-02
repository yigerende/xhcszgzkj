"""V29 portal categories, real presets, current audience, publication, paging and audit."""
import json,uuid
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,check,checks
from audit import sql,literal,events
from access_fixtures import revoked_role_permission
OUT=ROOT/'docs/verification/portal-presets';OUT.mkdir(parents=True,exist_ok=True)
TAG='PP-'+uuid.uuid4().hex[:7]
def main():
 check('Isolated retained local database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 a=login('admin');a2=login('admin');e=login('employee');cats=[];portals=[];preset_before=None
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}))
  check(method+' '+path+' -> '+str(status),r.status_code==status)
  if r.status_code!=status:print(r.text[:200])
  return r.json()
 def cat(name,parent=None,kind='portals'):
  r=req('POST','/admin/engine-categories/'+kind,{'name':name,'description':'V29 test fixture','sortOrder':100,'parentId':parent});cats.append((kind,r['id']));return r
 def layout(category,name):return {'categoryId':category,'name':name,'theme':'blue','isDefault':False,'autoAssign':False,'priority':0,'audience':[{'type':'USER','id':'employee','minLevel':0,'maxLevel':100,'descendants':False}],'widgets':[{'id':'text','type':'text','title':'Test content','span':12,'blocks':[{'type':'paragraph','text':name}]}]}
 try:
  preset=req('GET','/admin/portals?pageSize=100')['items'];actual={p['preset_key']:p for p in preset if p.get('preset_key')}
  check('All five persisted and published',set(actual)=={'employee','marketing','research','operations','ceo'} and all(p['enabled'] and p['published_version'] for p in actual.values()))
  check('Employee default is a real configuration',req('GET','/portal/layout',session=e)['id']==actual['employee']['id'])
  check('Employee sees only default portal',req('GET','/portal/options',session=e)['total']==1)
  req('GET','/portal/layout?portalId='+actual['ceo']['id'],session=e,status=404)
  req('GET','/admin/engine-categories/portals',session=e,status=403)
  req('POST','/admin/portals/initialize',session=e,status=403)
  for key,p in actual.items():check('Admin can select '+key,req('GET','/portal/layout?portalId='+p['id'])['id']==p['id'])
  before=req('GET','/admin/portals/'+actual['marketing']['id']);preset_before=deepcopy(before)
  changed=deepcopy(before['configuration']);changed['banner']['title']=TAG
  draft=req('PUT','/admin/portals/'+before['id'],{'version':before['version'],'configuration':changed})
  result=req('POST','/admin/portals/initialize');after=req('GET','/admin/portals/'+before['id'])
  check('Reinitialize creates no duplicate and preserves edits',not result['created'] and after==draft)
  check('Draft changes do not alter published title',req('GET','/portal/layout?portalId='+before['id'])['configuration']['banner']['title']!=TAG)
  root=cat(TAG+' root');child=cat(TAG+' child',root['id']);other=cat(TAG+' other');foreign=cat(TAG+' model',kind='models')
  req('PUT','/admin/engine-categories/portals/'+root['id'],{'name':root['name'],'description':'','sortOrder':100,'version':root['version'],'parentId':child['id']},status=400)
  req('DELETE','/admin/engine-categories/portals/'+root['id']+'?version=1',status=400)
  req('POST','/admin/engine-categories/portals',{'name':root['name'],'description':'','sortOrder':10},status=409)
  req('POST','/admin/portals',layout(foreign['id'],TAG),status=400)
  missing=layout(child['id'],TAG);del missing['categoryId'];req('POST','/admin/portals',missing,status=400)
  for i in range(12):
   p=req('POST','/admin/portals',layout(child['id'],TAG+str(i)));portals.append(p['id'])
  exact=req('GET','/admin/portals?categoryId='+root['id']);sub=req('GET','/admin/portals?categoryId='+root['id']+'&descendants=true');second=req('GET','/admin/portals?categoryId='+root['id']+'&descendants=true&page=2')
  check('Subtree paging happens on server',exact['total']==0 and sub['total']==12 and len(sub['items'])==10 and len(second['items'])==2 and not ({p['id'] for p in sub['items']}&{p['id'] for p in second['items']}))
  for size in [10,50,100,1000]:check('Portal list size '+str(size),req('GET','/admin/portals?pageSize='+str(size))['pageSize']==size)
  req('GET','/admin/portals?pageSize=20',status=400)
  search=req('GET','/admin/engine-categories/portals?q='+TAG);check('Search includes ancestor path',any(x['id']==child['id'] and root['name'] in x['path'] for x in search['items']))
  excluded=req('GET','/admin/engine-categories/portals?q='+TAG+'&excludeId='+root['id']);check('Parent selector excludes self and descendants',not {root['id'],child['id']}&{x['id'] for x in excluded['items']})
  req('DELETE','/admin/engine-categories/portals/'+child['id']+'?version=1',status=409)
  p=req('GET','/admin/portals/'+portals[0]);p=req('POST','/admin/portals/'+p['id']+'/publish',{'version':p['version']})
  check('Manual portal does not replace default',req('GET','/portal/layout',session=e)['id']==actual['employee']['id'])
  check('Employee can explicitly open allowed manual portal',req('GET','/portal/layout?portalId='+p['id'],session=e)['id']==p['id'])
  release=req('GET','/portal/layout?portalId='+p['id'],session=e)
  r=call(a,'PUT','/api/admin/engine-categories/portals/assign/'+p['id'],json={'categoryId':other['id'],'version':p['version']});check('Assign category',r.status_code==200)
  check('Category assignment recorded in business audit',any(x['stage']=='BUSINESS' and x['action']=='category:assign' for x in events(r)))
  check('Assigning category preserves published configuration',req('GET','/portal/layout?portalId='+p['id'],session=e)==release)
  req('PUT','/admin/portals/'+p['id'],{'version':p['version'],'configuration':p['configuration']},status=409)
  p=req('GET','/admin/portals/'+p['id']);body={'version':p['version'],'configuration':p['configuration']}
  with ThreadPoolExecutor(2) as pool:rs=list(pool.map(lambda session:call(session,'PUT','/api/admin/portals/'+p['id'],json=body),[a,a2]))
  check('Competing saves preserve optimistic version',sorted(r.status_code for r in rs)==[200,409])
  p=req('GET','/admin/portals/'+p['id']);c=p['configuration'];c['audience']=[{'type':'USER','id':'admin','minLevel':0,'maxLevel':100,'descendants':False}]
  p=req('PUT','/admin/portals/'+p['id'],{'version':p['version'],'configuration':c});req('POST','/admin/portals/'+p['id']+'/publish',{'version':p['version']})
  req('GET','/portal/layout?portalId='+p['id'],session=e,status=404)
  with revoked_role_permission(sql,'EMPLOYEE','portals:read'):
   req('GET','/portal/options',session=e,status=403);req('GET','/portal/layout',session=e,status=403)
  with revoked_role_permission(sql,'ADMIN','portals:manage'):req('GET','/admin/engine-categories/portals',status=403)
 finally:
  if preset_before:
   p=req('GET','/admin/portals/'+preset_before['id']);req('PUT','/admin/portals/'+p['id'],{'version':p['version'],'configuration':preset_before['configuration']})
  for id in reversed(portals):
   p=req('GET','/admin/portals/'+id);req('DELETE','/admin/portals/'+id+'?version='+str(p['version']))
  for kind,id in reversed(cats):
   p=req('GET','/admin/engine-categories/'+kind+'/'+id);req('DELETE','/admin/engine-categories/'+kind+'/'+id+'?version='+str(p['version']))
  (OUT/'acceptance.json').write_text(json.dumps({'checks':checks},ensure_ascii=False,indent=2),encoding='utf8')
 print(str(len(checks))+' V29 portal checks passed')
if __name__=='__main__':main()
