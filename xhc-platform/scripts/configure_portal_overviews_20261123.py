"""Publish the reviewed role portal layouts through the portal editor APIs."""
import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from smoke import call, login
from fixture_cleanup import rows

COMPANY = '3efd873f-ec36-48b8-aee7-908d0c9b0fdf'
LOCAL = ROOT / '.local/portal-single-screen-20261123'
# Primary workload and time series for each operational department.
DEPARTMENTS = {
    '运营门户': ('my_orders', 'sales', '本人销售订单登记趋势'),
    '研发门户': ('my_tasks', 'research', '本人研发任务登记趋势'),
    '采购门户': ('my_delivery', 'procurement', '本人交期跟进登记趋势'),
    '仓库门户': ('my_receipts', 'warehouse', '本人入库任务登记趋势'),
    '财务门户': ('payment', 'salary', '发放登记趋势'),
    '人事门户': ('my_training', 'hr', '本人培训计划登记趋势'),
}
FEATURED = {
    '研发门户': ['my_tasks', 'team_overdue', 'team_projects'],
    '仓库门户': ['my_receipts', 'my_issues', 'aging'],
    '采购门户': ['my_delivery', 'my_shortage', 'my_orders'],
    '财务门户': ['batches', 'calculations', 'payment'],
    '人事门户': ['attendance', 'profiles', 'pm_reviews'],
    '运营门户': ['my_orders', 'my_delivery', 'my_shortage'],
    '营销门户': ['my_orders', 'my_followups', 'my_opportunities'],
}

def arrange_board(cfg,personal):
    """Assign editable regions to the authorized blocks of each published page."""
    widgets = cfg['widgets']
    index = {w['id']: w for w in widgets}
    name = cfg['name']
    if name == 'CEO驾驶舱':
        def copy_to_main(source, key, title=None):
            w = deepcopy(index[source])
            w.update(id=key,pageId='main',mobileOrder=len(widgets))
            if title: w['title']=title
            widgets.append(w)
            return w
        copy_to_main('customer_kpis','main_customers')
        stages=copy_to_main('sales_stages','main_pipeline','在跟商机阶段')
        stages['analysis'].update(chart='stages',stageOrder=['需求确认','方案评估','报价送样','商务谈判'])
        copy_to_main('customer_mix','main_customer_mix','客户等级分布')['analysis']['chart']='bar'
        aging=copy_to_main('customer_mix','main_aging','应收账龄')
        ar=deepcopy(next(m for w in personal['widgets'] if w['id']=='personal_kpis' for m in w['analysis']['metrics'] if m['id']=='receivable'))
        ar.update(scopeMode='authorized',scopeNote='当前权限可见的 CRM 回款计划。',label='回款计划余额',description='按到期日和所选截止日计算账龄，用当前未收余额分组。')
        aging['analysis'].update(metrics=[ar],dimension='@age.due_date',chart='segmented')
        customers=copy_to_main('orders_list','main_customer_list','客户跟进明细')
        customers.update(sourceId='customers',mode='all')
        copy_to_main('orders_list','main_orders','销售订单履约')
        copy_to_main('payments_list','main_payments','已登记回款')
        copy_to_main('sales_owners','main_sales_rank','销售团队贡献')
        copy_to_main('rd_ceo_tasks','main_task_mix','任务交付状态')['analysis']['chart']='bar'
    # A time series and a current-state distribution reuse the published metric,
    # including its scope, filters and version. Never substitute synthetic points.
    if '移动工作台' in name and not any(w['type']=='trend' for w in widgets):
        k=next((w for w in widgets if w['type']=='kpi'),None)
        if k:
            metric=k['analysis']['metrics'][0]
            for kind,title in [('trend',metric['label']+'登记趋势'),('composition',metric['label']+'状态分布')]:
                w=deepcopy(k);w.update(id='desk_'+kind,type=kind,title=title,mobileOrder=len(widgets))
                m=deepcopy(metric);m.update(timeMode='period' if kind=='trend' else 'snapshot',dateField='@created')
                w['analysis'].update(metrics=[m],dimension='@status',chart='area' if kind=='trend' else 'bar')
                widgets.append(w)
            cfg['dashboard'].update(enabled=True,defaultPeriod='month')
    for page in cfg['pages']:
        ws=[w for w in widgets if w['pageId']==page['id']]
        buckets={k:[] for k in ['headline','analysis','ledger','context','attention','more']}
        def put(w,region):
            if w is not None and all(w not in entries for entries in buckets.values()):
                buckets[region].append(w)
        def candidates(types):
            return [w for w in ws if w['type'] in types and all(w not in entries for entries in buckets.values())]
        local={w['id']:w for w in ws}
        if name=='CEO驾驶舱' and page['id']=='main':
            for key in ['overview_sales','overview_receivables','overview_stock','overview_performance','overview_efficiency','overview_returns','main_customers']:
                w=local[key];put(w,'headline');w['appearance']['headlineCount']=2 if key=='overview_sales' else 1
            for key in ['overview_revenue_trend','main_pipeline','main_aging']:put(local[key],'analysis')
            put(local['main_customer_list'],'ledger');put(local['main_orders'],'context');put(local['main_sales_rank'],'context')
            put(local['main_payments'],'attention');put(local['main_task_mix'],'attention')
        else:
            ks=candidates({'kpi'})
            for w in ks[:3]:
                put(w,'headline')
                w['appearance']['headlineCount']=min(len(w['analysis']['metrics']),max(2,8//max(1,min(3,len(ks)))))
            charts=candidates({'trend','composition','ranking'})
            charts.sort(key=lambda w:0 if w['type']=='trend' else 1)
            for w in charts[:3]:put(w,'analysis')
            lists=candidates({'records','crmRecords','directory'})
            primary=(FEATURED.get(name) or [None])[0]
            put(local.get(primary) or (lists[0] if lists else None),'ledger')
            for w in candidates({'records','crmRecords','risks','targets'}):
                if len(buckets['analysis'])>=3:break
                put(w,'analysis')
            for w in candidates({'records','crmRecords','ranking','composition','risks','targets'})[:2]:put(w,'context')
            for kind in [{'work'},{'calendar','risks','targets'},{'records','crmRecords'},{'apps','links'}]:
                if len(buckets['attention'])>=2:break
                possible=candidates(kind)
                if possible:put(possible[0],'attention')
            if ws and not any(buckets.values()):put(ws[0],'ledger')
        for w in ws:put(w,'more')
        for region,items in buckets.items():
            for w in items:w.setdefault('appearance',{})['overviewRegion']=region
        # Keep the configured order within each region, and the primary metrics
        # in the exact order the administrator sees on screen.
        ws[:]=[w for group in buckets.values() for w in group]
        order={w['id']:i for i,w in enumerate(ws)}
        page_slots=[i for i,w in enumerate(widgets) if w['pageId']==page['id']]
        for i,w in zip(page_slots,ws):
            widgets[i]=w;w['mobileOrder']=order[w['id']]

def prepare(cfg, personal, model_versions):
    cfg = deepcopy(cfg)
    name = cfg['name']
    cfg.update(contentStyle='overview', background='#f3f4f5', gap=9, padding=10)
    page = cfg['pages'][0]['id']
    widgets = cfg['widgets']
    by_id = {w['id']: w for w in widgets}
    if name in DEPARTMENTS:
        source_id, domain, title = DEPARTMENTS[name]
        anchor = by_id[source_id]
        crm = anchor['type'] == 'crmRecords'
        display = anchor.get('recordDisplay', {})
        personal_scope = anchor.get('mode') == 'mine' if crm else display.get('dataScope') == 'SELF'
        series = deepcopy(next(w for w in personal['widgets'] if w['type'] == 'trend'))
        series.update(id='role_activity_trend', pageId=page, title=title, audience=deepcopy(anchor['audience']),
                      mobileVisible=anchor['mobileVisible'], desktopVisible=anchor['desktopVisible'])
        metric = series['analysis']['metrics'][0]
        metric.update(id='registrations', label=title, description='按业务记录创建日汇总当前授权范围内的笔数。',
                      domain=domain, sourceType='crm' if crm else 'model', sourceId=anchor['sourceId'],
                      schemaVersion=0 if crm else model_versions[anchor['sourceId']], versionScope='exact' if crm else 'compatible',
                      scopeMode='currentUser' if personal_scope else 'authorized',
                      scopePersonField=('@owner' if crm else display['personField']) if personal_scope else '',
                      aggregation='count', valueField='', statuses=[], unit='笔', precision=0)
        widgets.append(series)
        # Keep the same authorized ownership as the source series. Group the current
        # workload by its business status, or by approval status for payroll records.
        mix = deepcopy(series)
        mix.update(id='role_workload_status',type='composition',title={
            '运营门户':'本人订单履约状态','研发门户':'本人研发任务状态','采购门户':'本人交期跟进状态',
            '仓库门户':'本人入库任务状态','财务门户':'发放登记审批状态','人事门户':'本人培训计划状态',
        }[name])
        mix['analysis'].update(chart='bar',dimension=display.get('statusField') or '@status')
        mix['analysis']['metrics'][0].update(id='workload',label=mix['title'],timeMode='snapshot',
                                              description='按当前授权范围及记录状态统计。')
        widgets.append(mix)
        cfg['dashboard'].update(enabled=True, defaultPeriod='month')
    if name == '营销门户':
        for source in personal['widgets']:
            if source['id'] in ('personal_kpis','order_trend','my_receivables','my_inventory','my_performance'):
                widget = deepcopy(source)
                widget.update(id='sales_'+source['id'], pageId=page)
                widgets.append(widget)
        sample = by_id['my_opportunities']
        stage = deepcopy(next(w for w in widgets if w['id']=='sales_order_trend'))
        stage.update(id='sales_pipeline',title='我的在跟商机阶段',type='composition',audience=deepcopy(sample['audience']))
        statuses = ['需求确认','方案评估','报价送样','商务谈判']
        stage['analysis'].update(chart='stages',dimension='@status',stageOrder=statuses)
        stage['analysis']['metrics'][0].update(id='opportunities',label='在跟商机',sourceId='opportunities',
              aggregation='count',valueField='',precision=0,unit='笔',statuses=statuses,timeMode='snapshot',
              description='当前归属本人的商机，按 CRM 业务阶段汇总。')
        widgets.append(stage)
        cfg['dashboard'].update(enabled=True, defaultPeriod='quarter')
    if name in ('营销门户','我的营销业绩'):
        kpi=next(w for w in widgets if w['id'] in ('personal_kpis','sales_personal_kpis'))
        ms=kpi['analysis']['metrics']
        stock=next(m for m in ms if m['id']=='stock')
        stock.update(sourceType='model',schemaVersion=model_versions['mk_responsibility_stock'],versionScope='compatible',dateField='as_of',snapshotMode='latest',snapshotGroupField='allocation_id',description='责任库存台账中每项分配截至期末的最新 CNY 金额；按当前业务员过滤。',filters=[dict(field='currency',value='CNY')])
        paid=deepcopy(ms[0]);paid.update(id='received',label='本期已登记回款',sourceId='payments',statuses=['已登记'],dateField='paid_date',description='按实际回款登记日期汇总本人的 CNY 回款。')
        pipeline=deepcopy(ms[0]);pipeline.update(id='pipeline',label='在跟商机',sourceId='opportunities',statuses=['需求确认','方案评估','报价送样','商务谈判'],timeMode='snapshot',aggregation='count',valueField='',precision=0,unit='笔',description='本人当前在跟的商机数量。')
        ms.insert(1,paid);ms.insert(-1,pipeline)
        trend=next(w for w in widgets if w['id'] in ('order_trend','sales_order_trend'))
        booked=deepcopy(ms[0]);booked.update(id='booked',label='订单登记额',statuses=['草稿','待审批','已通过','待交付','部分交付','已交付'],description='按创建日期汇总本人已登记的有效订单，含草稿。')
        trend['title']='订单登记与回款';trend['analysis']['metrics']=[booked,deepcopy(paid)]
        aging=deepcopy(trend);aging.update(id='ar_progress',type='composition',title='应收账龄')
        ar=deepcopy(next(m for m in ms if m['id']=='receivable'));aging['analysis'].update(metrics=[ar],dimension='@age.due_date',chart='segmented');widgets.append(aging)
    if name in ('仓库门户','财务门户','财务管理 · 移动工作台','人事管理 · 移动工作台'):
        cfg['dashboard']['defaultPeriod']='quarter'
    if len(cfg['pages']) > 1 and all(not p.get('scopeEnabled') and not p.get('audience') for p in cfg['pages']):
        cfg['pages'] = [cfg['pages'][0]]
        for w in widgets:
            w['pageId'] = page
    priorities = FEATURED.get(name, [])
    def order(w):
        if w['type'] == 'kpi': return 0
        if w['type'] in ('trend','composition','ranking','risks','targets'): return 1
        if w['id'] in priorities: return 2 + priorities.index(w['id']) / 10
        if w['type'] in ('records','crmRecords','directory'): return 3
        if w['type'] in ('work','calendar'): return 4
        if w['type'] in ('links','apps'): return 5
        return 6
    widgets.sort(key=order)
    for i,w in enumerate(widgets):
        w.update(height=0,mobileOrder=i)
        w.setdefault('appearance',{}).update(density='compact',accent='#215f9d')
        if w['type'] == 'directory' or w['type']=='text': w['span'] = 12
        elif w['type'] == 'kpi':
            peers = [k for k in widgets if k['pageId']==w['pageId'] and k['type']=='kpi']
            w['span'] = 4 if len(peers)>=3 else 6 if len(peers)==2 else 12
        else: w['span'] = 4
        if 'analysis' in w: w['analysis']['accent'] = '#215f9d'
    # After the two charts, the exception list completes the first three-column
    # row. The primary ledger takes the wider table area in the following row.
    if name in FEATURED:
        first, exception, other = (by_id[k] for k in FEATURED[name])
        widgets.remove(exception)
        widgets.insert(widgets.index(first),exception)
        first['span'] = 8
        other['span'] = 4
    arrange_board(cfg,personal)
    if name in ('仓库门户','财务门户','财务管理 · 移动工作台','人事管理 · 移动工作台'):
        cfg['dashboard']['defaultPeriod']='quarter'
    if name=='营销门户':
        regions={'sales_my_inventory':'context','sales_my_performance':'attention','my_followups':'attention','my_opportunities':'context','my_customers':'more','daily_tasks':'more','daily_calendar':'more'}
        for w in widgets:
            if w['id'] in regions:w['appearance']['overviewRegion']=regions[w['id']]
    for w in widgets:
        if 'analysis' not in w:continue
        metrics=w['analysis']['metrics']
        domain=metrics[0].get('domain','sales')
        theme={'finance':'#337f75','assets':'#598b86','profit':'#18817d','procurement':'#a77539','warehouse':'#527f79','hr':'#95744f','performance':'#88704f','research':'#48799b','cost':'#a47b49','salary':'#617f80','customers':'#627f9b'}
        w['analysis']['accent']=theme.get(domain,'#2767a2')
        if name=='CEO驾驶舱' and w['id']=='overview_revenue_trend':
            revenue=deepcopy(metrics[0])
            gross=deepcopy(next(m for m in next(x for x in widgets if x['id']=='overview_sales')['analysis']['metrics'] if m['id']=='gross'))
            w.update(title='营业收入与毛利')
            w['analysis'].update(accent='#296ba2',metrics=[revenue,gross])
    return cfg

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');apply=parser.parse_args().apply
    LOCAL.mkdir(exist_ok=True)
    session=login('admin')
    def req(method,path,data=None):
        r=call(session,method,'/api/admin/portals'+path,**({'json':data} if data is not None else {}))
        if r.status_code!=200: raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:320]}')
        return r.json()
    versions={r['id']:r['published_version'] for r in rows('SELECT id,published_version FROM business_model WHERE deleted_at IS NULL AND published_version IS NOT NULL')}
    active={m['id']:req('GET','/'+m['id']) for m in req('GET','?pageSize=100')['items'] if m['enabled'] and m['published_version']}
    assert active[COMPANY]['configuration']['name']=='公司门户'
    personal_id=next(k for k,d in active.items() if d['configuration']['name']=='我的营销业绩')
    personal_receipt=LOCAL/(personal_id+'.json')
    personal=(json.loads(personal_receipt.read_text('utf8'))['before'] if personal_receipt.exists() else active[personal_id])['configuration']
    for pid,d in active.items():
        if pid==COMPANY: continue
        receipt=LOCAL/(pid+'.json')
        old=json.loads(receipt.read_text('utf-8')) if receipt.exists() else {}
        cfg=d['configuration']
        if cfg.get('contentStyle')=='overview' and old.get('published'):
            if d['publishedVersion']!=old['published'] or cfg!=old['savedConfig']:continue
            target=prepare(old['before']['configuration'],personal,versions)
            if target==old['target']:continue
            if not apply:print(cfg['name'],len(target['widgets']));continue
            saved=req('PUT','/'+pid,dict(version=d['version'],configuration=target))
            old.update(savedVersion=saved['version'],savedConfig=saved['configuration'],target=target)
            receipt.write_text(json.dumps(old,ensure_ascii=False),'utf8')
        elif old.get('savedVersion')==d['version'] and cfg==old.get('savedConfig'):
            saved=d
        else:
            published=rows(f"SELECT configuration FROM portal_release WHERE template_id='{pid}' AND version={int(d['publishedVersion'])}")[0]['configuration']
            if isinstance(published,str):published=json.loads(published)
            if cfg!=published:raise RuntimeError('检测到未发布草稿：'+cfg['name'])
            if cfg.get('contentStyle')=='overview':continue
            target=prepare(cfg,personal,versions)
            if not apply:print(cfg['name'],len(target['widgets']));continue
            old={'before':d,'target':target}
            receipt.write_text(json.dumps(old,ensure_ascii=False),'utf8')
            saved=req('PUT','/'+pid,dict(version=d['version'],configuration=target))
            old.update(savedVersion=saved['version'],savedConfig=saved['configuration'])
            receipt.write_text(json.dumps(old,ensure_ascii=False),'utf8')
        if apply:
            result=req('POST','/'+pid+'/publish',dict(version=saved['version']))
            old['published']=result['publishedVersion'];receipt.write_text(json.dumps(old,ensure_ascii=False),'utf8')
            print(cfg['name'],'V'+str(result['publishedVersion']),flush=True)
    assert active[COMPANY]==req('GET','/'+COMPANY)

if __name__=='__main__':main()
