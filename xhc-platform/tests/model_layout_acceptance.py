"""Column/span compatibility and published layout propagation; isolated localhost only."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
    check('Isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee');mid='layout_'+uuid.uuid4().hex[:8];fid=mid+'_flow'
    prefix='/api/admin/models/'+mid
    def req(method,path,body=None,session=admin,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print(r.status_code,r.text[:200])
        check(method+' '+path+' => '+str(status),r.status_code==status)
        return r.json()
    fields=[{'key':k,'label':label,'type':t,'required':k=='title','width':w,'options':[]} for k,label,t,w in [('title','事项名称','text',2),('customer','客户名称','text',1),('budget','预算金额','money',1),('date','计划日期','date',1),('notes','业务说明','textarea',2),('flag','是否紧急','boolean',1)]]
    legacy={'titleField':'title','fields':fields}
    f=req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'LAYOUT 布局验收 '+mid,'description':'隔离验收，不是真实业务','schema':legacy})
    req('PUT',prefix,{'name':f['name'],'description':f['description'],'version':f['version'],'schema':legacy},session=employee,status=403)
    f=req('POST',prefix+'/publish',{'version':f['version']})
    def create(version):return req('POST','/api/models/'+mid+'/records',{'schemaVersion':version,'requestId':str(uuid.uuid4()),'data':{'title':'LAYOUT 验收记录','customer':'布局测试','budget':100,'date':'2026-11-01','notes':'验收非业务数据','flag':False}})
    old=create(1)
    for c in [-1,0,41,1000000,1.5,'3',None,True]:
        req('PUT',prefix,{'name':f['name'],'description':'','version':f['version'],'schema':{**legacy,'columns':c}},status=400)
    for w in [0,4,1.5,'2',None]:
        bad=deepcopy(legacy);bad['columns']=3;bad['fields'][0]['width']=w
        req('PUT',prefix,{'name':f['name'],'description':'','version':f['version'],'schema':bad},status=400)
    bad=deepcopy(legacy);bad['columns']=1
    req('PUT',prefix,{'name':f['name'],'description':'','version':f['version'],'schema':bad},status=400)
    def save(schema):
        current=req('GET',prefix)
        return req('PUT',prefix,{'name':current['name'],'description':current['description'],'version':current['version'],'schema':schema})
    single=deepcopy(legacy);single['columns']=1
    for field in single['fields']:field['width']=1
    f=save(single);check('Single column round trip',req('GET',prefix)['schema']==single)
    four=deepcopy(legacy);four['columns']=4;four['fields'][4]['width']=4
    f=save(four);req('POST',prefix+'/publish',{'version':f['version']});record=create(2)
    check('New record has four-column layout',record['schema']==four)
    pinned=req('GET','/api/models/'+mid+'/records/'+old['id'])
    check('Legacy record layout unchanged',pinned['schema']==legacy and pinned['schema_version']==1)
    definition={'modelId':mid,'modelVersion':2,'nodes':[{'id':'nreview','name':'布局验收审批','approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{f['key']:'HIDDEN' if f['key']=='budget' else 'READ' for f in fields},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
    flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'LAYOUT 审批验收','definition':definition})
    req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']})
    run=req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'recordId':record['id'],'recordVersion':record['version'],'requestId':str(uuid.uuid4())})
    check('Workflow preserves layout and hidden field boundary',run['schema']['columns']==4 and len(run['schema']['fields'])==5 and 'budget' not in run['data'] and next(f for f in run['schema']['fields'] if f['key']=='notes')['width']==4)
    req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':'APPROVE','comment':'LAYOUT 验收收尾','patch':{}})
    three=deepcopy(legacy);three['columns']=3
    for field in three['fields']:field['width']=3 if field['type']=='textarea' else 1
    f=save(three);req('POST',prefix+'/publish',{'version':f['version']})
    check('Published three-column definition',req('GET','/api/models/'+mid)['schema']==three)
    check('Save and publication audited',int(sql("SELECT count(*) FROM audit_event WHERE resource_id="+literal(mid)+" AND action IN ('model:save','model:publish') AND stage='BUSINESS'"))==6)
    for count in [5,6,8,24,40,12]:
        custom=deepcopy(legacy);custom['columns']=count
        for field in custom['fields']:field['width']=count if field['type']=='textarea' else 1
        custom['fields'][0]['width']=count//2
        f=save(custom)
        check(str(count)+' columns and custom widths round trip',req('GET',prefix)['schema']==custom)
    req('POST',prefix+'/publish',{'version':f['version']});custom_record=create(4)
    check('Published twelve-column layout reaches ledger',custom_record['schema']==custom)
    definition['modelVersion']=4
    custom_flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid+'_custom','name':'LAYOUT 自定义列数审批验收','definition':definition})
    req('POST','/api/admin/flow-designs/'+fid+'_custom/publish',{'version':custom_flow['version']})
    run=req('POST','/api/flows/runs',{'workflowId':fid+'_custom','workflowVersion':1,'recordId':custom_record['id'],'recordVersion':custom_record['version'],'requestId':str(uuid.uuid4())})
    check('Custom workflow layout preserves hidden-field boundary',run['schema']['columns']==12 and len(run['schema']['fields'])==5 and 'budget' not in run['data'] and next(f for f in run['schema']['fields'] if f['key']=='notes')['width']==12)
    req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':'APPROVE','comment':'LAYOUT 自定义列数验收收尾','patch':{}})
    pinned=req('GET','/api/models/'+mid+'/records/'+old['id'])
    check('Custom columns leave legacy record unchanged',pinned['schema']==legacy and pinned['schema_version']==1)
    check('Custom layout saves and publication audited',int(sql("SELECT count(*) FROM audit_event WHERE resource_id="+literal(mid)+" AND action IN ('model:save','model:publish') AND stage='BUSINESS'"))==13)
    out=ROOT/'docs/verification/model-layout';out.mkdir(parents=True,exist_ok=True)
    (out/'acceptance.json').write_text(json.dumps({'model':mid,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'.local/layout-fixture.json').write_text(json.dumps({'model':mid}),encoding='utf-8')
    print(str(len(checks))+' model layout checks passed')

if __name__=='__main__':main()
