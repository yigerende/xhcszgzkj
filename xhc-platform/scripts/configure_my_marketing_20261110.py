"""Additive personal marketing workspace. No business samples or external connection."""
import json
from copy import deepcopy
import configure_research as b
from application_config import Application,field,person,num,money,date,select,ref,rng

OUT=b.ROOT/'configurations/marketing-personal';OUT.mkdir(exist_ok=True)
ROLES=['ADMIN','MK_SALES','MK_MANAGER','MK_EXECUTIVE']
ROOT_MENU='menu:custom:8be502364f534b21ad2baf418bd95e6a'
GROUP_MENU='menu:custom:ca128debdd3f4ae2915a5a827c278f7c'

def metric(id,label,source,model='',**kw):
 return dict(id=id,label=label,sourceType=source,sourceId=model,domain='sales',aggregation='sum',valueField='amount',scopeMode='currentUser',scopePersonField='@owner',currency='CNY',unit='元',precision=2,timeMode='period',dateField='@created',**kw)
def widget(id,type,title,span=12,**kw):
 return dict(id=id,type=type,title=title,span=span,pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=0,appearance=dict(density='compact',icon='chart',caption='仅本人归属 · 实时授权'),**kw)

def main():
 b.RECEIPT=b.ROOT/'.local/marketing-personal-20261110-receipt.json';b.state=json.loads(b.RECEIPT.read_text('utf-8')) if b.RECEIPT.exists() else {};b.a=b.login('admin')
 if b.state.get('status')=='INSTALLED':print('Already installed; preserve administrator edits');return
 app=Application('marketing-personal','业务员个人经营',dict(MK_SALES='营销业务员',MK_MANAGER='营销主管',MK_EXECUTIVE='营销经营管理'))
 stock=app.model('mk_responsibility_stock','业务员责任库存','目标与经营',[
  person('owner','责任业务员',True),field('allocation_id','责任分配明细 ID',required=True),
  ref('material','物料','sc_material',required=True),ref('warehouse','仓库','sc_warehouse',required=True),
  field('batch','批号'),field('unit','计量单位',required=True),num('quantity','责任库存数量',True),num('reserved','已占用数量',True),num('available','可用数量',True),num('idle','呆滞数量',True),money('value','责任库存金额',True),select('currency','币种',['CNY','USD','EUR','HKD'],True),date('as_of','来源核对日期',True),field('source_id','金蝶源记录 ID',required=True),field('note','责任归属说明','textarea',width=3)
 ],['title','material','warehouse','quantity','reserved','available','idle','value','as_of'],icon='warehouse',read=ROLES,write=['ADMIN'],source_system='金蝶云星空责任库存分配',readAllRoles=['ADMIN'],personalFields=['owner'])
 stock['schema']['constraints'] += [rng(k) for k in ['quantity','reserved','available','idle','value']]
 stock['schema']['workspace']['views']=[stock['schema']['workspace']['views'][1]]
 stock['schema']['workspace']['views'][0]['name']='我的责任库存'
 stock['schema']['workspace']['sourceNotice']='按责任业务员及分配明细 ID 核对，区分现存、占用、可用、呆滞和金额；不同物料计量单位不得直接相加。金蝶云星空尚未对接，当前不代表实时库存。'
 stock['schema']['view']['detailLinks']=['title','material']
 (OUT/'manifest.json').write_text(json.dumps(app.data,ensure_ascii=False,indent=2),'utf-8')
 ready=b.install_definition('models',stock,'b5e36c77-4f0d-40fa-bd68-9a3bfebb8857')
 for op in ['read','create','edit','delete']:b.grant('model:'+stock['id']+':'+op,ROLES if op=='read' else ['ADMIN'],True)
 b.scope(stock['id'],'read','PERSON_FIELD',ROLES,dict(field='owner'))
 b.scope(stock['id'],'read','ALL',['ADMIN'])
 for permission in ['records:read','portals:read','model:pm_result:read','crm:orders:read','crm:receivables:read']:b.grant(permission,ROLES)
 security=b.request('GET','/admin/model-security/pm_result')
 own=next(r for r in security['scopes'] if r['operation']=='read' and r['scope']=='PERSON_FIELD' and json.loads(r['configuration']['value']).get('field')=='person')
 b.grant(own['resource_id'],ROLES)
 def menu(key,name,page,parent,sort,icon):
  b.state.setdefault('menus',{})
  if key not in b.state['menus']:
   m=b.request('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=parent,pageKey=page,icon=icon,sortOrder=sort,enabled=True,minLevel=0,description='业务员本人经营 · 后台配置'))
   b.state['menus'][key]=m['id'];b.persist()
  b.grant(b.state['menus'][key],ROLES,True);return b.state['menus'][key]
 stock_menu=menu('stock','我的责任库存','model-view:mk_responsibility_stock:mine',GROUP_MENU,0,'warehouse')
 performance_menu=menu('performance','我的绩效结果','model-view:pm_result:mine',GROUP_MENU,1,'award')
 pm=b.request('GET','/admin/models/pm_result')
 order=metric('order','本期已审订单额','crm','orders',statuses=['已通过','待交付','部分交付','已交付'],description='本人负责、当前已审及交付状态的 CRM 订单含税金额；按订单创建日期统计。不是金蝶确认销售收入。')
 receivable=metric('receivable','我的回款计划余额','crm','receivables',secondField='received',statuses=['未到期','待回款','部分回款'],description='本人负责的有效回款计划金额减已登记回款；当前未结清余额。不是金蝶已过账应收。');receivable.update(aggregation='difference',timeMode='snapshot')
 performance=metric('performance','最近发布绩效','model','pm_result',schemaVersion=pm['published_version'],filters=[dict(field='status',value='已发布')],snapshotMode='latest',snapshotGroupField='person',description='本人截至所选期间结束日期最近一次已发布绩效结果。');performance.update(domain='performance',aggregation='avg',valueField='final_score',timeMode='snapshot',dateField='release_on',scopePersonField='person',unit='分')
 inventory=metric('stock','责任库存金额','pending','mk_responsibility_stock',description='归属本人责任／已分配的库存金额；金蝶尚未对接。数量按物料及计量单位查看，不混加。');inventory.update(domain='warehouse',valueField='value',timeMode='snapshot',scopePersonField='owner')
 financial_sales=metric('recognized_sales','金蝶确认销售额','pending',description='待接金蝶云星空已审核销售收入、退货与折让，按真实业务员归属和会计期间核对。')
 financial_ar=metric('financial_ar','金蝶账面应收','pending',description='待接金蝶云星空应收明细，按真实业务员归属、币种和截止日期核对。');financial_ar.update(domain='finance',timeMode='snapshot')
 widgets=[widget('personal_kpis','kpi','我的经营概览',analysis=dict(metrics=[order,receivable,inventory,performance])),
  widget('financial_sources','kpi','财务确认口径',analysis=dict(kpiLayout='rows',metrics=[financial_sales,financial_ar])),
  widget('personal_links','apps','个人工作入口',menuIds=[stock_menu,performance_menu]),
  widget('my_orders','crmRecords','我的销售订单',6,sourceId='orders',mode='mine',height=400),
  widget('my_receivables','crmRecords','我的应收与回款计划',6,sourceId='receivables',mode='mine',height=400),
  widget('order_trend','trend','本人订单趋势',6,analysis=dict(chart='area',metrics=[{**order,'id':'order_trend'}])),
  widget('my_inventory','records','我的责任库存明细',6,sourceId=stock['id'],recordView='mine',recordDisplay=dict(fields=['quantity','reserved','available','idle']),height=400),
  widget('my_performance','records','我的绩效结果',6,sourceId='pm_result',recordView='mine',recordDisplay=dict(fields=['period','final_score','grade','coefficient'],statusField='status'),height=360),
  widget('my_target','records','我的销售目标',6,sourceId='mk_person_target',recordView='mine',recordDisplay=dict(fields=['period','order_target','order_actual','receipt_actual']),height=360),
  widget('source_note','text','数据口径',blocks=[dict(type='paragraph',text='只展示登录员工本人负责的业务。销售订单、回款计划读取 CRM；绩效读取人事管理已发布结果。管理员进入此页同样限定本人。'),dict(type='paragraph',text='责任库存按“业务员责任／已分配库存”核对，按物料、仓库、批号和计量单位查看现存、占用、可用、呆滞；金蝶云星空未实际连接，相关财务与库存口径显示待接入。')])]
 for i,w in enumerate(widgets):w['mobileOrder']=i
 cfg=dict(name='我的营销业绩',theme='blue',layoutStyle='workplace',contentStyle='focus',mobileLayout='workbench',autoAssign=False,isDefault=False,priority=10,columns=12,gap=18,audience=[dict(type='ROLE',id=r,minLevel=0,maxLevel=100,descendants=False) for r in ROLES],pages=[dict(id='main',title='我的业绩')],banner=dict(visible=True,showGreeting=False,title='我的营销业绩',subtitle='销售、责任库存、应收与绩效 · 每一项都对应自己的业务',density='slim',decoration='circuit'),dashboard=dict(enabled=True,defaultPeriod='year'),navigation=dict(placement='sidebar',standalone=False,featured=False,showEntries=False,description='业务员个人经营',icon='chart',sortOrder=30),widgets=widgets)
 (OUT/'portal.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf-8')
 if 'portal' not in b.state:
  p=b.request('POST','/admin/portals',{**cfg,'categoryId':'ffe2abf3-47c8-4828-a0ad-9bf1247379a9'});b.state['portal']=p['id'];b.persist()
 p=b.request('GET','/admin/portals/'+b.state['portal'])
 if not p['publishedVersion']:p=b.request('POST','/admin/portals/'+p['id']+'/publish',dict(version=p['version']))
 menu('workspace','我的业绩','portal:'+p['id'],ROOT_MENU,0,'chart')
 b.state['modelVersion']=ready['published_version'];b.state['portalVersion']=p['publishedVersion'];b.state['status']='INSTALLED';b.persist()
 print('Personal marketing installed through configuration; no sample data or external connections')
if __name__=='__main__':main()
