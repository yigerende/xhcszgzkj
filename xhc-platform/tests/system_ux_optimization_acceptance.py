"""Actual HTTP acceptance; exact registered local fixtures, never imported business records."""
import json,sys,uuid
from copy import deepcopy as cp
from urllib.parse import urlencode
from smoke import ROOT,login,call,client
from fixture_cleanup import FixtureCleanup

OUT=ROOT/'docs/verification/system-ux-optimization-20261119';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
 a=login('admin');fx=FixtureCleanup();mid='ux_'+uuid.uuid4().hex[:8];fid=mid+'_flow';key='list:'+mid;success=False;menus=[]
 def req(method,path,body=None,status=200,session=None):
  r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:900]);return r.json() if r.content else None
 def field(k,t,options=None):return dict(key=k,label=k,type=t,required=k=='title',width=1,options=options or [])
 def query(filters):return req('GET','/models/'+mid+'/records?'+urlencode(dict(filters=json.dumps(filters),page=1,pageSize=50)))
 def node(n,fields):return dict(id=n,name=n,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields=fields,before=[],after=[])
 try:
  check('Unconnected anonymous cannot read preferences',call(client(),'GET','/api/preferences?key='+key).status_code==401)
  blank=req('GET','/preferences?key='+key);check('New personal setting is empty',blank==dict(version=0,value={}))
  saved=req('PUT','/preferences',dict(key=key,version=0,value=dict(views=[dict(id='mine',name='我的筛选',q='private')])));check('Personal preferences persist with version',saved['version']==1 and saved['value']['views'][0]['q']=='private')
  req('PUT','/preferences',dict(key=key,version=0,value={}),409);check('Concurrent stale preference cannot overwrite',req('GET','/preferences?key='+key)==saved)
  req('PUT','/preferences',dict(key=key,version=1,value=dict(businessData='forbidden')),400);check('Preference rejects business payload',True)
  mc=req('GET','/admin/models/crm_approval')['category_id'];fc=req('GET','/admin/flow-designs/mk_trade_orders')['category_id']
  fields=[field('title','text'),field('amount','money'),field('start','date'),field('end','date'),field('state','select',['新建','完成']),field('owner','person'),field('tags','multiselect',['A','B']),field('flag','boolean')]
  line=field('lines','subtable');code=field('code','text');code['scan']=dict(formats=['QR_CODE'],mode='TEXT');line['config']=dict(fields=[code,field('qty','number')],editing=dict(copyRows=True,pasteRows=True,bulkDelete=True,freezeFirstColumn=True,totals=True,continuousScan=dict(codeField='code',quantityField='qty',duplicate='ACCUMULATE',feedback=True)));fields.append(line)
  schema=dict(titleField='title',columns=2,fields=fields,view=dict(columns=[dict(field=k,label=k,width=160) for k in ['title','amount','state','start']],filters=['title','amount','state','start','owner','tags','flag'],sort='number',direction='DESC'),workspace=dict(ownerField='owner',planStart='start',planEnd='end',views=[dict(id='board',name='看板',type='BOARD',columns=['title','amount','state'],filters={},groupField='state'),dict(id='schedule',name='排期',type='SCHEDULE',columns=['title','start','end','owner'],filters={}),dict(id='only_new',name='固定新建',type='LIST',columns=['title','state'],filters={'state':'新建'})]))
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 体验优化验收',description='隔离配置，可精确清理',categoryId=mc,schema=schema));fx.register('models',mid);m=req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  for view in ['board','schedule','only_new']:
   menu=req('POST','/admin/menus',dict(name='TEMP 体验视图 '+view,kind='TOP_MENU',parentId=None,pageKey='model-view:'+mid+':'+view,icon='grid',sortOrder=9999,enabled=True,minLevel=0,description='Temporary acceptance only',displayArea='HIDDEN'));menus.append(menu['id'])
  check('Detail conveniences publish as generic model configuration',m['published_version']==1)
  records=[]
  for i in range(23):
   data=dict(title=('Alpha' if i<12 else 'Beta')+' '+str(i),amount=i,start='2026-11-01',end='2026-11-30',state='新建' if i<12 else '完成',owner={'id':'admin','label':'ignored'},tags=['A'] if i%2==0 else ['B'],flag=i%2==0,lines=[])
   if i==22:data.pop('amount')
   r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,draft=True));fx.register('records',r['id']);records.append(r)
  check('List default is real ten-row pagination',len(req('GET','/models/'+mid+'/records')['items'])==10)
  check('Number interval is inclusive and excludes empty',query({'amount':dict(op='between',value=['5','10'])})['total']==6)
  check('Numeric lower bound zero retained',query({'amount':dict(op='between',value=['0','0'])})['total']==1)
  check('Contains handles normal text',query({'title':dict(op='contains',value='Alpha')})['total']==12)
  check('Search input cannot inject SQL',query({'title':dict(op='contains',value="%' OR true--")})['total']==0)
  check('Empty numeric field is distinct from zero',query({'amount':dict(op='empty')})['total']==1)
  check('Multiple options match actual arrays',query({'tags':dict(op='in',value=['A'])})['total']==12)
  check('Person lookup uses stable ID',query({'owner':dict(op='eq',value='admin')})['total']==23)
  check('Boolean false is a valid filter',query({'flag':dict(op='eq',value=False)})['total']==11)
  req('GET','/models/'+mid+'/records?'+urlencode(dict(filters=json.dumps({'start':dict(op='gte',value='2026-02-30')}))),status=400);check('Invalid date is rejected before query',True)
  req('GET','/models/'+mid+'/records?'+urlencode(dict(filters=json.dumps({'unknown':'secret'}))),status=400);check('Unconfigured filter cannot query hidden paths',True)
  base='/models/'+mid+'/workspaces/'
  groups=req('GET',base+'board/groups')['groups'];check('Board totals span all list pages',{r['value']:r['total'] for r in groups}=={'新建':12,'完成':11})
  r=req('GET',base+'board/group-records?'+urlencode(dict(group='新建',page=2,pageSize=10)));check('Board column pagination returns remaining rows',r['total']==12 and len(r['items'])==2)
  r=req('GET',base+'only_new/records?'+urlencode(dict(filters=json.dumps({'state':'完成'}))));check('Requested filters cannot replace fixed restriction',r['total']==0)
  r=req('GET',base+'schedule/schedule?from=2026-11-10&to=2026-11-15');check('Schedule includes overlapping tasks from complete range',r['total']==23 and len(r['items'])==10 and r['workload'][0]['total']==23)
  check('Schedule outside window returns no tasks',req('GET',base+'schedule/schedule?from=2026-12-01&to=2026-12-31')['total']==0)
  req('GET',base+'schedule/schedule?from=2026-12-31&to=2026-01-01',status=400);check('Reversed schedule range rejected',True)
  rights={f['key']:'EDIT' for f in fields};app=node('napplication',rights);app['approver']=dict(type='EVERYONE',id='',includeDescendants=False);app['opinion']=dict(required='ALL',hideHistory=False,visibleNodes=[],hidePeer=False,placeholder='请填写意见',phrases=[]);review=node('nreview',{k:'READ' for k in rights});archive=node('narchive',{k:'READ' for k in rights});archive['approver']=dict(type='APPLICANT',id='',includeDescendants=False)
  definition=dict(modelId=mid,modelVersion=1,application=app,archive=archive,nodes=[review],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],formLogic=dict(rules=[],dataLinks=[]))
  f=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 草稿续填验收',categoryId=fc,definition=definition));fx.register('flows',fid);f=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=f['version']))
  check('Readiness resolves static operator without execution',not req('GET',f'/flows/{fid}/readiness?version=1')['blocked'])
  draftKey=str(uuid.uuid4());draft=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=draftKey,draft=True,data={'title':'续填验证'},workflow=dict(id=fid,version=1,revision=0)));fx.register('records',draft['id'])
  check('Unified drafts includes original record',any(r['record_id']==draft['id'] for r in req('GET','/flows/drafts?pageSize=100')['items']))
  resumed=req('GET','/flows/drafts/'+draft['id']);check('Draft resumes same ID and signature rule',resumed['record']['id']==draft['id'] and resumed['definition']['schema']['workflowOpinion']['required']=='ALL')
  repeated=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=draftKey,draft=True,data={'title':'续填验证'},workflow=dict(id=fid,version=1,revision=0)));check('Uncertain create retry returns same draft',repeated['id']==draft['id'])
  updated=req('PUT','/models/'+mid+'/records/'+draft['id'],dict(version=draft['version'],data={'title':'继续填写'},draft=True,workflow=dict(id=fid,version=1,revision=0)));check('Continuation updates original record',updated['id']==draft['id'] and updated['version']==draft['version']+1)
  req('PUT','/models/'+mid+'/records/'+draft['id'],dict(version=draft['version'],data={'title':'旧页面覆盖'},draft=True,workflow=dict(id=fid,version=1,revision=0)),409);check('Stale draft edit cannot overwrite',True)
  run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=draft['id'],recordVersion=updated['version'],requestId=str(uuid.uuid4()),comment='隔离验证'));fx.register('runs',run['id']);check('Submitted draft no longer listed',all(r['record_id']!=draft['id'] for r in req('GET','/flows/drafts?pageSize=100')['items']))
  req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',patch={},comment='隔离验证'));check('Draft to approved workflow completes normally',req('GET','/flows/runs/'+run['id'])['status']=='APPROVED')
  current=cp(f['definition']);current['startMode']='BUSINESS';f=req('POST','/admin/flow-designs/'+fid+'/current-config',dict(version=f['version'],targetVersion=1,activeVersion=1,name=f['name'],definition=current))
  check('Business-only flow excluded from manual catalog',req('GET','/flows/start-options/page?ids='+fid)['total']==0)
  req('GET',f'/flows/{fid}/start-form?version=1&revision=1',status=409);check('Manual form cannot bypass source-only workflow',True)
  stats=req('GET','/crm/records/customers/stats');check('Imported customers are not all overdue',stats['total']==562 and stats['overdue']<stats['total'] and 'unfollowed' in stats and 'due' in stats)
  overview=req('GET','/admin/overview');check('Admin overview distinguishes business and technical definitions',overview['processDefinitions']>overview['workflows'] and overview['portals']>=19)
  if '--keep-ui' in sys.argv:
   (ROOT/'.local/ux-optimization-ui.json').write_text(json.dumps(dict(model=mid,flow=fid,menus=menus,fixtures=str(fx.path.with_suffix('.registered.json')))),'utf8')
  success=True
 finally:
  req('PUT','/preferences',dict(key=key,version=req('GET','/preferences?key='+key)['version'],value={}))
  if not(success and '--keep-ui' in sys.argv):
   for menu in reversed(menus):
    current=req('GET','/admin/menus/'+menu);req('DELETE','/admin/menus/'+menu+'?version='+str(current['version']))
   fx.cleanup();check('Exact isolated fixtures archived; audit retained',True)
  call(a,'POST','/api/auth/logout')
if __name__=='__main__':main()
