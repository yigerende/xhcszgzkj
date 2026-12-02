"""Demonstrate real departmental writes -> review -> shared portal aggregates.

Temporary records are tracked by exact ID and cleaned; retained business demos stay.
"""
import sys,json,uuid
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import prepare_finance_linkage_demo as f
from smoke import check,checks,call
from fixture_cleanup import FixtureCleanup

def main():
    qs='?from=2026-01-01&to=2026-12-31'
    proof={}
    def data(pid,w,user='admin',query=qs):return f.req('GET',f'/portal/{pid}/analytics/{w}'+query,user=user)['metrics']
    def metrics(pid,w,user='admin',query=qs):return {m['id']:m for m in data(pid,w,user,query)}
    source=[]
    for k,v in f.state['objects'].items():
        if v['kind']=='model_record':
            r=f.req('GET','/models/'+v['modelId']+'/records/'+v['id'])
            check('Retained finance entry approved: '+k,r['approval_status']=='APPROVED')
            source.append(r)
    profit=[r for r in source if r['model_id']=='fin_profit'];position=[r for r in source if r['model_id']=='fin_position']
    expected={k:sum(float(r['data'][field]) for r in profit) for k,field in [('revenue','revenue'),('cost','operating_cost'),('gross_profit','gross_profit'),('net_profit','net_profit'),('expense','period_expense')]}
    expected['gross_margin']=100*expected['gross_profit']/expected['revenue']
    latest=max(position,key=lambda r:r['data']['as_of'])['data']
    expected.update({k:latest[k] for k in ['cash','assets','liabilities','receivables']});expected['debt_ratio']=100*latest['liabilities']/latest['assets']
    for cw,fw in [('finance_kpis','financial_kpis'),('balance','financial_balance')]:
        cm=metrics(f.CEO,cw);fm=metrics(f.FIN,fw,'demo_finance')
        for key,m in cm.items():
            check('CEO and finance both equal source ledger: '+key,abs(m['value']-expected[key])<.000001 and m['value']==fm[key]['value'] and m['sourceId']==fm[key]['sourceId'])
            proof[key]=dict(value=m['value'],source=m['sourceId'],count=m['recordCount'])
    trend=metrics(f.CEO,'revenue_trend')['revenue'];check('Revenue trend uses six real accounting periods',trend['points']['total']==6 and sum(p['value'] for p in trend['points']['items'])==expected['revenue'])
    previous=metrics(f.CEO,'balance',query='?from=2026-01-01&to=2026-09-30');sept=next(r['data'] for r in position if r['data']['as_of']=='2026-09-30')
    check('September cutoff selects September approved balance, not October or sum of history',previous['assets']['value']==sept['assets'] and previous['assets']['recordCount']==1)
    with FixtureCleanup() as cleanup:
        tag=uuid.uuid4().hex[:10];body=deepcopy(profit[0]['data']);body.update(title='临时财务联调 '+tag,company='隔离财务验证 '+tag,period='2026-10-01',revenue=1234,operating_cost=800)
        r=f.req('POST','/models/fin_profit/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=body,draft=False),'demo_finance');cleanup.register('records',r['id'])
        check('Finance employee draft never enters approved revenue',metrics(f.CEO,'finance_kpis')['revenue']['value']==expected['revenue'])
        body={**r['data'],'revenue':4321};r=f.req('PUT','/models/fin_profit/records/'+r['id'],dict(version=r['version'],data=body,draft=False),'demo_finance')
        check('Changed draft remains excluded',metrics(f.FIN,'financial_kpis','demo_finance')['revenue']['value']==expected['revenue'])
        flow=next(x for x in f.req('GET','/flows/catalog?modelId=fin_profit&modelVersion=1',user='demo_finance') if x['id']=='fin_profit_review')
        run=f.req('POST','/flows/runs',dict(workflowId=flow['id'],workflowVersion=flow['version'],workflowRevision=flow.get('revision'),recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())),'demo_finance');cleanup.register('runs',run['id'])
        check('Submitted but unreviewed finance entry stays excluded',metrics(f.CEO,'finance_kpis')['revenue']['value']==expected['revenue'])
        d=f.req('GET','/flows/runs/'+run['id'],user='demo_manager')
        f.req('POST','/flows/runs/'+run['id']+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment='临时联调：验证复核后门户同源取数，随后归档。',patch={}),user='demo_manager')
        check('Real manager approval updates both portals on next read',metrics(f.CEO,'finance_kpis')['revenue']['value']==expected['revenue']+4321 and metrics(f.FIN,'financial_kpis','demo_finance')['revenue']['value']==expected['revenue']+4321)
        r=f.req('GET','/models/fin_profit/records/'+r['id'],user='demo_finance');f.req('POST','/models/fin_profit/records/'+r['id']+'/archive',dict(version=r['version']),user='demo_finance')
        check('Archived validation entry disappears from both portals',metrics(f.CEO,'finance_kpis')['revenue']['value']==expected['revenue'] and metrics(f.FIN,'financial_kpis','demo_finance')['revenue']['value']==expected['revenue'])
        # Existing HR business config is reused unchanged; HR writes, portal count follows.
        old=metrics(f.HR,'workspace_kpis','demo_hr')['m_hr_training_plan_count']['value']
        template=f.req('GET','/models/hr_training_plan/records?pageSize=10',user='demo_hr')['items'][0]
        body={**template['data'],'title':'临时人事培训联调 '+tag,'note':'仅验证人事业务与门户链路，随后归档。'}
        r=f.req('POST','/models/hr_training_plan/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=body,draft=False),user='demo_hr');cleanup.register('records',r['id'])
        check('HR-created training plan increments HR portal immediately',metrics(f.HR,'workspace_kpis','demo_hr')['m_hr_training_plan_count']['value']==old+1)
        f.req('POST','/models/hr_training_plan/records/'+r['id']+'/archive',dict(version=r['version']),user='demo_hr')
        check('HR archive restores count without portal configuration changes',metrics(f.HR,'workspace_kpis','demo_hr')['m_hr_training_plan_count']['value']==old)
    employee=f.login('employee')
    check('Ordinary employee cannot read finance reports',call(employee,'GET','/api/models/fin_profit/records').status_code==403)
    check('Ordinary employee cannot read CEO financial metrics',call(employee,'GET','/api/portal/'+f.CEO+'/analytics/finance_kpis'+qs).status_code in [403,404])
    before=json.loads((f.ROOT/'.local/portal-business-linkage-before.json').read_text('utf-8'))
    sources=[]
    for pid,p in before.items():
        current=f.req('GET','/admin/portals/'+pid)
        if pid not in [f.CEO,f.FIN]:check('Preserved portal version and configuration: '+current['configuration']['name'],current==p)
        for w in current['configuration']['widgets']:
            if 'analysis' not in w:continue
            results={m['id']:m for m in data(pid,w['id'])}
            for m in w['analysis']['metrics']:
                result=results[m['id']]
                if m['sourceType']!='pending':check('Bound source executes: '+current['configuration']['name']+'/'+w['id']+'/'+m['id'],result['status'] in ['CONNECTED','PARTIAL','EMPTY','DENIED'])
                sources.append(dict(portalId=pid,portal=current['configuration']['name'],widget=w['id'],metric=m['id'],sourceType=m['sourceType'],sourceId=m['sourceId'],schemaVersion=m['schemaVersion'],status=result['status']))
    f.OUT.joinpath('business-linkage-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
    f.OUT.joinpath('business-linkage-proof.json').write_text(json.dumps(dict(metrics=proof,portals=sources,financialRecords=[dict(id=r['id'],modelId=r['model_id'],status=r['approval_status']) for r in source]),ensure_ascii=False,indent=2),'utf-8')
    print('Business-to-portal linkage verified; temporary validation data cleaned.',flush=True)

if __name__=='__main__':main()
