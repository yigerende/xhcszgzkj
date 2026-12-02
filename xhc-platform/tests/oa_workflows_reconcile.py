"""Read-only reconciliation of imported definitions and retained real data."""
import json
import sys
from pathlib import Path
from smoke import login, call

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import rows, values

def main():
    local=ROOT/'.local/oa-workflow-import-20261110'
    plan=json.loads((local/'import-plan.json').read_text('utf-8'))
    before=json.loads((local/'local-inventory.json').read_text('utf-8'))
    session=login('admin')
    def get(path):
        r=call(session,'GET',path);assert r.status_code==200,(path,r.status_code);return r.json()
    models={x['id']:x for x in get('/api/admin/models')}
    flows={x['id']:x for x in get('/api/admin/flow-designs')}
    for kind,live in [('models',models),('flows',flows)]:
        for old in before[kind]:
            current=get('/api/admin/flow-designs/'+old['id']) if kind=='flows' else live[old['id']]
            assert all(current[key]==value for key,value in old.items()),old['id']
    for item in plan['items']:
        m=get('/api/admin/models/'+item['model']['id'])
        f=get('/api/admin/flow-designs/'+item['flow']['id'])
        assert m['schema']==item['model']['schema'] and m['published_version']==1
        assert f['definition']==item['flow']['definition'] and f['published_version']==0
    exact_models={m['id'] for m in before['models']}|{x['model']['id'] for x in plan['items']}
    exact_flows={f['id'] for f in before['flows']}|{x['flow']['id'] for x in plan['items']}
    assert set(models)==exact_models and set(flows)==exact_flows,'Unexpected active definition; inspect rather than delete'
    directory=json.loads((ROOT/'.local/oa-directory-import-20261110/import-manifest.json').read_text('utf-8'))
    protected={}
    for key,table,column in [('users','app_user','username'),('organizations','org_unit','id'),('positions','app_position','id')]:
        protected[key]=rows(f'SELECT count(*) AS total FROM {table} WHERE enabled AND {column} IN ({values(directory[key])})')[0]['total']
        assert protected[key]==len(directory[key])
    crm=rows("SELECT kind,count(*) AS total FROM crm_record WHERE id IN (SELECT record_id FROM crm_source_import) AND NOT archived GROUP BY kind")
    crm={x['kind']:x['total'] for x in crm}
    assert crm=={'customers':562,'contacts':231},crm
    protected['crm']=crm
    imported_records=rows(f"SELECT count(*) AS total FROM model_record WHERE model_id IN ({values(x['model']['id'] for x in plan['items'])}) AND NOT archived")[0]['total']
    assert imported_records==0
    report=dict(matched=True,models=48,flows=48,sourceFields=sum(len(i['fieldMapping']) for i in plan['items']),nodes=sum(len(i['sourceNodeIds']) for i in plan['items']),links=sum(len(i['flow']['definition']['connections']) for i in plan['items']),preservedModels=len(before['models']),preservedFlows=len(before['flows']),activeModels=len(models),activeFlows=len(flows),noUnexpectedActiveDefinitions=True,importedBusinessRecords=imported_records,protected=protected)
    (local/'configuration-reconciliation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    (ROOT/'docs/verification/oa-workflows-20261110/reconciliation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
