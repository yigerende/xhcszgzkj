"""Latest authorized report selection, live changes and legacy snapshot compatibility."""
import json, uuid
from copy import deepcopy
from smoke import ROOT, login, call, check, checks
from fixture_cleanup import FixtureCleanup
from category_fixtures import category_id

OUT=ROOT/'docs/verification/portal-business-linkage'
OUT.mkdir(parents=True,exist_ok=True)

def main():
    admin,employee=login('admin'),login('employee')
    mid='snapshot_'+uuid.uuid4().hex[:10];pid=None
    def req(method,path,body=None,user=admin,status=200):
        r=call(user,method,'/api'+path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:400]}')
        return r.json() if r.content else None
    def grant(key,rules):
        p='/admin/access/resources/'+key;v=req('GET',p)
        return req('PUT',p,{**v['resource'],'rules':rules})
    rules=[dict(subjectType='USER',subjectId=u,minLevel=0,maxLevel=100,includeDescendants=False) for u in ['admin','employee']]
    with FixtureCleanup() as cleanup:
        try:
            fields=[dict(key=k,label=k,type=t,required=k=='title',width=1,options=[]) for k,t in [('title','text'),('grouping','text'),('date','date'),('amount','number'),('debt','number')]]
            req('POST','/admin/models',dict(id=mid,name='临时最新快照联调',description='自动验收后精确清理',categoryId=category_id('models'),schema=dict(titleField='title',fields=fields)))
            cleanup.register('models',mid)
            req('POST','/admin/models/'+mid+'/publish',dict(version=1))
            for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op,rules)
            def record(group,date,amount,debt,user=admin):
                r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='隔离快照验证',grouping=group,date=date,amount=amount,debt=debt)),user)
                cleanup.register('records',r['id']);return r
            a1=record('A','2026-05-31',100,20)
            a2=record('A','2026-06-30',160,80)
            b1=record('B','2026-05-31',300,30)
            future=record('A','2026-12-31',999,999)
            record('A','2026-06-30',77777,77777,employee)
            record('UNDATED',None,333,3)
            metric=dict(id='value',label='快照',domain='assets',sourceType='model',sourceId=mid,schemaVersion=1,aggregation='sum',valueField='amount',secondField='debt',dateField='date',timeMode='snapshot',snapshotMode='latest',snapshotGroupField='grouping',statuses=[],unit='元')
            def w(id,type='kpi',**kw):return dict(id=id,type=type,title=id,span=12,analysis=dict(metrics=[{**metric,**kw}],dimension='grouping'))
            ceo=req('GET','/admin/portals/ffa1d6fc-8f91-4aa1-a165-47483d07f2c7')
            p=req('POST','/admin/portals',dict(name='临时快照联调',categoryId=ceo['categoryId'],theme='blue',autoAssign=False,isDefault=False,priority=0,audience=[dict(type='USER',id='admin',descendants=False,minLevel=0,maxLevel=100)],widgets=[w('latest'),w('ratio',aggregation='ratio',valueField='debt',secondField='amount'),w('legacy',snapshotMode='all'),w('rank','ranking'),w('approved',statuses=['APPROVED'])]))
            pid=p['id'];p=req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']))
            def data(widget='latest',to='2026-06-30',suffix=''):
                return req('GET',f'/portal/{pid}/analytics/{widget}?from=2026-01-01&to={to}'+suffix)['metrics'][0]
            r=data();check('Each group uses latest authorized report, excluding future/undated/other owner',r['value']==460 and r['recordCount']==2 and r['snapshotAsOf']=='2026-06-30')
            check('Historical cutoff selects historical balances',data(to='2026-05-31')['value']==400)
            check('No history before first report',data(to='2026-04-30')['status']=='EMPTY')
            check('Debt ratio is aggregate debt / aggregate assets',abs(data('ratio')['value']-110/460*100)<1e-8)
            check('Legacy snapshot still aggregates all authorized current records',data('legacy')['value']==1892 and data('legacy')['previous'] is None)
            check('Unapproved source records excluded',data('approved')['status']=='EMPTY')
            a2=req('PUT','/models/'+mid+'/records/'+a2['id'],dict(version=a2['version'],data={**a2['data'],'amount':200}))
            check('Business edit is visible on next analytics request',data()['value']==500)
            missing=record('B','2026-06-30',None,50)
            r=data();check('Incomplete latest record stays partial, never falls back to old amount',r['status']=='PARTIAL' and r['value']==200 and r['missingValues']==1 and r['recordCount']==2)
            req('POST','/models/'+mid+'/records/'+missing['id']+'/archive',dict(version=missing['version']))
            check('Archive is reflected immediately',data()['value']==500)
            for i in range(11):record('Extra'+str(i),'2026-06-01',1,0)
            r1=data('rank')['points'];r2=data('rank',suffix='&page=2')['points']
            check('Latest snapshots keep real nonoverlapping grouped pagination',r1['total']==13 and len(r1['items'])==10 and len(r2['items'])==3 and not {x['label'] for x in r1['items']}&{x['label'] for x in r2['items']})
            for size in [10,50,100,1000]:check('Latest page size '+str(size),data('rank',suffix='&pageSize='+str(size))['points']['pageSize']==size)
            for key in ['amount','grouping','date']:
                policy=req('POST','/admin/model-security/'+mid+'/fields',dict(field=key));resource=policy['read_resource'];original=req('GET','/admin/access/resources/'+resource)
                try:
                    grant(resource,[]);r=data()
                    check('Live '+key+' field revocation hides value and counts',r['status']=='DENIED' and r['value'] is None and 'recordCount' not in r and r['points']['total']==0)
                finally:grant(resource,original['rules'])
            for patch in [dict(snapshotMode='injected'),dict(snapshotGroupField='amount'),dict(timeMode='period'),dict(snapshotGroupField="grouping');SELECT 1--")]:
                c=deepcopy(p['configuration']);c['widgets'][0]['analysis']['metrics'][0].update(patch)
                req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=c),status=400)
            check('Invalid snapshot modes and field injection rejected',True)
        finally:
            if pid:
                p=req('GET','/admin/portals/'+pid);req('DELETE','/admin/portals/'+pid+'?version='+str(p['version']))
            (OUT/'snapshot-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')

if __name__=='__main__':main()
