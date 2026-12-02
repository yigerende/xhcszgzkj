"""Live local regression: cleanup lifecycle, normal APIs and finally cleanup."""
import json
import uuid
from smoke import ROOT,login,call,check,checks
from fixture_cleanup import FixtureCleanup
from cleanup_test_data import rows,sql,KEEP_MODELS,KEEP_FLOWS

OUT=ROOT/'docs/verification/test-cleanup'
OUT.mkdir(parents=True,exist_ok=True)
a=None


def req(method,path,body=None,status=200,session=None):
    r=call(session or a,method,path,**({'json':body} if body is not None else {}))
    check(method+' '+path+' '+str(status),r.status_code==status)
    return r.json() if r.content else {}


def main():
    global a
    a=login('admin')
    e=login('employee')
    check('Formal model definitions retained', {r['id'] for r in req('GET','/api/admin/models')} == KEEP_MODELS)
    check('Formal workflow retained', {r['id'] for r in req('GET','/api/admin/flow-designs')} == KEEP_FLOWS)
    for kind in ['models','flows']:
        for size in [10,50,100,1000]:
            page=req('GET',f'/api/admin/lists/{kind}?pageSize={size}')
            check('Exact count and pagination '+kind+' '+str(size),page['total']==(len(KEEP_MODELS) if kind=='models' else len(KEEP_FLOWS)) and page['pageSize']==size)
        req('GET',f'/api/admin/lists/{kind}?pageSize=20',status=400)
        req('GET',f'/api/admin/lists/{kind}',session=e,status=403)
    check('No test schemas in mount choices', all(not p['key'].startswith('model:') or p['key'][6:] in KEEP_MODELS for p in req('GET','/api/admin/menus/pages')['pages']))
    for session in [a,e]:
        for mode in ['mine','handled','tasks','copies']:
            check('Employee flow list cleared '+mode,req('GET','/api/flows/inbox?mode='+mode,session=session)['total']==0)
        for mode in ['mine','handled','tasks']:
            check('Foundation list cleared '+mode,req('GET','/api/workflow/inbox?mode='+mode,session=session)['total']==0)
    check('Monitor empty',req('GET','/api/admin/flow-operations/monitor')['total']==0)
    check('R&D workspace empty',req('GET','/api/models/rd_project/workspaces/main/records')['total']==0)
    check('Formal workflow remains startable',any(x['id']=='rd_initiation' for x in req('GET','/api/flows/start-options')))
    check('All live fixture records removed',rows('SELECT count(*) AS n FROM model_record WHERE NOT archived')[0]['n']==0)
    check('No running instance for deleted definition',rows("SELECT count(*) AS n FROM workflow_run r JOIN workflow_design d ON d.id=r.workflow_id WHERE d.deleted_at IS NOT NULL AND r.status IN ('PENDING','RETURNED')")[0]['n']==0)
    check('Maintenance audit retained',rows("SELECT count(*) AS n FROM audit_event WHERE action='maintenance:cleanup' AND outcome='SUCCESS'")[0]['n']>100)
    check('Immutable form history retained',rows('SELECT count(*) AS n FROM workflow_form_event')[0]['n']>50000)
    # Prove new tests can create real data, exercise Flowable and clean themselves.
    tag=uuid.uuid4().hex[:8];mid='clean_'+tag;fid='cleanflow_'+tag;categories=[]
    fixture=FixtureCleanup()
    try:
        for kind in ['models','flows']:
            c=req('POST','/api/admin/engine-categories/'+kind,dict(name='清理验收 '+kind+' '+tag,description='finally 清理验证',sortOrder=9999))
            categories.append((kind,c))
        schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
        m=req('POST','/api/admin/models',dict(id=mid,name='清理验收 '+tag,description='测试后自动删除',categoryId=categories[0][1]['id'],schema=schema));fixture.register('models',mid)
        req('POST','/api/admin/models/'+mid+'/publish',dict(version=m['version']))
        definition=dict(modelId=mid,modelVersion=1,nodes=[dict(id='nreview',name='审批',approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={'title':'READ'},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
        f=req('POST','/api/admin/flow-designs',dict(id=fid,name='清理验收 '+tag,categoryId=categories[1][1]['id'],definition=definition));fixture.register('flows',fid)
        req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=f['version']))
        record=req('POST','/api/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':'清理验收 '+tag}));fixture.register('records',record['id'])
        run=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())));fixture.register('runs',run['id'])
        check('Actual workflow task created',bool(req('GET','/api/flows/runs/'+run['id']).get('taskId')))
    finally:
        fixture.cleanup()
        for kind,c in reversed(categories):
            req('DELETE',f'/api/admin/engine-categories/{kind}/{c["id"]}?version={c["version"]}')
    req('GET','/api/admin/models/'+mid,status=404)
    req('GET','/api/admin/flow-designs/'+fid,status=404)
    req('GET','/api/models/'+mid+'/records',status=403)
    req('GET','/api/flows/runs/'+run['id'],status=404)
    check('Finally cleanup leaves no active record',rows('SELECT count(*) AS n FROM model_record WHERE NOT archived')[0]['n']==0)
    check('Finally cleanup preserves exact registered tombstone',rows("SELECT status,deleted_at IS NOT NULL AS removed FROM workflow_run WHERE id='"+run['id']+"'")[0]=={'status':'TERMINATED','removed':True})
    print('Cleanup acceptance passed:',len(checks))


if __name__=='__main__':
    try:main()
    finally:(OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
