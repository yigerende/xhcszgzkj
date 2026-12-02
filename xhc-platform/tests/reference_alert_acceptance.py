"""Live generic reference limits/alerts. Exact fixture cleanup; no production data."""
import json,uuid,time,secrets,sys
from datetime import date,timedelta
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from smoke import ROOT,login,call,client,check,checks
from fixture_cleanup import FixtureCleanup
sys.path.insert(0,str(ROOT/'scripts'))
from application_config import field,ref,num,select,table,view,person,date as datefield
from audit import sql,literal

OUT=ROOT/'docs/verification/supply-operations';OUT.mkdir(parents=True,exist_ok=True)
fixture=FixtureCleanup();a=None;categories=[];menus=[];users=[];tag='ref_'+uuid.uuid4().hex[:8]
def req(method,path,body=None,status=200,s=None):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:raise AssertionError(f'{method} {path} {r.status_code}: {r.text[:600]} expected {status}')
 return r.json() if r.content else {}
def grant(resource,users=None,roles=None):
 old=req('GET','/admin/access/resources/'+resource);r=old['resource'];rules=[dict(subjectType='ROLE',subjectId=x,minLevel=0,maxLevel=100,includeDescendants=False) for x in roles or ['ADMIN']]+[dict(subjectType='USER',subjectId=x,minLevel=0,maxLevel=100,includeDescendants=False) for x in users or []]
 req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=r['enabled'],minLevel=r['minLevel'],version=r['version'],rules=rules))
def model(mid,fields,**kw):
 schema=dict(titleField='title',columns=3,fields=[field('title','标题',required=True),*fields],serialization=dict(group=tag,field='title'),workspace=dict(views=[view('main','验收台账',['title'])],relations=[],metrics=[]),**kw)
 m=req('POST','/admin/models',dict(id=mid,name=mid,description='隔离验收后清理',categoryId=categories[0]['id'],schema=schema));fixture.register('models',mid)
 return req('POST','/admin/models/'+mid+'/publish',{'version':m['version']})
def rec(mid,data,status=200,s=None,key=None,version=None):
 if version is None:version=req('GET','/models/'+mid,s=s)['version']
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=version,requestId=key or str(uuid.uuid4()),data=data),status,s)
 if status==200:fixture.register('records',r['id'])
 return r
def patch(mid,r,data,status=200):return req('PUT','/models/'+mid+'/records/'+r['id'],dict(version=r['version'],data={**r['data'],**data}),status)
def selection(r):return dict(id=r['id'],label=r['data']['title'])
def user():
 name=tag+'_u';password=secrets.token_urlsafe(20);req('POST','/admin/users',dict(username=name,displayName=tag,orgId=req('GET','/auth/me')['orgId'],securityLevel=30,roles=['EMPLOYEE'],positions=[],password=password));users.append(name)
 s=client();csrf=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data={'username':name,'password':password},headers={csrf['headerName']:csrf['token']});assert r.status_code==200;csrf=call(s,'GET','/api/auth/csrf').json();s.headers[csrf['headerName']]=csrf['token'];return name,s
def main():
 global a
 a=login('admin');check('Isolated local database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 categories.append(req('POST','/admin/engine-categories/models',dict(name=tag,description='验收后清理',sortOrder=9999)))
 parent=tag+'_source';child=tag+'_child';lines=tag+'_lines'
 model(parent,[num('qty','额度'),select('stage','状态',['草稿','可执行']),field('unit','单位'),table('items','明细',[field('sku','物料'),num('quantity','数量')])])
 cs=[dict(type='REFERENCE_GUARD',reference='source',stateField='stage',states=['可执行'],message='来源未就绪'),dict(type='REFERENCE_LIMIT',reference='source',field='qty',source='qty',mappings={},message='超出累计额度')]
 m=model(child,[ref('source','来源',parent,required=True),num('qty','本次数量',True),field('unit','单位')],constraints=cs)
 src=rec(parent,dict(title=tag,qty=10,stage='草稿',unit='个',items=[dict(sku='A',quantity=10),dict(sku='B',quantity=20)]))
 rec(child,dict(title='不许提前',source=selection(src),qty=1),409);check('Upstream state gate enforced',True)
 src=patch(parent,src,dict(stage='可执行'))
 # All writers share the same configured domain BEFORE record locks.
 def insert(_):return call(a,'POST','/api/models/'+child+'/records',json=dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='并发分批',source=selection(src),qty=6)))
 with ThreadPoolExecutor(max_workers=2) as pool:rr=list(pool.map(insert,range(2)))
 for r in rr:
  if r.status_code==200:fixture.register('records',r.json()['id'])
 check('Concurrent over-allocation permits exactly one commit',sorted(r.status_code for r in rr)==[200,409]);first=next(r.json() for r in rr if r.status_code==200)
 key=str(uuid.uuid4());data=dict(title='余量分批',source=selection(src),qty=4)
 last=rec(child,data,key=key);again=rec(child,data,key=key);check('Exact command replay does not consume twice',last['id']==again['id'])
 rec(child,{**data,'qty':.000001},409);patch(parent,src,dict(qty=9),409);patch(parent,src,dict(stage='草稿'),409)
 req('POST','/models/'+child+'/records/'+first['id']+'/archive',{'version':first['version']});rec(child,{**data,'qty':1},409);check('Archive and source edits cannot release used quantities',True)
 # Current policy protects old schema records and cannot be removed casually.
 old=req('GET','/admin/models/'+child);changed=deepcopy(old['schema']);changed['constraints']=[]
 saved=req('PUT','/admin/models/'+child,dict(name=old['name'],description=old['description'],version=old['version'],schema=changed));req('POST','/admin/models/'+child+'/publish',{'version':saved['version']},400)
 saved=req('PUT','/admin/models/'+child,dict(name=old['name'],description=old['description'],version=saved['version'],schema=old['schema']));req('POST','/admin/models/'+child+'/publish',{'version':saved['version']});rec(child,{**data,'qty':1},409,version=2);check('Release changes do not bypass cumulative history',True)
 model(lines,[ref('source','来源',parent,required=True),table('items','执行明细',[field('sku','物料'),num('quantity','数量')])],constraints=[cs[0],dict(type='REFERENCE_LIMIT',reference='source',field='quantity',source='quantity',rows='items',targetRows='items',mappings={'sku':'sku'},message='行数量超额')])
 rec(lines,dict(title='同单重复行超额',source=selection(src),items=[dict(sku='A',quantity=6),dict(sku='A',quantity=6)]),409)
 rec(lines,dict(title='分物料执行',source=selection(src),items=[dict(sku='A',quantity=6),dict(sku='B',quantity=20)]));rec(lines,dict(title='未知物料',source=selection(src),items=[dict(sku='C',quantity=1)]),409)
 rec(lines,dict(title='物料余量',source=selection(src),items=[dict(sku='A',quantity=4)]));check('Subtable cumulative limits group items and reject duplicate-row overflow',True)
 # Real approval, no SQL-forged status.
 approved=tag+'_approved';guard=tag+'_guard';model(approved,[num('qty','数量')]);model(guard,[ref('source','审批来源',approved,required=True)],constraints=[dict(type='REFERENCE_GUARD',reference='source',approved=True,message='请审批')])
 categories.append(req('POST','/admin/engine-categories/flows',dict(name=tag,description='验收后清理',sortOrder=9999)))
 flow=tag+'_flow';f=req('POST','/admin/flow-designs',dict(id=flow,name=tag,categoryId=categories[-1]['id'],definition=dict(modelId=approved,modelVersion=1,nodes=[dict(id='n_review',name='审批',approver=dict(type='USER',id='admin',includeDescendants=False),approverPolicy=dict(self='ALLOW'),fields={'title':'READ','qty':'READ'},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])));fixture.register('flows',flow);req('POST','/admin/flow-designs/'+flow+'/publish',{'version':f['version']})
 approval=rec(approved,dict(title='真实审批',qty=5));rec(guard,dict(title='提前执行',source=selection(approval)),409)
 run=req('POST','/flows/runs',dict(workflowId=flow,workflowVersion=1,workflowRevision=0,recordId=approval['id'],recordVersion=approval['version'],requestId=str(uuid.uuid4())));fixture.register('runs',run['id'])
 run=req('GET','/flows/runs/'+run['id']);req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='真实审批验收',patch={}))
 rec(guard,dict(title='审批后执行',source=selection(approval)));check('Actual Flowable approval unlocks downstream creation',True)
 # Scoped source-entry mappings are authoritative, and cannot copy a hidden field.
 old=req('GET','/admin/models/'+child);schema=deepcopy(old['schema']);schema['workspace'].update(entryReference='source',entryMappings={'unit':'unit'})
 saved=req('PUT','/admin/models/'+child,dict(name=old['name'],description=old['description'],version=old['version'],schema=schema));req('POST','/admin/models/'+child+'/publish',{'version':saved['version']})
 menu=req('POST','/admin/menus',dict(name=tag,kind='TOP_MENU',pageKey='model:'+child,icon='warehouse',sortOrder=999,enabled=True,minLevel=0,description='验收后清理'));menus.append(menu['id']);grant(menu['id'])
 initial=req('GET',f'/model-references/initial?model={child}&view=main&field=source&id={src["id"]}')['data'];check('Configured initial mappings fill source reference and unit',initial['unit']=='个' and initial['source']['id']==src['id'])
 # Warning state, dedup, source freshness, recipients and live field revocation.
 uname,employee=user()
 for permission in ['read','create']:grant('model:'+child+':'+permission,users=[uname])
 grant(menu['id'],users=[uname]);grant('model:'+parent+':read',users=[uname])
 sc=req('POST','/admin/model-security/'+parent+'/scopes',dict(operation='read',scope='ALL'));grant(sc['resourceId'],users=[uname])
 second=rec(parent,dict(title='跨人员额度',qty=10,stage='可执行',unit='个'))
 rec(child,dict(title='其他人已经占用',source=selection(second),qty=6))
 rec(child,dict(title='员工不能忽略隐藏单据',source=selection(second),qty=5),409,s=employee)
 rec(child,dict(title='员工使用真实余量',source=selection(second),qty=4),s=employee)
 check('Quantity invariants include documents outside current reader scope',req('GET','/models/'+child+'/records',s=employee)['total']==1)
 warn=tag+'_warn';rule=dict(id='low',name='库存阈值验收',enabled=True,ownerField='owner',roles=[],asOfField='as_of',maxAgeDays=2,conditions=[dict(field='qty',op='LT',value=5)])
 model(warn,[num('qty','可用量'),datefield('as_of','来源日期'),person('owner','负责人')],alerts=[rule])
 for permission in ['read','create','edit']:grant('model:'+warn+':'+permission,users=[uname])
 scope=req('POST','/admin/model-security/'+warn+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'])
 menu=req('POST','/admin/menus',dict(name=tag+'预警',kind='TOP_MENU',pageKey='model:'+warn,icon='flag',sortOrder=999,enabled=True,minLevel=0,description='验收后清理'));menus.append(menu['id']);grant(menu['id'],users=[uname])
 w=rec(warn,dict(title='阈值记录',qty=2,as_of=date.today().isoformat(),owner={'id':uname,'label':uname}),s=employee)
 req('POST',f'/admin/models/{warn}/alerts/low/check');events=req('GET',f'/models/{warn}/alerts',s=employee);check('Authorized owner receives open warning',events['total']==1)
 req('POST',f'/admin/models/{warn}/alerts/low/check');check('Repeated scans deduplicate events',req('GET',f'/models/{warn}/alerts',s=employee)['total']==1)
 count=sql('SELECT count(*) FROM notification_job WHERE event=\'MODEL_ALERT\' AND recipient='+literal(uname));check('Repeated scans deduplicate notifications',count=='1')
 event=events['items'][0];check('Only current responsible people receive acknowledge capability',event['canAcknowledge'] and not req('GET',f'/models/{warn}/alerts')['items'][0]['canAcknowledge']);req('POST',f'/models/{warn}/alerts/{event["id"]}/acknowledge',status=404);req('POST',f'/models/{warn}/alerts/{event["id"]}/acknowledge',s=employee);check('Responsibility is recorded',req('GET',f'/models/{warn}/alerts?status=ACKNOWLEDGED',s=employee)['items'][0]['acknowledged_by']==uname)
 job=sql('SELECT id FROM notification_job WHERE event=\'MODEL_ALERT\' AND recipient='+literal(uname));check('Notification opens only a currently authorized menu',req('GET','/messages/'+job+'/target',s=employee)['record']==w['id'])
 fresh=req('GET',f'/models/{warn}/records/{w["id"]}',s=employee);req('PUT',f'/models/{warn}/records/{w["id"]}',dict(version=fresh['version'],data={**fresh['data'],'qty':7}),s=employee);req('POST',f'/admin/models/{warn}/alerts/low/check');check('Condition recovery resolves warning',req('GET',f'/models/{warn}/alerts?status=RESOLVED',s=employee)['total']==1)
 fresh=req('GET',f'/models/{warn}/records/{w["id"]}',s=employee);req('PUT',f'/models/{warn}/records/{w["id"]}',dict(version=fresh['version'],data={**fresh['data'],'qty':1,'as_of':(date.today()-timedelta(days=10)).isoformat()}),s=employee);req('POST',f'/admin/models/{warn}/alerts/low/check');check('Stale sources are explicit and do not invent new alerts',req('GET',f'/admin/models/{warn}/alerts/status')['items'][0]['status']=='STALE_SOURCE' and req('GET',f'/models/{warn}/alerts',s=employee)['total']==0)
 field_rule=req('POST',f'/admin/model-security/{warn}/fields',dict(field='qty'));grant(field_rule['read_resource']);check('Hidden warning dependencies hide the warning feed',req('GET',f'/models/{warn}/alerts?status=',s=employee)['total']==0)
 for size in [10,50,100,1000]:check('Warning backend pagination '+str(size),req('GET',f'/models/{warn}/alerts?pageSize={size}')['total']==0)
 grouped=tag+'_grouped'
 gr=dict(id='combined',name='分组合计风险',enabled=True,ownerField='owner',roles=[],aggregate=dict(field='qty',groupBy=['sku']),conditions=[dict(field='qty',op='LT',value=5)])
 model(grouped,[num('qty','数量'),field('sku','物料'),person('owner','负责人')],alerts=[gr]);scope=req('POST','/admin/model-security/'+grouped+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'])
 # Use the isolated employee as recipient; grant only this fixture.
 grant('model:'+grouped+':read',users=[uname]);grant(scope['resourceId'],users=[uname])
 for n in range(2):rec(grouped,dict(title='分组风险 '+str(n),sku='A',qty=2,owner={'id':uname,'label':uname}))
 req('POST',f'/admin/models/{grouped}/alerts/combined/check')
 check('Grouped risk produces one event across multiple batch rows',req('GET',f'/models/{grouped}/alerts')['total']==1)
 # A new row must not move an ongoing group warning to a different record.
 rec(grouped,dict(title='同风险新增批次',sku='A',qty=0,owner={'id':uname,'label':uname}));req('POST',f'/admin/models/{grouped}/alerts/combined/check')
 check('New batch retains one existing risk occurrence',sql("SELECT count(*) FROM model_alert_event WHERE model_id="+literal(grouped))=='1')
 grant(scope['resourceId'])
 check('Scoped recipients cannot infer totals outside their read scope',req('GET',f'/models/{grouped}/alerts',s=employee)['total']==0)
 rec(grouped,dict(title='补足总量',sku='A',qty=4,owner={'id':uname,'label':uname}));req('POST',f'/admin/models/{grouped}/alerts/combined/check')
 check('Grouped quantity uses all source rows before judging risk',req('GET',f'/models/{grouped}/alerts')['total']==0)
 print('Generic reference/alert checks:',len(checks))
if __name__=='__main__':
 try:main()
 finally:
  try:fixture.cleanup()
  finally:
   for mid in reversed(menus):
    response=call(a,'GET','/api/admin/menus/'+mid)
    if response.status_code==200:req('DELETE','/admin/menus/'+mid+'?version='+str(response.json()['version']))
   for cat in reversed(categories):
    kind='flows' if cat is categories[-1] and len(categories)>1 else 'models';req('DELETE',f'/admin/engine-categories/{kind}/{cat["id"]}?version={cat["version"]}')
   for username in users:
    row=next(x for x in req('GET','/admin/users') if x['username']==username);req('PUT','/admin/users/'+username+'/state',dict(version=row['version'],enabled=False))
   (OUT/'generic-results.json').write_text(json.dumps(dict(fixture=fixture.id,checks=checks),ensure_ascii=False,indent=2),'utf-8')
