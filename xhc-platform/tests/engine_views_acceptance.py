"""Form templates, conditional rules and server authorization; local isolated database only."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
    check('isolated DB',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='view_'+tag;tid='template_'+tag;fid='viewflow_'+tag
    def req(method,path,body=None,session=a,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print(r.status_code,r.text[:500],flush=True)
        check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
    field=lambda key,type='text',**kw:dict(key=key,label=key,type=type,required=key=='title',width=1,options=[],**kw)
    def grant(id):
        p='/api/admin/access/resources/'+id;v=req('GET',p);req('PUT',p,{**v['resource'],'rules':[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False},{'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False}]})
    def rule(id,field,op,value,effects):return {'id':id,'name':id,'match':'ALL','conditions':[{'field':field,'op':op,'value':value}],'effects':effects}
    presentation={'title':'业务申请 · 初始视图','columns':3,'mobileColumns':1,'density':'compact','labelPosition':'top','fields':{'memo':{'help':'大额申请需要说明','width':3}},'order':['title','amount','memo','derived','items'],'rules':[rule('required','amount','GE',5000,[{'field':'memo','type':'REQUIRED'}]),rule('locked','amount','LT',100,[{'field':'memo','type':'READ'}]),rule('copy','amount','GE',5000,[{'field':'derived','type':'COPY','source':'memo'}]),rule('validate','amount','GT',100000,[{'field':'amount','type':'VALIDATE','message':'超出业务限额，请拆分或调整'}]),rule('row','items.qty','GT',2,[{'field':'items.note','type':'REQUIRED'}])],'events':[]}
    schema={'titleField':'title','columns':3,'fields':[field('title'),field('amount','money'),field('memo'),field('derived'),field('items','subtable',config={'fields':[field('qty','number'),field('note')]})],'presentation':presentation}
    req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'模板验收 '+tag,'description':'隔离模板验收','schema':schema});req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
    for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op)
    def create(data,status=200):return req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'模板验收 '+tag,**data}},e,status)
    create({'amount':6000},400);create({'amount':10,'memo':'伪造只读值'},403);create({'amount':110000,'memo':'test'},400);create({'amount':100,'items':[{'qty':3}]},400)
    record=create({'amount':6000,'memo':'业务说明','derived':'伪造计算值','items':[{'qty':3,'note':'明细说明'}]});check('server copies field',record['data']['derived']=='业务说明');check('view styles on detail',record['schema']['presentation']['density']=='compact' and record['schema']['columns']==3)
    req('PUT','/api/models/'+mid+'/records/'+record['id'],{'version':record['version'],'data':{**record['data'],'amount':6000,'memo':''}},e,400)
    template=deepcopy(presentation);template['title']='财务专用表单';template['columns']=1;template['fields']={'memo':{'label':'财务核实说明','help':'当前节点的独立提示','width':1}};template['order']=['memo','title','amount','derived','items'];template['rules']=[]
    req('POST','/api/admin/form-views',{'id':tid,'modelId':mid,'modelVersion':1,'name':'财务视图','definition':template},e,403)
    view=req('POST','/api/admin/form-views',{'id':tid,'modelId':mid,'modelVersion':1,'name':'财务视图','definition':template});view=req('POST','/api/admin/form-views/'+tid+'/publish',{'version':view['version']})
    node={'id':'nfinance','name':'财务核实','approver':{'type':'USER','id':'admin','includeDescendants':False},'fields':{f['key']:'READ' for f in schema['fields']},'condition':None,'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT'],'formView':{'mode':'TEMPLATE','id':tid,'version':1}}
    node['fields']['memo']='EDIT';node['fields']['derived']='HIDDEN';definition={'modelId':mid,'modelVersion':1,'nodes':[node],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
    flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'模板节点验收','definition':definition});flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']});grant('flow:'+fid+':start')
    run=req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'recordId':record['id'],'recordVersion':record['version'],'requestId':str(uuid.uuid4())},e)
    ar=req('GET','/api/flows/runs/'+run['id']);check('node template layout applied',ar['schema']['columns']==1 and ar['schema']['fields'][0]['key']=='memo');check('node label isolated',ar['schema']['fields'][0]['label']=='财务核实说明');check('security hidden still omitted','derived' not in ar['data'] and not any(f['key']=='derived' for f in ar['schema']['fields']))
    template['title']='财务模板 V2';view=req('PUT','/api/admin/form-views/'+tid,{'version':view['version'],'name':'财务视图 V2','definition':template});view=req('POST','/api/admin/form-views/'+tid+'/publish',{'version':view['version']});check('pinned view unaffected',req('GET','/api/flows/runs/'+run['id'])['schema']['presentation']['title']=='财务专用表单');check('old view immutable',req('GET','/api/admin/form-views/'+tid+'/versions/1')['definition']['title']=='财务专用表单')
    def decision(patch,status=200):return req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':ar['version'],'recordVersion':ar['recordVersion'],'taskId':ar['taskId'],'decision':'APPROVE','comment':'模板验收','patch':patch},status=status)
    decision({'derived':'越权'},403);decision({'memo':'财务已核实'});check('template flow completes',req('GET','/api/flows/runs/'+run['id'],session=e)['status']=='APPROVED')
    # A rule that is not matched must not authorize edits merely by mentioning a target.
    presentation['rules'].append(rule('inactivecopy','amount','GT',90000,[{'field':'memo','type':'SET','value':'system'}]))
    m=req('GET','/api/admin/models/'+mid);schema['presentation']=presentation;req('PUT','/api/admin/models/'+mid,{'name':m['name'],'description':m['description'],'schema':schema,'version':m['version']});req('POST','/api/admin/models/'+mid+'/publish',{'version':m['version']+1})
    req('POST','/api/models/'+mid+'/records',{'schemaVersion':2,'requestId':str(uuid.uuid4()),'data':{'title':'未匹配规则不能解锁字段','amount':10,'memo':'攻击值'}},e,403)
    check('template audits persisted',int(sql("SELECT count(*) FROM audit_event WHERE action LIKE 'form-view:%' AND stage='BUSINESS' AND resource_id="+literal(tid)))>=4)
    out=ROOT/'docs/verification/engine-enhancement';out.mkdir(parents=True,exist_ok=True);(out/'views.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'.local/engine-view-fixture.json').write_text(json.dumps({'model':mid,'flow':fid,'template':tid}),encoding='utf-8')

if __name__=='__main__':main()
