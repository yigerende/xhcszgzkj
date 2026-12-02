"""Real HTTP checks; exact fixture cleanup and no changes to company business definitions."""
import json,uuid
from copy import deepcopy as cp
from smoke import login,call,ROOT
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity

OUT=ROOT/'docs/verification/engine-separation-20261116'
OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    (OUT/'http-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    assert ok,name

def main():
    a=login('admin');f=FixtureCleanup();mid='split_'+uuid.uuid4().hex[:8];fid=mid+'_flow'
    def req(method,path,body=None,status=200,session=None):
        r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}))
        assert r.status_code==status,(path,r.status_code,r.text[:600])
        return r.json() if r.content else None
    def ledger(cfg,version=0,mv=1,status=200):return req('PUT','/admin/ledgers/'+mid,dict(version=version,modelVersion=mv,configuration=cfg),status)
    try:
        mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
        schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[]),dict(key='amount',label='数量',type='number',required=False,width=1,options=[])],workspace=dict(views=[dict(id='main',name='全部',type='LIST',columns=['title','amount'])],relations=[],metrics=[]),view=dict(columns=[dict(field='title',width=180)],filters=[],sort='number',direction='DESC'))
        model=req('POST','/admin/models',dict(id=mid,name='TEMP 职责拆分验证',description='Temporary engine regression',categoryId=mc,schema=schema));f.register('models',mid)
        model=req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
        node=dict(id='n1',name='验收审批',kind='APPROVAL',condition=None,approvalMode='ANY',approver=dict(type='USER',id='admin',includeDescendants=False),fields=dict(title='READ',amount='READ'),before=[],after=[])
        flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 版本独立审批',categoryId=fc,definition=dict(modelId=mid,modelVersion=1,nodes=[node],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])));f.register('flows',fid)
        flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
        old_model=cp(model);old_flow=cp(flow)
        entry=req('GET','/admin/ledgers/'+mid);cfg=entry['configuration'];cfg['view']['columns'].append(dict(field='amount',width=120));cfg['view']['sort']='amount';cfg['view']['direction']='ASC';cfg['workspace']['subtitle']='独立台账配置'
        saved=ledger(cfg)
        check('Ledger save has independent version',saved['version']==1)
        check('Ledger save leaves form and flow releases unchanged',req('GET','/admin/models/'+mid)==old_model and req('GET','/admin/flow-designs/'+fid)==old_flow)
        check('Runtime list uses ledger columns',len(req('GET','/models/'+mid+'/records')['columns'])==2)
        check('Runtime definition uses ledger presentation',req('GET','/models/'+mid)['schema']['workspace']['subtitle']=='独立台账配置')
        ledger(cfg,status=409);check('Stale ledger edits rejected',True)
        for forbidden in ['fields','constraints','presentation']:
            invalid=cp(cfg);invalid[forbidden]=[];ledger(invalid,1,status=400)
        for forbidden in ['workflowId','createWorkflow','entryMappings']:
            invalid=cp(cfg);invalid['workspace'][forbidden]='bad';ledger(invalid,1,status=400)
        check('Ledger cannot rewrite fields, integrity rules or workflow bindings',True)
        invalid=cp(cfg);invalid['view']['columns'].append(dict(field='missing',width=120));ledger(invalid,1,status=400)
        check('Unknown list field rejected',True)
        bind=req('PUT','/admin/flow-entry-bindings/'+mid,dict(version=0,configuration=dict(createWorkflow=fid,workflowId=fid)))
        check('Workflow entry has independent version',bind['version']==1)
        catalog=req('GET',f'/flows/catalog?modelId={mid}&modelVersion=1')
        check('Independent default approval is preferred in employee catalog',any(x['id']==fid and x['preferred'] for x in catalog))
        req('PUT','/admin/flow-entry-bindings/'+mid,dict(version=1,configuration=dict(createWorkflow='',workflowId='rd_initiation')),400)
        check('Cross-model direct approval binding rejected',True)
        nav=req('GET','/admin/ledgers/'+mid+'/view-navigation')
        check('Ledger navigation alias preserves existing configuration',nav==req('GET','/admin/models/'+mid+'/view-navigation'))
        nav['configuration']['mode']='MODEL'
        req('PUT','/admin/ledgers/'+mid+'/view-navigation',nav)
        invalid=cp(cfg);invalid['workspace']['views'][0]['name']='Bypassed navigation'
        ledger(invalid,1,status=400)
        check('Raw ledger save cannot bypass independent view permissions',True)
        with employee_identity(a,['EMPLOYEE']) as (_,employee):
            check('Ordinary user cannot configure ledgers',call(employee,'GET','/api/admin/ledgers/'+mid).status_code in (403,404))
            check('Ordinary user cannot alter flow bindings',call(employee,'PUT','/api/admin/flow-entry-bindings/'+mid,json=dict(version=1,configuration=dict(createWorkflow='',workflowId=''))).status_code in (403,404))
        model=req('GET','/admin/models/'+mid);updated=cp(model['schema']);updated['fields'].append(dict(key='new_note',label='新增备注',type='text',required=False,width=1,options=[]))
        model=req('PUT','/admin/models/'+mid,dict(name=model['name'],description=model['description'],version=model['version'],schema=updated))
        model=req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
        check('Compatible model upgrade preserves independent ledger configuration',req('GET','/models/'+mid)['schema']['workspace']['subtitle']=='独立台账配置')
        option=req('GET','/flows/start-options/'+fid);form=req('GET',f'/flows/{fid}/start-form?version=1')
        check('Published workflow still available after model upgrade',option['model_version']==1 and form['version']==1 and all(x['key']!='new_note' for x in form['schema']['fields']))
        bad=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP no context')),409)
        check('Old version requires an authorized workflow context',True)
        record=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP independent version',amount=3),workflow=dict(id=fid,version=1,revision=0)));f.register('records',record['id'])
        run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())));f.register('runs',run['id'])
        result=req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='临时回归验证',patch={}))
        check('Pinned workflow completes real approval after model update',result['status']=='APPROVED')
        export=call(a,'GET','/api/models/'+mid+'/export');check('Export uses independent columns',export.status_code==200 and '数量' in export.content.decode('utf8'))
        current=req('GET','/admin/models/'+mid);broken=cp(current['schema']);broken['fields']=[x for x in broken['fields'] if x['key']!='amount'];broken['workspace']['views'][0]['columns']=['title']
        current=req('PUT','/admin/models/'+mid,dict(name=current['name'],description=current['description'],version=current['version'],schema=broken))
        req('POST','/admin/models/'+mid+'/publish',dict(version=current['version']),400)
        check('Model publication rejects breaking ledger field references',True)
        check('Real R&D initiation available',req('GET','/flows/start-options/rd_initiation')['id']=='rd_initiation')
    finally:
        f.cleanup()
        check('Temporary records and configuration cleaned',True)

if __name__=='__main__':main()
