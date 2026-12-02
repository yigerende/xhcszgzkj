"""Local HTTP acceptance for the permission-filtered application directory. Exact-ID cleanup."""
import json, secrets, uuid
from urllib.parse import urlencode
from smoke import ROOT, login, call, client, check, checks
from fixture_cleanup import FixtureCleanup
from audit import sql

OUT=ROOT/'docs/verification/flow-start-catalog'
tag='catalog_'+uuid.uuid4().hex[:8]
fixture=FixtureCleanup();categories=[];users=[];a=None

def req(method,path,body=None,session=None,status=200):
 r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 check(method+' '+path+' -> '+str(status),r.status_code==status)
 return r.json() if r.content else {}

def cat(kind,name,parent=None):
 c=req('POST','/admin/engine-categories/'+kind,dict(name=name,description='目录验收后清理',sortOrder=9999,parentId=parent))
 categories.append((kind,c));return c

def grant(resource,user=None):
 p='/admin/access/resources/'+resource;v=req('GET',p)
 rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]
 if user:rules.append(dict(subjectType='USER',subjectId=user,minLevel=0,maxLevel=100,includeDescendants=False))
 req('PUT',p,{**v['resource'],'rules':rules})

def main():
 global a
 check('Local isolated database',sql('SELECT current_database()')=='xhc_enterprise')
 a=login('admin');username=tag+'_user';password=secrets.token_urlsafe(24)
 org=next(u['orgId'] for u in req('GET','/admin/users') if u['username']=='admin')
 req('POST','/admin/users',dict(username=username,displayName='流程目录验收',orgId=org,securityLevel=30,roles=['EMPLOYEE'],positions=[],password=password));users.append(username)
 e=client();csrf=call(e,'GET','/api/auth/csrf').json()
 check('Temporary employee login',call(e,'POST','/api/auth/login',data=dict(username=username,password=password),headers={csrf['headerName']:csrf['token']}).status_code==200)
 mc=cat('models',tag+' models');root=cat('flows',tag+' root');child=cat('flows',tag+' child',root['id']);hidden=cat('flows',tag+' hidden');empty=cat('flows',tag+' empty')
 mid=tag+'_model';schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
 m=req('POST','/admin/models',dict(id=mid,name=tag,description='临时目录验收',categoryId=mc['id'],schema=schema));fixture.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 for action in ['read','create','edit']:grant('model:'+mid+':'+action,username)
 flows=[]
 definition=dict(modelId=mid,modelVersion=1,nodes=[dict(id='nreview',name='审批',approver=dict(type='USER',id='admin',includeDescendants=False),fields={'title':'READ'},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 for i in range(14):
  fid=tag+'_f'+str(i).zfill(2);category=hidden if i==12 else child
  f=req('POST','/admin/flow-designs',dict(id=fid,name=tag+' 申请 '+str(i).zfill(2),categoryId=category['id'],definition=definition));fixture.register('flows',fid);flows.append(fid)
  if i!=13:req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=f['version']))
  if i<12:grant('flow:'+fid+':start',username)
 def listing(**params):return req('GET','/flows/start-options/page?'+urlencode(dict(q=tag,**params)),session=e)
 one=listing();two=listing(page=2)
 check('Authorized SQL total and default ten',one['total']==12 and len(one['items'])==10 and one['pageSize']==10)
 check('Second page complete without duplicates',len(two['items'])==2 and not {x['id'] for x in one['items']}&{x['id'] for x in two['items']})
 for size in [10,50,100,1000]:check('Page size '+str(size),listing(pageSize=size)['pageSize']==size)
 tree=req('GET','/flows/start-categories?'+urlencode(dict(q=tag)),session=e)
 check('No hidden or empty category leakage',len(tree['items'])==1 and tree['items'][0]['id']==root['id'] and tree['items'][0]['flow_count']==12 and tree['items'][0]['child_count']==1)
 subtree=req('GET','/flows/start-categories?parentId='+root['id'],session=e)
 check('Lazy child tree',len(subtree['items'])==1 and subtree['items'][0]['id']==child['id'])
 check('Ancestor filter includes child flows',listing(categoryId=root['id'])['total']==12)
 check('Child filter same total',listing(categoryId=child['id'])['total']==12)
 check('Unknown category empty',listing(categoryId=str(uuid.uuid4()))['total']==0)
 check('Search by flow',req('GET','/flows/start-options/page?'+urlencode(dict(q=tag+' 申请 03')),session=e)['total']==1)
 check('Search by category',req('GET','/flows/start-options/page?'+urlencode(dict(q=tag+' child')),session=e)['total']==12)
 check('Percent treated literally',req('GET','/flows/start-options/page?q=%25',session=e)['total']==0)
 for p in ['/flows/start-options/page?pageSize=20','/flows/start-categories?page=0','/flows/start-options/page?categoryId=invalid']:req('GET',p,session=e,status=400)
 req('GET','/flows/start-options/'+flows[12],session=e,status=404)
 req('GET','/flows/start-options/'+flows[13],status=404)
 option=req('GET','/flows/start-options/'+flows[0],session=e)
 check('Deep link resolves chosen release',option['id']==flows[0] and option['model_id']==mid and option['model_version']==1)
 req('GET','/flows/'+flows[0]+'/start-schema?'+urlencode(dict(version=option['version'],revision=option['revision'])),session=e)
 grant('flow:'+flows[0]+':start')
 check('Same-session revocation changes total',listing()['total']==11)
 req('GET','/flows/start-options/'+flows[0],session=e,status=404)
 grant('model:'+mid+':edit')
 check('Model revocation removes all flows',listing()['total']==0)
 check('Model revocation removes ancestors',req('GET','/flows/start-categories?'+urlencode(dict(q=tag)),session=e)['total']==0)
 # Workflow continues using its pinned immutable model release after a model upgrade.
 m=req('GET','/admin/models/'+mid)
 m=req('PUT','/admin/models/'+mid,dict(name=tag,description='新版',schema=schema,version=m['version']))
 req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 check('Pinned workflow versions remain discoverable',req('GET','/flows/start-options/page?'+urlencode(dict(q=tag)))['total']==13)
 check('Existing workflow keeps bound model release',req('GET','/flows/start-options/'+flows[1])['model_version']==1)
 check('Directory views create no records',sql("SELECT count(*) FROM model_record WHERE model_id='"+mid+"'")=='0')
 check('Catalog reads audited',int(sql("SELECT count(*) FROM audit_event WHERE action='flow:start-catalog' AND actor='"+username+"' AND stage='RESULT'"))>0)
 check('Category reads audited',int(sql("SELECT count(*) FROM audit_event WHERE action='flow:start-categories' AND actor='"+username+"' AND stage='RESULT'"))>0)

if __name__=='__main__':
 try:main()
 finally:
  try:fixture.cleanup()
  finally:
   if a:
    for user in users:
     u=next(x for x in req('GET','/admin/users') if x['username']==user)
     req('PUT','/admin/users/'+user+'/state',dict(version=u['version'],enabled=False))
    for kind,c in reversed(categories):
     current=req('GET','/admin/engine-categories/'+kind+'/'+c['id'])
     req('DELETE','/admin/engine-categories/'+kind+'/'+c['id']+'?version='+str(current['version']))
   OUT.mkdir(parents=True,exist_ok=True)
   (OUT/'acceptance.json').write_text(json.dumps(dict(checks=checks,fixtureId=fixture.id,usersDisabled=users),ensure_ascii=False,indent=2),'utf-8')
