"""Two separate workflow nodes execute one creation action: create exactly once."""
import json,uuid
from smoke import login,call,ROOT
from fixture_cleanup import FixtureCleanup
a=login('admin');fixtures=FixtureCleanup();checks=[];prefix='verify_'+uuid.uuid4().hex[:9]
def req(method,path,body=None):
    r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));r.encoding='utf8'
    assert r.status_code==200,(path,r.status_code,r.text[:600]);return r.json() if r.content else None
def check(name,value):
    checks.append(dict(name=name,passed=bool(value)));print(('PASS ' if value else 'FAIL ')+name,flush=True);assert value,name
def main():
    mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
    schema=dict(titleField='title',fields=[dict(key='title',label='Title',type='text',required=True,width=1,options=[])])
    src=prefix+'_src';dst=prefix+'_dst';flow=prefix+'_flow';act=prefix+'_action'
    for mid in [src,dst]:
        m=req('POST','/admin/models',dict(id=mid,name=mid,description='Temporary acceptance fixture',categoryId=mc,schema=schema));fixtures.register('models',mid)
        req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
    action=req('POST','/admin/business-actions',dict(id=act,name='Create only once',modelId=src,modelVersion=1,definition=dict(type='CREATE_BUNDLE',placement='HOOK',oncePerRecord=True,steps=[dict(id='child',targetModel=dst,targetVersion=1,fields={'title':{'source':'title'}})])))
    req('POST','/admin/business-actions/'+act+'/publish',dict(version=action['version']))
    nodes=[dict(id=n,name=n,approver=dict(type='USER',id='admin'),condition=None,fields={'title':'EDIT'},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],hooks={'after':[{'id':act,'version':1}]}) for n in ['nfirst','nsecond']]
    d=dict(modelId=src,modelVersion=1,nodes=nodes,beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
    f=req('POST','/admin/flow-designs',dict(id=flow,name=flow,categoryId=fc,definition=d));fixtures.register('flows',flow)
    req('POST','/admin/flow-designs/'+flow+'/publish',dict(version=f['version']))
    record=req('POST','/models/'+src+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':prefix}));fixtures.register('records',record['id'])
    r=req('POST','/flows/runs',dict(workflowId=flow,workflowVersion=1,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())));fixtures.register('runs',r['id'])
    ids=[]
    for index in range(2):
        r=req('GET','/flows/runs/'+r['id'])
        req('POST','/flows/runs/'+r['id']+'/decision',dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision='APPROVE',comment='temporary',patch={}))
        records=req('GET','/models/'+dst+'/records')['items']
        for x in records:fixtures.register('records',x['id'])
        check('Node '+str(index+1)+' has one target record',len(records)==1)
        if index==0:ids=[x['id'] for x in records]
        else:check('Different node execution key reuses existing result',ids==[x['id'] for x in records])
    check('Repeated hook does not block completion',req('GET','/flows/runs/'+r['id'])['status']=='APPROVED')
if __name__=='__main__':
    try:main()
    finally:
        fixtures.cleanup()
        (ROOT/'docs/verification/research-archive-and-tabs-20261110/action-once-checks.json').write_text(json.dumps(checks,indent=2),'utf8')
