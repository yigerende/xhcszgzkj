"""Local inbox classification and PC/H5 form spacing/layout acceptance; exact fixture cleanup."""
import copy,json,secrets,uuid
from urllib.parse import urlencode
from smoke import ROOT,login,call,client,check,checks,credentials
from fixture_cleanup import FixtureCleanup
from audit import sql
import flow_start_catalog_browser as browser

OUT=ROOT/'docs/verification/inbox-categories-spacing';OUT.mkdir(parents=True,exist_ok=True)
tag='inboxui_'+uuid.uuid4().hex[:8];fixture=FixtureCleanup();categories=[];users=[];a=None;measurements=[]
browser.session=tag
def req(method,path,body=None,status=200,session=None):
 r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 check(method+' '+path+' '+str(status),r.status_code==status)
 return r.json() if r.content else {}
def cat(kind,name,parent=None):
 c=req('POST','/admin/engine-categories/'+kind,dict(name=name,description='本轮验收后清理',sortOrder=9998,parentId=parent));categories.append((kind,c));return c
def run(fid,mid):
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title=tag,notes='fixture')));fixture.register('records',r['id'])
 r=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())));fixture.register('runs',r['id']);return r['id']
def decide(rid,decision='APPROVE'):
 r=req('GET','/flows/runs/'+rid)
 req('POST','/flows/runs/'+rid+'/decision',dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision=decision,comment='分类验收',patch={}))
def listing(mode,**params):return req('GET','/flows/inbox?'+urlencode(dict(mode=mode,q=tag,**params)))
def tree(mode,**params):return req('GET','/flows/inbox-categories?'+urlencode(dict(mode=mode,q=tag,**params)))

def main():
 global a
 a=login('admin');username=tag+'_other';password=secrets.token_urlsafe(24)
 req('POST','/admin/users',dict(username=username,displayName='分类隔离验收',orgId='example',securityLevel=30,roles=['EMPLOYEE','ADMIN'],positions=[],password=password));users.append(username)
 other=client();csrf=call(other,'GET','/api/auth/csrf').json();check('Other employee login',call(other,'POST','/api/auth/login',data=dict(username=username,password=password),headers={csrf['headerName']:csrf['token']}).status_code==200)
 mc=cat('models',tag+' 模型');parent=cat('flows',tag+' 主分类');ca=cat('flows',tag+' 子分类A',parent['id']);cb=cat('flows',tag+' 子分类B',parent['id']);hidden=cat('flows',tag+' 其他人分类')
 mid=tag+'_model';fields=[dict(key='title',label='验收标题',type='text',required=True,width=1,options=[]),dict(key='notes',label='说明',type='text',required=False,width=2,options=[])]
 schema=dict(columns=3,titleField='title',fields=fields,presentation=dict(columns=3,horizontalPadding=48,mobileHorizontalPadding=12,mobileColumns=1,fields={'notes':{'mobileWidth':1}}))
 m=req('POST','/admin/models',dict(id=mid,name=tag,description='布局和分类临时验收',categoryId=mc['id'],schema=schema));fixture.register('models',mid)
 for key in ['horizontalPadding','mobileHorizontalPadding']:
  for value in [-1,241,12.5,'24']:
   bad=copy.deepcopy(schema);bad['presentation'][key]=value
   req('PUT','/admin/models/'+mid,dict(name=tag,description='',version=m['version'],schema=bad),status=400)
 req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 saved=req('GET','/models/'+mid)
 check('Separate PC and mobile spacing persisted',saved['schema']['presentation']['horizontalPadding']==48 and saved['schema']['presentation']['mobileHorizontalPadding']==12)
 flows=[]
 for i,c in enumerate([ca,cb,hidden]):
  fid=tag+'_flow'+str(i)
  node=dict(id='nreview',name='布局审批',approver=dict(type='USER',id='admin' if i<2 else username,includeDescendants=False),approverPolicy=dict(self='ALLOW'),fields={'title':'READ','notes':'READ'},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'],formView=dict(mode='CUSTOM',config=dict(columns=3,horizontalPadding=64,mobileHorizontalPadding=20,fields={},order=['title','notes'])))
  definition=dict(modelId=mid,modelVersion=1,nodes=[node],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  f=req('POST','/admin/flow-designs',dict(id=fid,name=tag+' 流程'+str(i),categoryId=c['id'],definition=definition));fixture.register('flows',fid)
  req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=f['version']));flows.append(fid)
 ra=[run(flows[0],mid) for _ in range(12)];rb=[run(flows[1],mid) for _ in range(2)];run(flows[2],mid)
 check('Pending total excludes other assignee',listing('tasks')['total']==14)
 one=listing('tasks',categoryId=ca['id']);two=listing('tasks',categoryId=ca['id'],page=2)
 check('Category SQL pages count real tasks',one['total']==12 and len(one['items'])==10 and len(two['items'])==2 and not {x['taskId'] for x in one['items']}&{x['taskId'] for x in two['items']})
 for size in [10,50,100,1000]:check('Page size '+str(size),listing('tasks',categoryId=parent['id'],pageSize=size)['pageSize']==size)
 roots=tree('tasks')['items'];check('Task tree counts visible descendants only',len(roots)==1 and roots[0]['id']==parent['id'] and roots[0]['flow_count']==14 and roots[0]['child_count']==2)
 check('Lazy category children',len(tree('tasks',parentId=parent['id'])['items'])==2)
 check('Guessed other category stays empty',listing('tasks',categoryId=hidden['id'])['total']==0)
 for path in ['/flows/inbox?mode=tasks&categoryId=bad','/flows/inbox-categories?mode=bad','/flows/inbox-categories?pageSize=20']:req('GET',path,status=400)
 # Runtime task and historical schema keep node settings independent of the model's application settings.
 detail=req('GET','/flows/runs/'+ra[0]);check('Node template spacing survives rendering',detail['schema']['presentation']['horizontalPadding']==64 and detail['schema']['presentation']['mobileHorizontalPadding']==20)
 decide(ra[0]);decide(rb[0]);decide(ra[1],'RETURN')
 returned=req('GET','/flows/runs/'+ra[1]);req('POST','/flows/runs/'+ra[1]+'/resubmit',dict(version=returned['version'],recordVersion=returned['recordVersion'],comment='再次验收'));decide(ra[1])
 history=listing('handled',categoryId=parent['id']);check('Handled counts decisions including return and repeat approval',history['total']==4)
 check('Handled category A contains three decisions',listing('handled',categoryId=ca['id'])['total']==3)
 check('Handled tree count equals actual history',tree('handled')['items'][0]['flow_count']==4)
 check('Pending category count updates after decisions',tree('tasks')['items'][0]['flow_count']==11)
 check('Handled category search filters counts',req('GET','/flows/inbox-categories?'+urlencode(dict(mode='handled',q=tag+' 流程1')))['items'][0]['flow_count']==1)
 check('Other user cannot see my history categories',req('GET','/flows/inbox-categories?'+urlencode(dict(mode='handled',q=tag)),session=other)['total']==0)
 req('GET','/flows/handled/'+str(history['items'][0]['decisionId']),session=other,status=404)
 # Starting authority is independent of current tasks/handled access.
 resource='/admin/access/resources/flow:'+flows[0]+':start';v=req('GET',resource)
 req('PUT',resource,{**v['resource'],'rules':[dict(subjectType='USER',subjectId=username,minLevel=0,maxLevel=100,includeDescendants=False)]})
 check('No start grant does not hide assigned tasks',listing('tasks',categoryId=ca['id'])['total']==10)
 check('No start grant does not hide handled history',listing('handled',categoryId=ca['id'])['total']==3)
 # Real browser regression: visual classifications, start cards, model editor and PC/H5 template output.
 b=browser.b;value=browser.value
 b(['open','http://127.0.0.1:5173/'],['set','viewport','1366','900'],['wait','#username'],['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'],['wait','--fn',"!!document.querySelector('[aria-label=顶部模块]')"])
 for mode in ['tasks','handled']:
  b(['open','http://127.0.0.1:5173/requests/'+mode],['wait','.fi-sidebar'],['fill','.flow-search',tag],['click','.configured-inbox form button[type=submit]'],['wait','button[aria-label="展开'+parent['name']+'"]'],['click','button[aria-label="展开'+parent['name']+'"]'],['wait','button[title="'+ca['name']+'"]'],['click','button[title="'+ca['name']+'"]'],['wait','.flow-run-row'])
  check(mode+' UI selected category',value("document.querySelector('.fi-selected').textContent.includes("+json.dumps(ca['name'])+")"))
  check(mode+' no horizontal overflow',not value('document.documentElement.scrollWidth>innerWidth'))
  b(['screenshot',str(OUT/(mode+'-1366.png'))])
 b(['open','http://127.0.0.1:5173/requests/new'],['wait','.fc-card'])
 check('Application directory retains cards without category tree',not value("!!document.querySelector('.fc-sidebar,.fc-mobile-filter,.fi-sidebar')"))
 b(['screenshot',str(OUT/'start-cards.png')])
 b(['open','http://127.0.0.1:15174/models?model='+mid],['wait','.studio-sheet'])
 check('Both spacing controls visible in modeling',value("document.querySelectorAll('[aria-label$=左右留白像素]').length")==2)
 b(['fill','input[aria-label=电脑左右留白像素]','72'],['press','Tab'],['fill','input[aria-label=手机左右留白像素]','18'],['press','Tab'])
 check('Designer symmetric PC spacing updates',value("getComputedStyle(document.querySelector('.studio-sheet')).paddingLeft")=='72px' and value("getComputedStyle(document.querySelector('.studio-sheet')).paddingRight")=='72px')
 b(['click','.studio-tools button[data-audit=save]'],['wait','--fn',"document.querySelector('.studio-tools small')?.textContent==='草稿已保存'"])
 draft=req('GET','/admin/models/'+mid);check('Editor persisted independent values',draft['schema']['presentation']['horizontalPadding']==72 and draft['schema']['presentation']['mobileHorizontalPadding']==18)
 b(['screenshot',str(OUT/'model-spacing-controls.png')])
 # Node form workbench: two devices share layout, while each keeps its own symmetric spacing.
 b(['open','http://127.0.0.1:15174/workflows?model='+mid],['wait','.flow-actions'])
 row=value("[...document.querySelectorAll('.el-table__body tbody tr')].findIndex(x=>x.textContent.includes("+json.dumps(flows[1]) +"))")+1
 check('Target flow is present in filtered table',row>0)
 b(['click','.el-table__body tbody tr:nth-child('+str(row)+') .flow-actions button:first-child'],['wait','.inspector-tabs'],['click','.inspector-tabs button:nth-child(2)'],['click','.node-view button:first-of-type'],['wait','.view-sheet'],['wait','--fn',"!document.querySelector('.node-editor-lock').disabled"])
 b(['fill','input[aria-label=电脑左右留白像素]','80'],['press','Tab'])
 check('Node PC symmetric canvas margin',value("getComputedStyle(document.querySelector('.view-sheet')).paddingLeft")=='80px' and value("getComputedStyle(document.querySelector('.view-sheet')).paddingRight")=='80px')
 b(['click','.view-device button:nth-child(2)'],['fill','input[aria-label=手机左右留白像素]','24'],['press','Tab'])
 check('Node mobile symmetric canvas margin',value("getComputedStyle(document.querySelector('.view-sheet')).paddingLeft")=='24px' and value("getComputedStyle(document.querySelector('.view-sheet')).paddingRight")=='24px')
 check('Node mobile retains three columns and field widths',value("(()=>{const grid=document.querySelector('.view-field-grid');return getComputedStyle(grid).gridTemplateColumns.split(' ').length===3&&getComputedStyle(grid.querySelector('[data-view-field=notes]')).gridColumn==='span 2'})()"))
 check('Node workbench footer visible and page contained',value("document.querySelector('.node-studio-footer').getBoundingClientRect().bottom<=innerHeight&&! (document.documentElement.scrollWidth>innerWidth)"))
 b(['screenshot',str(OUT/'node-mobile-spacing.png')],['click','.view-device button:first-child'])
 check('Node device switch keeps independent PC value',value("document.querySelector('input[aria-label=电脑左右留白像素]').value")=='80')
 b(['screenshot',str(OUT/'node-pc-spacing.png')],['click','.node-studio-footer button:last-child'],['wait','--fn',"!document.querySelector('.node-form-dialog')?.checkVisibility()"],['click','.wfd-heading-actions >button:nth-of-type(4)'],['wait','--fn',"document.querySelector('.save-indicator')?.textContent==='已保存'"])
 node_saved=req('GET','/admin/flow-designs/'+flows[1])['definition']['nodes'][0]['formView']['config']
 check('Node draft persists both device margins',node_saved['horizontalPadding']==80 and node_saved['mobileHorizontalPadding']==24)
 b(['click','.node-view button:first-of-type'],['wait','.view-sheet'])
 check('Reopening node workbench retains PC value',value("document.querySelector('input[aria-label=电脑左右留白像素]').value")=='80')
 b(['click','.view-device button:nth-child(2)'])
 check('Reopening node workbench retains mobile value',value("document.querySelector('input[aria-label=手机左右留白像素]').value")=='24')
 b(['click','.node-studio-footer button:first-child'])
 # Published version remains 48 / 12 while the saved draft is 72 / 18.
 for origin,mobile,expected in [('http://127.0.0.1:5173',False,48),('http://127.0.0.1:15175/m',True,12)]:
  b(['open',origin+'/requests/new?flow='+flows[1]],['set','viewport',*(['390','844'] if mobile else ['1366','900'])],['wait','.model-input-grid'])
  shape=value("(()=>{const el=document.querySelector('.model-input-scroll'),g=document.querySelector('.model-input-grid'),cells=[...g.querySelectorAll(':scope>.model-field')],s=getComputedStyle(el);return {left:s.paddingLeft,right:s.paddingRight,columns:getComputedStyle(g).gridTemplateColumns.split(' ').length,spans:cells.map(x=>getComputedStyle(x).gridColumn),overflow:document.documentElement.scrollWidth>innerWidth}})()")
  check(('H5' if mobile else 'PC')+' application hides redundant buttons',not value("[...document.querySelectorAll('button')].some(x=>['业务审批','基础事项','基础事项申请','返回流程目录'].includes(x.textContent.trim()))"))
  measurements.append(dict(mobile=mobile,**shape));check(('H5' if mobile else 'PC')+' independent equal margins',shape['left']==shape['right']==str(expected)+'px')
  check(('H5' if mobile else 'PC')+' preserves three columns and field spans',shape['columns']==3 and shape['spans']==['span 1','span 2'] and not shape['overflow'])
  b(['screenshot',str(OUT/('mobile-form.png' if mobile else 'pc-form.png'))])
 b(['open','http://127.0.0.1:15175/m/requests/handled'],['wait','.fi-mobile-categories'],['click','.fi-mobile-categories'],['wait','button[aria-label="展开'+parent['name']+'"]'],['click','button[aria-label="展开'+parent['name']+'"]'],['wait','button[title="'+ca['name']+'"]'],['click','button[title="'+ca['name']+'"]'],['wait','.flow-run-row'])
 check('H5 handled category works',not value('document.documentElement.scrollWidth>innerWidth'))
 b(['screenshot',str(OUT/'mobile-handled.png')])
 check('Category reads leave audit',int(sql("SELECT count(*) FROM audit_event WHERE action='flow:inbox-categories' AND stage='RESULT'"))>0)

if __name__=='__main__':
 try:main()
 finally:
  try:browser.b(['close'])
  finally:
   try:fixture.cleanup()
   finally:
    if a:
     for user in users:
      u=next(x for x in req('GET','/admin/users') if x['username']==user);req('PUT','/admin/users/'+user+'/state',dict(version=u['version'],enabled=False))
     for kind,c in reversed(categories):
      current=req('GET','/admin/engine-categories/'+kind+'/'+c['id']);req('DELETE','/admin/engine-categories/'+kind+'/'+c['id']+'?version='+str(current['version']))
    (OUT/(tag+'.json')).write_text(json.dumps(dict(checks=checks,measurements=measurements,fixtureId=fixture.id,usersDisabled=users),ensure_ascii=False,indent=2),'utf-8')
