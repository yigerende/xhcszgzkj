"""Script release, runtime authority and client report evidence. No raw data logged."""
import json,uuid
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
    check('isolated DB',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432');a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];sid='script_'+tag;mid='scriptmodel_'+tag
    def req(method,path,body=None,session=a,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print(r.status_code,r.text[:500],flush=True)
        check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
    def grant(id,employee=True):
        p='/api/admin/access/resources/'+id;r=req('GET',p);rules=[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False}]
        if employee:rules.append({'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False})
        req('PUT',p,{**r['resource'],'rules':rules})
    source='if(sdk.event === "LOAD") sdk.notify("事件已就绪");\nif(sdk.event === "CHANGE") sdk.setValue("memo", "脚本带出："+sdk.getValue("title"));\nif(sdk.event === "BEFORE_SAVE" && !sdk.getValue("memo")) sdk.setError("memo", "请填写业务说明");'
    req('POST','/api/admin/form-extensions',{'id':sid,'name':'隔离脚本验收','code':source},e,403)
    script=req('POST','/api/admin/form-extensions',{'id':sid,'name':'隔离脚本验收','code':source});script=req('POST','/api/admin/form-extensions/'+sid+'/publish',{'version':script['version']})
    field=lambda key:dict(key=key,label={'title':'验收标题','memo':'业务说明'}[key],type='text',required=key=='title',width=1,options=[])
    schema={'titleField':'title','fields':[field('title'),field('memo')],'presentation':{'events':[{'event':'LOAD','scriptId':sid,'version':1},{'event':'CHANGE','field':'title','scriptId':sid,'version':1},{'event':'BEFORE_SAVE','scriptId':sid,'version':1}]}}
    req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'事件验收 '+tag,'description':'隔离脚本验收示例','schema':schema});req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
    for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op)
    ctx={'modelId':mid,'modelVersion':1,'event':'LOAD'};req('POST','/api/form-events/runtime',ctx,e,403);grant('extension:'+sid+':use')
    scripts=req('POST','/api/form-events/runtime',ctx,e);check('only bound published code',len(scripts)==1 and scripts[0]['version']==1 and scripts[0]['code']==source)
    req('POST','/api/form-events/report',{'id':scripts[0]['executionId'],'outcome':'SUCCESS','durationMs':10,'commandCount':1},status=404)
    req('POST','/api/form-events/report',{'id':scripts[0]['executionId'],'outcome':'SUCCESS','durationMs':10,'commandCount':1},e)
    req('POST','/api/form-events/report',{'id':scripts[0]['executionId'],'outcome':'ERROR','durationMs':99,'commandCount':0},e)
    check('reports explicitly client evidence and immutable',sql('SELECT outcome FROM form_extension_execution WHERE id='+literal(scripts[0]['executionId']))=='CLIENT_SUCCESS')
    check('unbound event issues no code',req('POST','/api/form-events/runtime',{**ctx,'event':'AFTER_SAVE'},e)==[])
    script=req('PUT','/api/admin/form-extensions/'+sid,{'version':script['version'],'name':'隔离脚本验收 V2','code':'sdk.notify("新版本");'});script=req('POST','/api/admin/form-extensions/'+sid+'/publish',{'version':script['version']})
    check('template pins old script version',req('POST','/api/form-events/runtime',ctx,e)[0]['code']==source)
    script=req('PUT','/api/admin/form-extensions/'+sid+'/state',{'version':script['version'],'enabled':False});req('POST','/api/form-events/runtime',ctx,e,400)
    script=req('PUT','/api/admin/form-extensions/'+sid+'/state',{'version':script['version'],'enabled':True});grant('extension:'+sid+':use',False);req('POST','/api/form-events/runtime',ctx,e,403);grant('extension:'+sid+':use')
    check('source code omitted from audit',sql("SELECT count(*) FROM audit_event WHERE resource_id="+literal(sid)+" AND details::text LIKE '%getValue%'")=='0')
    out=ROOT/'docs/verification/engine-enhancement';out.mkdir(parents=True,exist_ok=True);(out/'extensions.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'.local/engine-extension-fixture.json').write_text(json.dumps({'model':mid,'script':sid,'tag':tag}),encoding='utf-8')

if __name__=='__main__':main()
