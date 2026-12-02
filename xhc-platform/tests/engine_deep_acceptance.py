"""Final engine boundaries and fixtures for lifecycle/browser regression. Isolated local only."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='deep_'+tag;sid='deepjs_'+tag;fid='deepflow_'+tag
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}))
  if r.status_code!=status:print(r.status_code,r.text[:400],flush=True)
  check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 def grant(id):
  path='/api/admin/access/resources/'+id;old=req('GET',path);req('PUT',path,{**old['resource'],'rules':[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False},{'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False}]})
 def field(key,t='text',**kw):return dict(key=key,label=key,type=t,width=1,required=key=='title',options=[],**kw)
 code="""if(sdk.event==='LOAD')sdk.notify('联动验收已就绪');
if(sdk.event==='CHANGE'&&sdk.field==='a')sdk.setValue('a_result','A:'+sdk.getValue('a'));
if(sdk.event==='CHANGE'&&sdk.field==='b')sdk.setValue('b_result','B:'+sdk.getValue('b'));
if(sdk.event==='CHANGE'&&sdk.field==='items.qty')sdk.setRowValue('items',sdk.context.rowIndex,'note','row:'+sdk.getRowValue('items',sdk.context.rowIndex,'qty'));
if(sdk.event==='ROW_ADD')sdk.setRowValue('items',sdk.context.rowIndex,'note','new-row');
if(sdk.event==='ROW_REMOVE')sdk.setValue('b_result','removed:'+sdk.context.rowIndex+':'+sdk.context.row.note);
if(sdk.event==='BEFORE_APPROVE')sdk.setValue('a_result','approved-by-script');
if(sdk.event==='BEFORE_REJECT')sdk.notify('拒绝前检查完成');
if(sdk.event==='BEFORE_RETURN')sdk.notify('退回前检查完成');
if(sdk.event.startsWith('AFTER_'))sdk.notify('业务命令完成');"""
 script=req('POST','/api/admin/form-extensions',{'id':sid,'name':'完整生命周期 '+tag,'code':code});req('POST','/api/admin/form-extensions/'+sid+'/publish',{'version':script['version']});grant('extension:'+sid+':use')
 select=field('payment','select');select['options']=['cash','credit']
 schema={'titleField':'title','columns':3,'fields':[field('title'),field('a'),field('b'),field('a_result'),field('b_result'),field('qty','number'),field('price','money'),field('total','money',calculation={'op':'MULTIPLY','left':'qty','right':'price','scale':2}),select,field('items','subtable',config={'fields':[field('qty','number'),field('note')]} )],
 'presentation':{'title':'节点独立布局与事件验收','groupDisplay':'tabs','columns':3,'fields':{k:{'group':'基本信息' if k in ['title','a','b','a_result','b_result'] else '业务明细'} for k in ['title','a','b','a_result','b_result','qty','price','total','payment','items']},'rules':[{'id':'cashonly','name':'大额只允许现款','match':'ALL','conditions':[{'field':'qty','op':'GT','value':5}],'effects':[{'type':'OPTIONS','field':'payment','options':['cash']}]},{'id':'rowlock','name':'大数量锁定说明','match':'ALL','conditions':[{'field':'items.qty','op':'GT','value':5}],'effects':[{'type':'READ','field':'items.note'}]}],'events':[{'event':event,'scriptId':sid,'version':1} for event in ['LOAD','CHANGE','ROW_ADD','ROW_REMOVE','BEFORE_APPROVE','AFTER_APPROVE','BEFORE_RETURN','AFTER_RETURN','BEFORE_REJECT','AFTER_REJECT','BEFORE_RESUBMIT','AFTER_RESUBMIT']]}}
 schema['presentation']['fields']['total']['format']='currency'
 req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'完整引擎验收 '+tag,'description':'本机隔离验收数据','schema':schema});req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
 for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op)
 def create(data,status=200):return req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'完整引擎验收 '+tag,'qty':2,'price':12.5,'payment':'credit',**data}},e,status)
 create({'qty':6},400)
 record=create({'items':[{'qty':2,'note':'kept'}]});check('calculation authoritative',record['data']['total']==25)
 req('PUT','/api/models/'+mid+'/records/'+record['id'],{'version':record['version'],'data':{**record['data'],'items':[{'qty':6,'note':'forged'}]}},e,403)
 # A returned normalized computed total may change despite a read-only node presentation.
 node={'id':'nfirst','name':'独立节点','approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{f['key']:'EDIT' for f in schema['fields']},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']};node['fields']['total']='READ'
 d={'modelId':mid,'modelVersion':1,'nodes':[node],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
 flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'事件审批 '+tag,'definition':d});req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']});grant('flow:'+fid+':start')
 run=req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'recordId':record['id'],'recordVersion':record['version'],'requestId':str(uuid.uuid4())},e)
 view=req('GET','/api/flows/runs/'+run['id']);ctx={'modelId':mid,'modelVersion':1,'recordId':record['id'],'runId':run['id']}
 req('POST','/api/form-events/runtime',{**ctx,'modelVersion':99,'event':'LOAD'},status=404)
 req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':view['version'],'recordVersion':view['recordVersion'],'taskId':view['taskId'],'decision':'APPROVE','comment':'计算验收','patch':{'qty':4}})
 check('node read-only total recalculated',req('GET','/api/models/'+mid+'/records/'+record['id'],session=e)['data']['total']==50)
 # Node reference must point backwards, never to itself/future.
 invalid=deepcopy(d);invalid['nodes'][0]['approver']={'type':'PREVIOUS_HANDLER','id':'nfirst','includeDescendants':False}
 req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':'invalid_'+tag,'name':'非法引用','definition':invalid},status=400)
 # Read-only published rows cannot be overwritten by normal application statements.
 for table,key,value in [('form_extension_release','extension_id',sid),('model_release','model_id',mid)]:
  try:sql('UPDATE '+table+' SET version=version WHERE '+key+'='+literal(value));raise AssertionError('immutable snapshot changed')
  except AssertionError as ex:
   if str(ex)=='immutable snapshot changed':raise
  except Exception:pass
  check(table+' remains immutable',sql('SELECT count(*) FROM '+table+' WHERE '+key+'='+literal(value))=='1')
 # Browser choice uses source person, not only record owner.
 bid='deepbrowser_'+tag;target='deeprelated_'+tag
 bs={'titleField':'title','fields':[field('title'),field('responsible','person')]}
 req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':target,'name':'负责人来源 '+tag,'description':'隔离验收','schema':bs});req('POST','/api/admin/models/'+target+'/publish',{'version':1})
 for op in ['read','create','edit','delete']:grant('model:'+target+':'+op)
 source=req('POST','/api/models/'+target+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'客户项目','responsible':{'id':'admin','label':'admin'}}},e)
 req('POST','/api/admin/browsers',{'id':bid,'name':'关联负责人 '+tag,'version':0,'enabled':True,'definition':{'modelId':target,'modelVersion':1,'labelField':'title','columns':['title'],'searchFields':['title'],'conditions':[],'pageSize':10}});grant('browser:'+bid+':use')
 rmid='relmodel_'+tag;rs={'titleField':'title','fields':[field('title'),field('project','browser',config={'browserId':bid,'version':1,'multiple':False})]}
 req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':rmid,'name':'关联取人 '+tag,'description':'隔离验收','schema':rs});req('POST','/api/admin/models/'+rmid+'/publish',{'version':1})
 rn=deepcopy(node);rn['fields']={'title':'READ','project':'READ'};rn['approver']={'type':'RELATED_OWNER','id':'','field':'project','ownerField':'responsible','includeDescendants':False};rd={**d,'modelId':rmid,'nodes':[rn]}
 preview=req('POST','/api/admin/flow-designs/participant-preview',{'definition':rd,'nodeId':'nfirst','applicant':'employee','data':{'project':[{'id':source['id'],'label':'客户项目'}]}})
 check('related person field resolves actual responsible employee',preview['users']==['admin'])
 (ROOT/'.local/engine-deep-fixture.json').write_text(json.dumps({'model':mid,'flow':fid,'script':sid,'tag':tag,'schema':schema}),encoding='utf-8')
 (ROOT/'docs/verification/engine-enhancement/deep-edges.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
