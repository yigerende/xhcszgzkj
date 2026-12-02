"""Explicit, resumable local configuration import using existing audited APIs.
No requests are sent to the source OA. Existing definitions are never overwritten.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.local/oa-workflow-import-20261110'
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    raw=(OUT/'import-plan.json').read_bytes();plan=json.loads(raw)
    assert len(plan['items'])==48 and plan['excludedWorkflowIds']==['1','140']
    if not args.apply:print('48 reviewed workflow configurations; no writes');return
    assert json.loads((OUT/'backup-verified.json').read_text('utf-8'))['restoreListVerified']
    path=OUT/'import-manifest.json';fingerprint=hashlib.sha256(raw).hexdigest()
    receipt=json.loads(path.read_text('utf-8')) if path.exists() else {'source':'weaver_oa','planSha256':fingerprint,'categories':{},'models':{},'flows':{},'requests':[],'cleanupProtected':True,'historicalInstancesImported':False}
    assert receipt['planSha256']==fingerprint,'Frozen plan changed; stop rather than overwrite'
    session=login('admin')
    def save():path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    def request(method,url,body=None):
        r=call(session,method,url,**({'json':body} if body is not None else {}))
        if method!='GET':
            receipt['requests'].append({'method':method,'path':url,'status':r.status_code,'requestId':r.headers.get('X-Request-Id')});save()
        if r.status_code!=200:
            (OUT/'import-error.json').write_text(r.text,'utf-8');raise RuntimeError(f'{method} {url}: HTTP {r.status_code}; response saved locally')
        return r.json()
    def category(kind,name,parent=None):
        key=kind+':'+name
        if key in receipt['categories']:return receipt['categories'][key]
        matches=request('GET','/api/admin/engine-categories/'+kind+'?pageSize=1000&q='+__import__('urllib.parse',fromlist=['quote']).quote(name))['items']
        exact=[x for x in matches if x['name']==name]
        description='旧 OA 2026 年实际使用流程迁移；系统提醒排除；关联暂不接。'
        if exact:
            assert len(exact)==1 and exact[0]['description']==description and exact[0].get('parent_id')==parent,'Unrelated existing category; do not overwrite'
            result=exact[0]
        else:result=request('POST','/api/admin/engine-categories/'+kind,{'name':name,'description':description,'sortOrder':500,'parentId':parent})
        receipt['categories'][key]=result['id'];save();return result['id']
    existing_models={x['id']:x for x in request('GET','/api/admin/models')};existing_flows={x['id']:x for x in request('GET','/api/admin/flow-designs')}
    before=json.loads((OUT/'local-inventory.json').read_text('utf-8'))
    assert all(m['id'] in existing_models for m in before['models']) and all(f['id'] in existing_flows for f in before['flows'])
    roots={kind:category(kind,'旧 OA 在用流程（2026）') for kind in ('models','flows')}
    for i,item in enumerate(plan['items']):
        cats={kind:category(kind,'OA · '+item['category'],roots[kind]) for kind in roots}
        model=item['model'];mid=model['id'];flow=item['flow'];fid=flow['id']
        if mid not in receipt['models']:
            if mid in existing_models:
                result=request('GET','/api/admin/models/'+mid)
                assert result['schema']==model['schema'] and result['description']==model['description'] and result['category_id']==cats['models'],'Existing model differs; preserve it'
            else:result=request('POST','/api/admin/models',dict(model,categoryId=cats['models']))
            receipt['models'][mid]={'sourceWorkflowId':item['sourceWorkflowId'],'version':result['version'],'publishedVersion':result['published_version']};save()
        if not receipt['models'][mid]['publishedVersion']:
            current=request('GET','/api/admin/models/'+mid)
            assert current['schema']==model['schema'],'User changed imported model; preserve it'
            if current['published_version']==0:current=request('POST','/api/admin/models/'+mid+'/publish',{'version':current['version']})
            receipt['models'][mid].update(version=current['version'],publishedVersion=current['published_version']);save()
        if fid not in receipt['flows']:
            if fid in existing_flows:
                result=request('GET','/api/admin/flow-designs/'+fid)
                assert result['definition']==flow['definition'] and result['category_id']==cats['flows'],'Existing flow differs; preserve it'
            else:result=request('POST','/api/admin/flow-designs',dict(flow,categoryId=cats['flows']))
            receipt['flows'][fid]={'sourceWorkflowId':item['sourceWorkflowId'],'version':result['version'],'publishedVersion':result['published_version'],'status':'DRAFT_PENDING_ASSOCIATIONS'};save()
        print(f'Configured {i+1}/48: source workflow {item["sourceWorkflowId"]}',flush=True)
    receipt['complete']=True;save();print('All 48 local models and workflow drafts created. No source writes or historical instances.')

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
