"""Local HTTP/worker checks for atomic profile and directory changes; exact-ID cleanup."""
import json, uuid
import people_finance_continuity_acceptance as h
from smoke import login, call, check, checks

categories=[]
tag='directory_change_'+uuid.uuid4().hex[:8]

def field(key,kind='text',**extra):
 return dict(key=key,label=key,type=kind,required=key=='title',width=1,options=[],**extra)

def model(mid,fields):
 r=h.req('POST','/admin/models',dict(id=mid,name=tag+' '+mid,description='临时目录变更验收',categoryId=categories[0][1]['id'],schema=dict(titleField='title',fields=fields)))
 h.fixture.register('models',mid)
 h.req('POST','/admin/models/'+mid+'/publish',dict(version=r['version']));h.versions[mid]=1

def flow(fid,mid,fields,user,action=None):
 node=dict(id='nreview',name='目录变更验收',approver=dict(type='USER',id=user,includeDescendants=False),approverPolicy=dict(self='ALLOW'),fields={f['key']:'READ' for f in fields},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
 if action:node['hooks']=dict(after=[dict(id=action,version=1)])
 definition=dict(modelId=mid,modelVersion=1,nodes=[node],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 r=h.req('POST','/admin/flow-designs',dict(id=fid,name=tag+' '+fid,categoryId=categories[1][1]['id'],definition=definition))
 h.fixture.register('flows',fid);h.req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=r['version']));h.flow_versions[fid]=1

def main():
 h.a=login('admin')
 for kind in ['models','flows']:categories.append((kind,h.req('POST','/admin/engine-categories/'+kind,dict(name=tag,description='验收后清理',sortOrder=9999))))
 target=tag+'_target';source=tag+'_source'
 model(target,[field('title'),field('memo')])
 fields=[field('title'),field('target','reference',config=dict(source='MODEL',target=target)),field('person','person'),field('effective_date','date'),field('department','department'),field('position')]
 model(source,fields)
 action=tag+'_apply'
 d=dict(type='APPLY_CHANGE',placement='HOOK',targetReference='target',targetVersion=1,effectiveDate='effective_date',fields=dict(memo=dict(value='applied')),directory=dict(personField='person',orgField='department',positionField='position',enabled=False))
 r=h.req('POST','/admin/business-actions',dict(id=action,name=tag,modelId=source,modelVersion=1,definition=d));h.req('POST','/admin/business-actions/'+action+'/publish',dict(version=r['version']))
 fid=tag+'_flow';flow(fid,source,fields,'admin',action)
 disabled,session=h.user('EMPLOYEE');blocked,_=h.user('ADMIN');stale,_=h.user('EMPLOYEE')
 def request(person,date='2026-01-01',position=''):
  t=h.create(target,dict(title=tag+' target',memo='before'))
  s=h.create(source,dict(title=tag+' source',target=h.reference(t),person=dict(id=person,label=person),effective_date=date,department=dict(id='example',label='example'),position=position))
  h.approve(source,s,fid,h.a);return t,s
 t,s=request(disabled);h.wait_job(source,s,h.a)
 check('Successful change updates linked record',h.detail(target,t['id'])['data']['memo']=='applied')
 check('Disabled account loses existing session',call(session,'GET','/api/auth/me').status_code==401)
 # Pending real Flowable work prevents disabling and rolls back the target update.
 waiting=tag+'_pending';flow(waiting,source,fields,blocked)
 dummy=h.create(target,dict(title=tag+' pending target',memo='before'))
 pending=h.create(source,dict(title=tag+' pending',target=h.reference(dummy),person=dict(id=blocked,label=blocked),effective_date='2099-01-01',department=dict(id='example',label='example')))
 run=h.req('POST','/flows/runs',dict(workflowId=waiting,workflowVersion=1,recordId=pending['id'],recordVersion=pending['version'],requestId=str(uuid.uuid4())));h.fixture.register('runs',run['id'])
 t,s=request(blocked);h.wait_job(source,s,h.a,'FAILED')
 check('Unfinished-work rejection rolls back profile',h.detail(target,t['id'])['data']['memo']=='before')
 check('Blocked employee remains enabled',next(u for u in h.req('GET','/admin/users') if u['username']==blocked)['enabled'])
 # Directory versions are frozen at approval, separate from target record versions.
 t,s=request(stale,'2099-01-01');job=h.req('GET','/models/'+source+'/records/'+s['id']+'/action-jobs/page')['items'][0]
 u=next(u for u in h.req('GET','/admin/users') if u['username']==stale)
 h.req('PUT','/admin/users/'+stale+'/state',dict(version=u['version'],enabled=True));h.make_due(s,job);h.wait_job(source,s,h.a,'FAILED')
 check('Directory version conflict rolls back profile',h.detail(target,t['id'])['data']['memo']=='before')
 t,s=request('admin');h.wait_job(source,s,h.a,'FAILED')
 check('Delegated actor cannot disable self or partially update',h.detail(target,t['id'])['data']['memo']=='before')
 check('Administrator still enabled',next(u for u in h.req('GET','/admin/users') if u['username']=='admin')['enabled'])
 t,s=request(stale,position='missing_'+tag);h.wait_job(source,s,h.a,'FAILED')
 check('Invalid membership cannot partially update profile',h.detail(target,t['id'])['data']['memo']=='before')
 print('Directory change acceptance passed',len(checks),flush=True)

if __name__=='__main__':
 try:main()
 finally:
  try:h.fixture.cleanup()
  finally:
   if h.a:
    for name in h.users:
     u=next(u for u in h.req('GET','/admin/users') if u['username']==name)
     h.req('PUT','/admin/users/'+name+'/state',dict(version=u['version'],enabled=False))
    for kind,c in reversed(categories):h.req('DELETE','/admin/engine-categories/'+kind+'/'+c['id']+'?version='+str(c['version']))
   (h.OUT/(tag+'.json')).write_text(json.dumps(dict(checks=checks,fixtureId=h.fixture.id,usersDisabled=h.users),ensure_ascii=False,indent=2),'utf-8')
