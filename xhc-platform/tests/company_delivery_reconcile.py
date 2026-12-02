"""Read-only reconciliation against exact import and test receipts, not obsolete config baselines."""
import json,sys
from smoke import ROOT,login,call
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows,values
OUT=ROOT/'docs/verification/flow-density-research'

def main():
 a=login('admin')
 def get(p):
  r=call(a,'GET','/api'+p);assert r.status_code==200,(p,r.status_code);return r.json()
 plan=json.loads((ROOT/'.local/oa-workflow-import-20261110/import-plan.json').read_text('utf-8'))
 for item in plan['items']:
  m=get('/admin/models/'+item['model']['id']);f=get('/admin/flow-designs/'+item['flow']['id'])
  assert m['schema']==item['model']['schema'] and m['published_version']==1
  assert f['definition']==item['flow']['definition'] and f['published_version']==0
 directory=json.loads((ROOT/'.local/oa-directory-import-20261110/import-manifest.json').read_text('utf-8'));protected={}
 for key,table,column in [('users','app_user','username'),('organizations','org_unit','id'),('positions','app_position','id')]:
  protected[key]=rows(f'SELECT count(*) n FROM {table} WHERE enabled AND {column} IN ({values(directory[key])})')[0]['n'];assert protected[key]==len(directory[key])
 crm=rows('SELECT kind,count(*) n FROM crm_record WHERE id IN (SELECT record_id FROM crm_source_import) AND NOT archived GROUP BY kind')
 assert {x['kind']:x['n'] for x in crm}=={'customers':562,'contacts':231}
 portals=rows("SELECT name,published_version FROM portal_template WHERE id IN ('3efd873f-ec36-48b8-aee7-908d0c9b0fdf','3a998f10-4288-4d88-9d4c-4a509bbbbeab') OR name='CEO驾驶舱' AND deleted_at IS NULL")
 art=json.loads((ROOT/'design/company-carousel-20261110/assets.json').read_text('utf-8'))['assets']
 assert rows(f"SELECT count(*) n FROM business_file WHERE id IN ({values(x['id'] for x in art)})")[0]['n']==4
 carousel=json.loads((OUT/'carousel-checks.json').read_text('utf-8'));pid=carousel['portalRemoved']
 assert rows(f"SELECT count(*) n FROM portal_template WHERE id='{pid}' AND deleted_at IS NULL")[0]['n']==0
 audits=rows(f"SELECT action,count(*) n FROM audit_event WHERE resource_id='{pid}' AND outcome='SUCCESS' GROUP BY action")
 assert any('publish' in x['action'] for x in audits) and any('delete' in x['action'] for x in audits),audits
 removed=rows("SELECT details->'targetIds' ids FROM audit_event WHERE action='maintenance:cleanup' AND object_type='carousel-test-images'")
 assert removed
 removed_ids=[x for r in removed for x in r['ids']]
 assert rows(f"SELECT count(*) n FROM business_file WHERE id IN ({values(removed_ids)})")[0]['n']==0
 for report in ['portal-record-checks.json','personal-marketing-checks.json']:
  result=json.loads((OUT/report).read_text('utf-8'));fixture=json.loads((ROOT/'.local'/('fixture-cleanup-'+result['fixture']+'.registered.json')).read_text('utf-8'))
  for kind,table,active in [('models','business_model','deleted_at IS NULL'),('flows','workflow_design','deleted_at IS NULL'),('records','model_record','NOT archived')]:
   assert rows(f'SELECT count(*) n FROM {table} WHERE id IN ({values(fixture[kind])}) AND {active}')[0]['n']==0
  if report.startswith('personal'):
   targets=rows("SELECT details->'targetIds' ids FROM audit_event WHERE action='maintenance:cleanup' AND object_type='personal-marketing-crm-fixtures' AND resource_id='"+result['fixture']+"'")[0]['ids']
   assert rows(f'SELECT count(*) n FROM crm_record WHERE id IN ({values(targets)}) AND NOT archived')[0]['n']==0
 version=rows('SELECT version FROM flyway_schema_history WHERE success ORDER BY installed_rank DESC LIMIT 1')[0]['version']
 report=dict(importedSchemasUnchanged=48,importedDraftsUnchanged=48,protectedCrm=crm,protectedDirectory=protected,currentPortals={p['name']:p['published_version'] for p in portals},migration=version,formalArtworkRetained=4,testImageFilesRemoved=len(removed_ids),testPortalsRemoved=True,testModelAndCrmFixturesInactive=True,portalAuditActions=audits,note='Preserves newer formal R&D v1.69 configuration; no mutation or external OA access.')
 (OUT/'protected-data-checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
 print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
