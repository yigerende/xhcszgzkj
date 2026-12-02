"""Publish role-specific mobile layouts through the portal editor's versioned APIs."""
from copy import deepcopy
import argparse
import json
from configure_business_desks import call, login, record, rows

# These references belong to the existing, permission-filtered portal widgets.
SERVICES = {
    'research': ('研发服务', [('my_changes','gitBranch'),('desk_delivery','folderOpen')]),
    'supply': ('收发业务', [('my_receipts','package'),('my_issues','truck')]),
    'finance': ('往来核对', [('desk_receivables','receipt'),('desk_payables','bank')]),
    'hr': ('人事办理', [('desk_onboard','addressBook'),('desk_probation','badge')]),
    'performance': ('考核办理', [('goals','goal'),('results','award')]),
    'self-service': ('个人办理', [('my_expenses','receipt'),('my_evaluations','clipboardCheck')]),
}
OVERVIEWS = {'research':'研发进展','supply':'采购与库存','finance':'财务概览','hr':'人员动态'}
def arrange(config, keys):
    widgets = config['widgets']
    by_id = {w['id']:w for w in widgets}
    old = sorted(widgets,key=lambda w:w['mobileOrder'])
    for i,key in enumerate(keys+[w['id'] for w in old if w['id'] not in keys]):
        by_id[key]['mobileOrder']=i

def executive_layout(config, items):
    config['banner']['title']='CEO 驾驶舱'
    sources = [('overview_sales','revenue'),('overview_receivables','ar'),
               ('overview_receivables','payments'),('overview_stock','stock'),
               ('overview_performance','score')]
    headline_id='executive_summary'
    # Carry the source rules and definitions together; do not combine differently scoped widgets.
    source=items[sources[0][0]]
    if any(items[key].get('audience',[])!=source.get('audience',[]) for key,_ in sources):
        raise ValueError('经营概览来源组件的可见范围不同')
    headline=deepcopy(source)
    headline.update(id=headline_id,title='经营概览',span=12,desktopVisible=False,showHeader=True)
    headline['analysis'].update(kpiLayout='cards',metrics=[
        deepcopy(next(m for m in items[key]['analysis']['metrics'] if m['id']==metric_id))
        for key,metric_id in sources])
    headline['appearance']=dict(overviewRegion='headline',headlineCount=5,emphasis='primary')
    if headline_id in items:
        items[headline_id].update(headline)
    else:
        config['widgets'].append(headline)
    for key, title, model, fields, icon in [
        ('executive_stock_book','库龄明细','sc_aging',['age_band','value','as_of'],'folder'),
        ('executive_profit_book','损益明细','fin_profit',['period','revenue','gross_profit'],'wallet'),
    ]:
        if key not in items:
            item=record(key,title,model,fields)
            item.update(pageId=source['pageId'],span=6,mobileOrder=0,mobileVisible=True,desktopVisible=False,showHeader=True)
            item['appearance'].update(overviewRegion='ledger',recordLayout='service',deskGroup='经营明细',icon=icon,caption='条记录')
            config['widgets'].append(item)
    panels=['overview_sales','overview_receivables','overview_stock','overview_performance','overview_efficiency','overview_returns']
    for key in panels:
        item=items[key]
        item['analysis']['kpiLayout']='rows'
        item.update(span=12,showHeader=True)
        item['appearance'].update(overviewRegion='more' if key in ('overview_sales','overview_receivables','overview_performance') else 'ledger',emphasis='standard')
    arrange(config,['actions',headline_id,'overview_revenue_trend','executive_stock_book','executive_profit_book',
                    'overview_stock','overview_returns','overview_efficiency','main_targets','main_aging',
                    'overview_aging_mix','overview_performance_mix'])

def layout(kind,config):
    items = {w['id']:w for w in config['widgets']}
    if kind=='ceo':
        executive_layout(config, items)
        return
    if kind=='self-service':
        for key,title,model,fields in [('my_expenses','我的报销','fin_expense',['expense_date','amount']),
                                       ('my_evaluations','我的自评','pm_self',['period','total'])]:
            if key in items:continue
            item=record(key,title,model,fields,person='person')
            item.update(pageId=items['work']['pageId'],span=6,mobileVisible=True,desktopVisible=False,
                        mobileOrder=len(items),showHeader=True)
            items[key]=item
            config['widgets'].append(item)
    headline=next(w for w in items.values() if w.get('appearance',{}).get('overviewRegion')=='headline')
    if kind in OVERVIEWS:headline['title']=OVERVIEWS[kind]
    headline['appearance']['emphasis']='primary'
    group,services=SERVICES[kind]
    for key,icon in services:items[key]['appearance'].update(mobileServiceGroup=group,icon=icon)
    quick=next(w['id'] for w in sorted(items.values(),key=lambda w:w['mobileOrder'])
               if w['type'] in ('apps','links') and w.get('mobileVisible',True))
    leading=[quick,headline['id']]
    if kind=='research':leading.append('my_tasks')
    if kind=='self-service':leading.append('sales_monthly_progress')
    if kind=='performance':leading.append('reviews')
    arrange(config,leading+[s[0] for s in services])

def application_body(app):
    return dict(id=app['id'],name=app['name'],description=app['description'],icon=app['icon'],
                    menuId=app['menu_id'],portalId=app['portal_id'],mode=app['mode'],
                    targetMenuId=app['target_menu_id'],enabled=app['enabled'],sortOrder=app['sort_order'],
                    version=app['version'],availability=app['availability'],availabilityNote=app['availability_note'])

def consolidate_sales(request, apps, apply):
    legacy=apps.get('marketing')
    if not legacy or not legacy['enabled']:
        return
    crm=apps['crm']
    if not crm['enabled'] or legacy['menu_id']!=crm['menu_id']:
        raise ValueError('请核对两个销售入口绑定的 CRM 菜单')
    desk=json.loads(crm['desk_json'])
    positions=list(dict.fromkeys(desk['positions']+json.loads(legacy['desk_json'])['positions']))
    if not apply:
        print('销售岗位统一到客户管理')
        return
    if positions!=desk['positions']:
        updated={k:desk.get(k) for k in ('categoryId','todoLabel','widgets')}
        request('PUT','mobile-applications/crm',dict(application_body(crm),desk=dict(updated,positions=positions)))
    request('PUT','mobile-applications/marketing',dict(application_body(legacy),enabled=False))
    print('已停用重复的营销业务工作台，销售岗位统一使用客户管理')

def consolidate_supply(request, apps, apply):
    old=apps.get('warehouse')
    if not old or not old['enabled']:
        return
    target=apps['supply']
    if not target['enabled'] or (target['menu_id'],target['portal_id'])!=(old['menu_id'],old['portal_id']):
        raise ValueError('请核对采购和仓库的工作台绑定')
    base=json.loads(target['desk_json'])
    warehouse=json.loads(old['desk_json'])
    if base['categoryId']!=warehouse['categoryId']:
        raise ValueError('请核对采购和仓库的流程分类')
    # Persist the combined desk first. A retry after an interruption keeps its settings.
    all_positions=list(dict.fromkeys(base['positions']+warehouse['positions']))
    rules={p['positionId']:p for p in base.get('positionTodos',[])}
    for desk in (warehouse,base):
        for position in desk['positions']:
            rules.setdefault(position,dict(positionId=position,todoLabel=desk['todoLabel'],widgets=desk['widgets']))
    new_desk=dict(categoryId=base['categoryId'],positions=all_positions,positionTodos=list(rules.values()),
                  todoLabel='业务待办',widgets=list(dict.fromkeys(base['widgets']+warehouse['widgets'])))
    if not apply:
        print('采购和仓库统一进入采购库存管理，按岗位显示待办')
        return
    if any(base.get(key)!=value for key,value in new_desk.items()):
        result=request('PUT','mobile-applications/supply',dict(application_body(target),desk=new_desk))
        saved=json.loads(result['desk_json'])
        if any(saved.get(key)!=value for key,value in new_desk.items()):
            raise RuntimeError('岗位配置尚未生效')
    request('PUT','mobile-applications/warehouse',dict(application_body(old),enabled=False))
    print('已合并采购库存移动入口')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--only',choices=['crm','ceo',*SERVICES])
    args=parser.parse_args()
    apply=args.apply
    session=login('admin')
    def request(method,path,body=None):
        response=call(session,method,'/api/admin/'+path,**({'json':body} if body is not None else {}))
        if not response.ok:raise RuntimeError((method,path,response.status_code,response.text[:380]))
        return response.json()
    apps={a['id']:a for a in request('GET','mobile-applications?pageSize=1000')['items']}
    if args.only in (None,'crm'):
        consolidate_sales(request,apps,apply)
        if args.only=='crm':return
    if args.only in (None,'supply'):
        consolidate_supply(request,apps,apply)
    for kind in ([args.only] if args.only else ['ceo',*SERVICES]):
        pid=apps[kind]['portal_id']
        path='portals/'+pid
        stored=request('GET',path)
        current=stored['configuration']
        target=deepcopy(current)
        layout(kind,target)
        if target==current:continue
        released=rows(f"SELECT configuration FROM portal_release WHERE template_id='{pid}' AND version={int(stored['publishedVersion'])}")[0]['configuration']
        if isinstance(released,str):released=json.loads(released)
        if released!=current:raise RuntimeError('该工作台有尚未发布的编辑：'+kind)
        if apply:
            saved=request('PUT',path,dict(version=stored['version'],configuration=target))
            version=request('POST',path+'/publish',dict(version=saved['version']))['publishedVersion']
            print(kind,'V'+str(version),flush=True)
        else:print(kind,'待发布')
if __name__=='__main__':main()

