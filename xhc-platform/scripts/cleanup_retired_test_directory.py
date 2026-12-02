"""Exact reviewed disabled organization/position cleanup, via versioned audited recycle APIs."""
import json,re
from pathlib import Path
import configure_research as b
from cleanup_test_data import rows,values
ROOT=b.ROOT;folder=ROOT/'.local/hr-system-20261117';out=ROOT/'docs/verification/hr-suite-20261117/directory-cleanup.json'
def main():
 b.a=b.login('admin');r=b.request;plan=json.loads((folder/'directory-cleanup-plan.json').read_text('utf-8'))
 imported=json.loads((ROOT/'.local/oa-directory-import-20261110/import-manifest.json').read_text('utf-8'))
 protected=set()
 def collect(v):
  if isinstance(v,dict):
   for k,x in v.items():
    if k in ['id','orgId','positionId'] and isinstance(x,str):protected.add(x)
    collect(x)
  elif isinstance(v,list):
   for x in v:collect(x)
 collect(imported);results=[]
 for kind in ['positions','organizations']:
  remaining={x['id']:x for x in plan[kind]};table='app_position' if kind=='positions' else 'org_unit'
  while remaining:
   leaves=[x for x in remaining.values() if not any(c.get('parent_id')==x['id'] for c in remaining.values())]
   assert leaves,'Cycle in cleanup plan'
   for x in leaves:
    assert x['id'] not in protected and not x['enabled']
    assert re.search(r'验证|测试|验收|^ACCESS-|^SMOKE-|^DIR|^UI|^DOC SCOPE|示例|^CAPACITY |^演示',x['name']),x['name']
    current=rows('SELECT id,version,enabled,deleted_at FROM '+table+' WHERE id IN ('+values([x['id']])+')')[0]
    if not current['deleted_at']:
     assert not current['enabled'];r('DELETE','/admin/directory-recycle/'+kind+'/'+x['id']+'?version='+str(current['version']))
    results.append({'kind':kind,'id':x['id'],'name':x['name'],'result':'RECYCLED'});remaining.pop(x['id']);out.write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf-8')
 print('Recycled organizations',len(plan['organizations']),'positions',len(plan['positions']))
 print('Remaining orgs',rows('SELECT count(*) AS n FROM org_unit WHERE deleted_at IS NULL')[0]['n'])
if __name__=='__main__':main()
