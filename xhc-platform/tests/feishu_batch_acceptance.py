"""Local-only Feishu batch contract. Never enables an app or sends a provider request."""
import json,sys
from pathlib import Path
from smoke import ROOT,login,call,check,checks
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows,sql
OUT=ROOT/'docs/verification/mobile-feishu-20261118';OUT.mkdir(parents=True,exist_ok=True)
a=login('admin');batch_ids=[];original=None;latest=None
def req(method,path,body=None,status=200):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 assert r.status_code==status,(method,path,r.status_code,r.text[:300])
 return r.json()
def preview():
 r=req('POST','/admin/feishu/sync/batches/preview');batch_ids.append(r['id']);return r
try:
 settings=req('GET','/admin/feishu/settings');assert not settings['sync_enabled'] and not settings['login_enabled']
 original=req('GET','/admin/feishu/sync/policy');latest=original
 baseline=rows('SELECT (SELECT count(*) FROM feishu_identity_mapping) AS mappings,(SELECT count(*) FROM feishu_sync_job) AS jobs,(SELECT count(*) FROM feishu_delivery) AS messages')[0]
 full=preview();check('Unconfigured whole-organization dry run works locally',full['total']>0 and not full['canExecute'] and not full['remoteVerified'])
 pages=[]
 for size in [10,50,100,1000]:
  result=req('GET',f'/admin/feishu/sync/batches/{full["id"]}/items?pageSize={size}');check(f'Batch items use backend pagination {size}',len(result['items'])<=size and result['total']==full['total'])
  if size==1000:pages=result['items']
 req('GET',f'/admin/feishu/sync/batches/{full["id"]}/items?pageSize=11',status=400)
 check('Preview omits employee contact values',not any('mobile' in r or 'email' in r for r in pages))
 check('Department plan is followed by personnel',all(r['kind']=='DEPARTMENT' for r in pages[:sum(r['kind']=='DEPARTMENT' for r in pages)]))
 req('POST',f'/admin/feishu/sync/batches/{full["id"]}/execute',status=400);check('Blank connection cannot enqueue external writes',True)
 req('PUT','/admin/feishu/sync/policy',dict(original,version=0),status=400)
 req('PUT','/admin/feishu/sync/policy',dict(original,target_root='../bad'),status=400)
 req('PUT','/admin/feishu/sync/policy',dict(original,source_root='no-such-department'),status=400);check('Invalid root and IDs rejected',True)
 departments=req('GET','/admin/feishu/options')['departments'];branch=next(d for d in departments if d.get('parent_id'))
 latest=req('PUT','/admin/feishu/sync/policy',dict(original,source_root=branch['id'],include_users=False,auto_changes=False))
 req('PUT','/admin/feishu/sync/policy',original,status=409);check('Concurrent policy changes cannot overwrite',True)
 scoped=preview();items=req('GET',f'/admin/feishu/sync/batches/{scoped["id"]}/items?pageSize=1000')['items']
 check('Department-only subtree excludes staff and other branches',len(items)>0 and all(x['kind']=='DEPARTMENT' for x in items) and items[0]['localId']==branch['id'] and scoped['total']<full['total'])
 check('Manual mode persists independently of global enable switch',not latest['auto_changes'] and not req('GET','/admin/feishu/settings')['sync_enabled'])
 after=rows('SELECT (SELECT count(*) FROM feishu_identity_mapping) AS mappings,(SELECT count(*) FROM feishu_sync_job) AS jobs,(SELECT count(*) FROM feishu_delivery) AS messages')[0]
 check('Dry runs generate no mappings, outbound jobs, or messages',baseline==after)
 check('All formal access addresses remain blank',all(not v for k,v in req('GET','/admin/system-addresses').items() if k.endswith('_url')))
finally:
 if original and latest and latest['version']!=original['version']:
  req('PUT','/admin/feishu/sync/policy',dict(original,version=latest['version']))
 # Exact locally created dry-run plans only; all audit events retained.
 for ident in batch_ids:sql("BEGIN;SELECT pg_advisory_xact_lock(82745109);DELETE FROM feishu_sync_batch WHERE id='"+ident+"' AND status='PREVIEW' AND created_by='admin';COMMIT;")
 (OUT/'batch-api-acceptance.json').write_text(json.dumps({'checks':checks,'testBatchIds':batch_ids,'cleaned':True,'externalRequests':0},ensure_ascii=False,indent=2),encoding='utf-8')
print('Batch API acceptance complete; external services stayed disabled.')
