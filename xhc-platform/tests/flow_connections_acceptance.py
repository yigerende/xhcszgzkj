"""Actual Flowable connections, no-match rollback, direct archive and isolated cleanup."""
import json
import uuid
from copy import deepcopy
from pathlib import Path
from smoke import login,call,check,checks
from fixture_cleanup import FixtureCleanup

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/verification/oa-workflows-20261110'
OUT.mkdir(parents=True,exist_ok=True)

def main():
    session=login('admin');receipt=json.loads((ROOT/'.local/oa-workflow-import-20261110/import-manifest.json').read_text('utf-8'))
    cats={k:receipt['categories'][k+':旧 OA 在用流程（2026）'] for k in ('models','flows')}
    def req(method,path,body=None,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print('Unexpected response',r.status_code,r.text[:1200],flush=True)
        check(method+' '+path+' HTTP '+str(status),r.status_code==status)
        return r.json()
    with FixtureCleanup() as clean:
        suffix=uuid.uuid4().hex[:9];mid='graphcheck_'+suffix;fid='graphflow_'+suffix
        fs=[{'key':k,'label':k,'type':t,'required':k=='title','width':1,'options':[]} for k,t in [('title','text'),('amount','number')]]
        m=req('POST','/api/admin/models',{'id':mid,'name':'验收连线 '+suffix,'description':'Temporary exact-ID fixture','categoryId':cats['models'],'schema':{'titleField':'title','fields':fs}});clean.register('models',mid)
        req('POST','/api/admin/models/'+mid+'/publish',{'version':m['version']})
        def node(key):return {'id':key,'name':key,'approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{'title':'READ','amount':'EDIT'},'before':[],'after':['RECORD_CHECKPOINT']}
        application=node('napplication');application['approver']={'type':'APPLICANT','id':'','includeDescendants':False};application['fields']={'title':'EDIT','amount':'EDIT'}
        archive=deepcopy(application);archive.update(id='narchive',name='归档')
        def edge(key,a,b,c=None):return {'id':key,'name':key,'from':a,'to':b,'condition':c}
        d={'modelId':mid,'modelVersion':1,'nodes':[node('nfirst'),node('nsecond')],'application':application,'archive':archive,'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS'],'connections':[
            edge('e1','napplication','nfirst',{'field':'amount','op':'GT','value':300}),edge('e2','napplication','narchive',{'field':'amount','op':'LE','value':300}),
            edge('e3','nfirst','nsecond',{'field':'amount','op':'GT','value':300}),edge('e4','nfirst','narchive',{'field':'amount','op':'LE','value':300}),edge('e5','nsecond','narchive')]}
        f=req('POST','/api/admin/flow-designs',{'id':fid,'name':'验收连线 '+suffix,'categoryId':cats['flows'],'definition':d});clean.register('flows',fid)
        req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':f['version']})
        def record(amount):
            values={'title':'验收单据 '+suffix};values.update({} if amount is None else {'amount':amount})
            r=req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':values});clean.register('records',r['id']);return r
        def start(rec,target=fid,status=200):
            r=req('POST','/api/flows/runs',{'workflowId':target,'workflowVersion':1,'recordId':rec['id'],'recordVersion':rec['version'],'requestId':str(uuid.uuid4())},status)
            if status==200:clean.register('runs',r['id'])
            return r
        r=start(record(300));check('Boundary goes directly to archive',r['status']=='APPROVED' and not r['activeTasks'])
        r=start(record(301));check('High amount enters first real approval',r['nodeId']=='nfirst')
        preview=req('GET','/api/flows/runs/'+r['id']+'/route-preview');check('Preview retains all explicit edges',preview['directed'] and len(preview['connections'])==5)
        def decide(run,patch=None,decision='APPROVE'):
            req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':decision,'comment':'验收意见','patch':patch or {}})
            return req('GET','/api/flows/runs/'+run['id'])
        r=decide(r,{'amount':200});check('Outgoing rule reads committed approval edits',r['status']=='APPROVED' and not r['activeTasks'])
        r=start(record(900));r=decide(r);check('Second approval receives token',r['nodeId']=='nsecond');r=decide(r);check('Reconverging route archives once',r['status']=='APPROVED')
        r=start(record(500));r=decide(r,decision='RETURN');check('Return preserves revision behavior',r['status']=='RETURNED');req('POST','/api/flows/runs/'+r['id']+'/resubmit',{'version':r['version'],'recordVersion':r['recordVersion'],'comment':'验收重新提交'});r=req('GET','/api/flows/runs/'+r['id']);check('Resubmit re-enters configured application path',r['nodeId']=='nfirst');r=decide(r,{'amount':100});check('Resubmitted workflow completes',r['status']=='APPROVED')
        rec=record(None);start(rec,status=400);current=req('GET','/api/models/'+mid+'/records/'+rec['id']);check('No matching outlet rolls back run and record state',current['approval_status']=='DRAFT')
        zero='direct_'+suffix;direct=deepcopy(d);direct['nodes']=[];direct['connections']=[edge('ez','napplication','narchive')]
        z=req('POST','/api/admin/flow-designs',{'id':zero,'name':'验收直接归档 '+suffix,'categoryId':cats['flows'],'definition':direct});clean.register('flows',zero);req('POST','/api/admin/flow-designs/'+zero+'/publish',{'version':z['version']});r=start(record(1),zero);check('Zero approval design completes without fake reviewer',r['status']=='APPROVED' and not r['activeTasks'])
        conditional='sole_'+suffix;single=deepcopy(d);single['nodes']=[];single['connections']=[edge('es','napplication','narchive',{'field':'amount','op':'GT','value':5})]
        c=req('POST','/api/admin/flow-designs',{'id':conditional,'name':'验收单出口条件 '+suffix,'categoryId':cats['flows'],'definition':single});clean.register('flows',conditional);req('POST','/api/admin/flow-designs/'+conditional+'/publish',{'version':c['version']})
        rec=record(1);start(rec,conditional,status=400);check('Sole exit condition is enforced by route delegate',req('GET','/api/models/'+mid+'/records/'+rec['id'])['approval_status']=='DRAFT')
        check('Sole matching conditional exit archives',start(record(6),conditional)['status']=='APPROVED')
        # Migrated business definitions are never published by acceptance.
        req('POST','/api/admin/flow-designs/oa_wf_303/publish',{'version':1},400)
        c=req('GET','/api/admin/flow-designs/oa_wf_303');check('Migration preparation blocks accidental publication',c['published_version']==0)
    (OUT/'http-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
    print('Temporary definitions and records cleaned; audit retained')

if __name__=='__main__':main()
