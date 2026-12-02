"""Read-only verification of CEO R&D tab, underlying records and old portal pages."""
import json
from copy import deepcopy as cp
from smoke import ROOT,login,call
from audit import sql
from research_test_identity import employee_identity
OUT=ROOT/'docs/verification/research-optimization-20261110';checks=[]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    (OUT/'ceo-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8');assert ok,name
def normalized(x):
    if isinstance(x,list):return [normalized(v) for v in x]
    if isinstance(x,dict):return {k:normalized(v) for k,v in x.items() if k not in ['scopePersonField','scopeDepartmentField','scopeNote','recordScope'] and not(k=='versionScope' and v=='exact' or k=='filters' and v==[] or k=='formulaNote' and v=='' or k=='stageOrder' and v==[] or k=='kpiLayout' and v=='cards')}
    return x
def main(a,e):
    before=json.loads((ROOT/'.local/research-optimization-20261110/ceo-before.json').read_text('utf-8'))
    pid=before['id'];r=call(a,'GET','/api/admin/portals/'+pid);assert r.status_code==200
    live=r.json();c=live['configuration'];check('CEO research tab published',[p['title'] for p in c['pages']].count('研发经营')==1)
    check('CEO audience and default-home policy unchanged',all(c[k]==before['configuration'][k] for k in ['audience','isDefault','autoAssign','priority']))
    changed={'research','research_overview','research_tasks_mix','research_projects_trend'}
    old={x['id']:x for x in before['configuration']['widgets'] if x['id'] not in changed};now={x['id']:x for x in c['widgets']}
    check('Existing CEO metrics preserved apart from authorized subject mapping',all(normalized(now[k])==normalized(v) for k,v in old.items()))
    widgets=[x for x in c['widgets'] if x['pageId']=='research'];check('All 17 R&D widgets are ordinary portal configuration',len(widgets)==17)
    output={}
    for w in widgets:
        if w['type'] not in ['kpi','ranking','composition','trend']:continue
        r=call(a,'GET',f'/api/portal/{pid}/analytics/{w["id"]}?from=2026-01-01&to=2026-12-31&pageSize=10');check('Live analytics '+w['id'],r.status_code==200)
        data=r.json();output[w['id']]=data
        check('No invalid or denied configured metric '+w['id'],all(m['status'] not in ['INVALID','DENIED'] for m in data['metrics']))
        check('Calculation notes directly accompany values '+w['id'],all(bool(m.get('formulaNote')) for m in data['metrics']))
    measures={m['id']:m for m in output['research_overview']['metrics']}
    for mid,metric in [('rd_project','projects')]:
        count=int(sql("SELECT count(*) FROM model_record WHERE NOT archived AND model_id='"+mid+"'"))
        check(mid+' includes existing and new version records',measures[metric]['value']==count)
    count=int(sql("SELECT count(*) FROM model_record WHERE NOT archived AND model_id='rd_task' AND data->>'status'=U&'\\5DF2\\5B8C\\6210'"))
    check('Accepted tasks match the real completion state',measures['accepted']['value']==count)
    check('Industry stage and financial row presentation configured',now['rd_ceo_outcomes']['analysis']['chart']=='stages' and now['research']['analysis']['kpiLayout']=='rows')
    h=float(sql(r"SELECT coalesce(sum((data->>'hours')::numeric),0) FROM model_record WHERE NOT archived AND model_id='rd_hours' AND data->>'status'=U&'\5DF2\786E\8BA4' AND data->>'work_date' BETWEEN '2026-01-01' AND '2026-12-31'"))
    check('Confirmed hours agree with underlying business ledger',(measures['hours']['value'] or 0)==h)
    finance=output['research']['metrics'];check('Unconnected project financial metrics do not invent zeros',all(x['status']=='PENDING' and x['value'] is None for x in finance if x['id']!='research_spend'))
    r=call(e,'GET','/api/portal/layout?portalId='+pid);check('Ordinary employee cannot view CEO dashboard',r.status_code in [403,404])
    r=call(e,'GET',f'/api/portal/{pid}/analytics/research_overview?from=2026-01-01&to=2026-12-31');check('Direct metric URL cannot bypass CEO audience',r.status_code in [403,404])
    (OUT/'ceo-snapshot.json').write_text(json.dumps(dict(portalId=pid,publishedVersion=live['publishedVersion'],pages=c['pages'],widgets=[dict(id=w['id'],title=w['title'],type=w['type']) for w in widgets]),ensure_ascii=False,indent=2),'utf-8')
if __name__=='__main__':
    a=login('admin')
    with employee_identity(a) as (_,e):main(a,e)
