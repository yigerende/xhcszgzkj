"""Visible admin edits, employee risk handling and mobile source entries. Exact-ID cleanup."""
import json,sys,time,uuid
from datetime import date
from smoke import ROOT,login,call,check,checks,credentials
from fixture_cleanup import FixtureCleanup
import flow_start_catalog_browser as browser
sys.path.insert(0,str(ROOT/'scripts'))
from application_config import field,num,person,select,ref,view,metric,date as datefield

OUT=ROOT/'docs/verification/supply-operations';OUT.mkdir(parents=True,exist_ok=True)
tag='sui_'+uuid.uuid4().hex[:8];browser.session=tag
fixture=FixtureCleanup();a=None;category=None;menus=[];timings=[]
value=browser.value

def b(*commands):
 expanded=[]
 for command in commands:
  if command[0]=='click':
   sel=json.dumps(command[1],ensure_ascii=False)
   expanded += [['eval',f"document.querySelector({sel})?.scrollIntoView({{block:'center'}});true"],['wait','--fn',f"(()=>{{const e=document.querySelector({sel});if(!e)return false;const r=e.getBoundingClientRect();if(!e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))){{e.scrollIntoView({{block:'center'}});window.__stableClick=null;return false}}const key=[r.x,r.y,r.width,r.height].join(',');if(window.__stableClick?.key!==key){{window.__stableClick={{key,since:performance.now()}};return false}}return performance.now()-window.__stableClick.since>250&&r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}})()"]]
  expanded.append(command)
 return browser.b(*expanded)

def req(method,path,body=None):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 assert r.status_code==200,f'{method} {path} {r.status_code} {r.text[:300]}'
 return r.json() if r.content else {}

def grant(resource):
 r=req('GET','/admin/access/resources/'+resource)['resource'];req('PUT','/admin/access/resources/'+resource,{**r,'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]})

def model(mid,name,fields,workspace,**extra):
 s=dict(titleField='title',columns=2,fields=[field('title','单据名称',required=True),*fields],workspace=workspace,serialization=dict(group=tag,field='title'),**extra)
 m=req('POST','/admin/models',dict(id=mid,name=name,description='浏览器隔离验收，结束清理',categoryId=category['id'],schema=s));fixture.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 menu=req('POST','/admin/menus',dict(name=name,kind='TOP_MENU',pageKey='model:'+mid,icon='warehouse',sortOrder=999,enabled=True,minLevel=0,description='隔离验收'));menus.append(menu['id']);grant(menu['id'])

def main():
 global a,category
 a=login('admin');category=req('POST','/admin/engine-categories/models',dict(name=tag,description='浏览器验收后清理',sortOrder=999))
 src=tag+'_stock';child=tag+'_disposal'
 workspace=dict(views=[view('main','库存风险工作台',['title','qty','unit','stage'])],relations=[],metrics=[metric('all','全部记录',icon='boxes'),metric('qty','可用数量','qty',icon='package')],appearance=dict(icon='warehouse',metricRows=1,mobileMetricRows=1),ownerField='owner',statusField='stage')
 rule=dict(id='low',name='安全库存不足',enabled=True,roles=[],ownerField='owner',asOfField='as_of',maxAgeDays=2,conditions=[dict(field='qty',op='LT',value=5)])
 model(src,'库存风险验收',[num('qty','可用数量'),field('unit','单位'),person('owner','负责人'),datefield('as_of','来源日期'),select('stage','来源状态',['可执行'])],workspace,alerts=[rule])
 scope=req('POST',f'/admin/model-security/{src}/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'])
 model(child,'处置申请验收',[ref('source','风险来源',src,required=True),field('unit','单位'),num('qty','处置数量')],dict(views=[view('main','处置申请',['title','unit','qty'])],relations=[],metrics=[],entryReference='source',entryMappings={'unit':'unit'}),constraints=[dict(type='REFERENCE_GUARD',reference='source',stateField='stage',states=['可执行'],approved=False,message='来源必须可执行'),dict(type='REFERENCE_LIMIT',reference='source',field='qty',source='qty',mappings={},message='累计不得超出来源数量')])
 record=req('POST',f'/models/{src}/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='PD 电源物料 · 隔离验收',qty=2,unit='个',owner={'id':'admin','label':'管理员'},as_of=date.today().isoformat(),stage='可执行')));fixture.register('records',record['id'])
 b(['open','http://127.0.0.1:15174/models?model='+src],['set','viewport','1366','900'],['wait','--fn',"!!document.querySelector('#username,.studio-tabs')"])
 if value("!!document.querySelector('#username')"):b(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'])
 b(['open','http://127.0.0.1:15174/models?model='+src],['wait','.studio-tabs'],['find','text','应用视图','click','--exact'],['wait','.alerts-editor'],['click','.alerts-editor .el-collapse-item__header'])
 b(['wait','.alerts-editor .grid input'],['fill','.alerts-editor .grid .el-form-item:nth-child(2) input','可用数量风险'],['fill','.alerts-editor .condition .el-input-number input','3'],['press','Tab'])
 previous=req('GET','/admin/models/'+src)['version']
 b(['screenshot',str(OUT/'admin-warning-editor.png')],['click','.studio-tools [data-audit="save"]'])
 for _ in range(40):
  current=req('GET','/admin/models/'+src)
  if current['version']>previous:break
  time.sleep(.1)
 else:raise AssertionError('Visible admin save did not commit')
 check('Admin edits warning name and threshold through real controls',current['schema']['alerts'][0]['name']=='可用数量风险' and current['schema']['alerts'][0]['conditions'][0]['value']==3)
 b(['click','.studio-tools button.el-button--primary'],['wait','.el-message-box'],['click','.el-message-box__btns button:last-child'],['wait','--fn',"document.body.innerText.includes('V2')"],['click','.alerts-editor .run-status button'],['wait','--fn',"document.querySelector('.run-status').innerText.includes('已检查')"])
 check('Admin immediate check evaluates published rule',req('GET',f'/models/{src}/alerts')['total']==1)
 b(['open','http://127.0.0.1:15174/models?model='+child],['wait','.studio-tabs'],['find','text','应用视图','click','--exact'],['wait','.entry-mappings'])
 check('Source-entry mappings display editable field choices',value("document.querySelector('.entry-mappings').innerText.includes('单位')"))
 b(['click','.ce .el-collapse-item:nth-child(1) .el-collapse-item__header'],['wait','.reference-config'],['screenshot',str(OUT/'admin-prerequisite.png')],['click','.ce .el-collapse-item:nth-child(2) .el-collapse-item__header'],['wait','--fn',"document.querySelector('.ce').innerText.includes('本单执行数量')"])
 check('Admin exposes source state and cumulative quantity editors',value("document.querySelector('.ce').innerText.includes('本单执行数量')"))
 b(['eval',"document.querySelector('.ce .el-collapse-item:nth-child(2)').scrollIntoView({block:'start'});true"],['screenshot',str(OUT/'admin-quantity-limit.png')])
 b(['open','http://127.0.0.1:5173/ledger/'+src],['wait','.model-alerts'],['click','.alert-title'],['wait','.model-alerts article'])
 for width in [1920,1366]:
  b(['set','viewport',str(width),'900']);check('Desktop warning panel fits '+str(width),not value('document.documentElement.scrollWidth>innerWidth+1'))
 b(['screenshot',str(OUT/'desktop-warning.png')],['click','.model-alerts article>button:last-child'],['wait','--fn',"!document.querySelector('.model-alerts article')"],['select','select[aria-label="预警状态"]','ACKNOWLEDGED'],['wait','.model-alerts article'])
 check('Employee page records warning responsibility',value("document.querySelector('.model-alerts article').innerText.includes('已接手')"))
 b(['click','.model-alerts article>button:first-of-type'],['wait','.configured-entries a[target="_blank"]'],['screenshot',str(OUT/'source-business-entries.png')],['click','.configured-entries a:last-child'],['wait','input[aria-label="单位"]'])
 check('PC source entry opens mapped form in new tab',len(b(['tab','list'])[-1]['result']['tabs'])==2 and value("document.querySelector('input[aria-label=单位]').value")=='个')
 b(['tab','close'],['open','http://127.0.0.1:15175/m/ledger/'+src],['set','viewport','390','844'],['wait','.model-alerts'],['click','.alert-title'],['select','select[aria-label="预警状态"]','ACKNOWLEDGED'],['wait','.model-alerts article'],['screenshot',str(OUT/'mobile-warning.png')])
 check('H5 warning panel fits 390px',not value('document.documentElement.scrollWidth>innerWidth+1'))
 b(['click','.model-alerts article>button:first-of-type'],['wait','.configured-entries a'],['screenshot',str(OUT/'mobile-source-entries.png')])
 check('H5 source entries do not overflow the page',not value('document.documentElement.scrollWidth>innerWidth+1'))
 b(['click','.configured-entries a:last-child'],['wait','input[aria-label="单位"]'])
 check('H5 source entry stays in page and carries mapped value',len(b(['tab','list'])[-1]['result']['tabs'])==1 and value("document.querySelector('input[aria-label=单位]').value")=='个')
 b(['open','http://127.0.0.1:5173/ledger/sc_stock'],['set','viewport','1366','900'],['wait','--fn',"document.querySelector('.source-states')?.innerText.includes('待来源接通')"],['click','.alert-title'],['wait','.alert-tools'],['wait','--fn',"document.querySelector('.model-alerts')?.innerText.includes('来源未接通')"],['screenshot',str(OUT/'formal-stock.png')])
 check('Formal inventory shows waiting source instead of false zero risk',value("document.querySelector('.model-alerts').innerText.includes('来源未接通')"))
 b(['eval',"document.addEventListener('click',e=>{if(e.target.closest('a[href^=\"/ledger/\"]')){window.__navStart=performance.now();window.__navFeedback=null;window.__navReady=null;let sawBusy=false;function tick(){const row=document.querySelector('.mw-rows'),pending=document.querySelector('.navigation-pending');if(pending&&!window.__navFeedback)window.__navFeedback=performance.now()-window.__navStart;if(!row||row.getAttribute('aria-busy')==='true')sawBusy=true;if(sawBusy&&row?.getAttribute('aria-busy')==='false'){window.__navReady=performance.now()-window.__navStart;return}if(performance.now()-window.__navStart<10000)requestAnimationFrame(tick)}requestAnimationFrame(tick)}},{capture:true});true"])
 # Menu groups are intentionally collapsed. Open only the group containing the target.
 for mid,group in [('sc_receipt','仓库作业'),('sc_issue','仓库作业'),('sc_stock','库存与预警')]:
  selector='a[href="/ledger/'+mid+'"]'
  if not value('!!document.querySelector('+json.dumps(selector)+')?.checkVisibility()'):b(['find','text',group,'click','--exact'])
  b(['click',selector],['wait','--fn',"window.__navReady!==null&&window.__navReady!==undefined"])
  timings.append(dict(model=mid,**json.loads(value('JSON.stringify({feedbackMs:window.__navFeedback,readyMs:window.__navReady})'))))
 check('Actual menu clicks finish with real server list data',all(t['readyMs']<2000 for t in timings))
 print(json.dumps(dict(timings=timings),ensure_ascii=False))
 errors=b(['errors'])[-1]['result'];check('Browser has no JavaScript errors',not errors.get('errors',[]))

if __name__=='__main__':
 try:main()
 except Exception:
  try:b(['screenshot',str(OUT/'browser-failure.png')]);print(value("document.querySelector('.ce')?.innerText||document.querySelector('.mw')?.innerText||''"))
  finally:raise
 finally:
  try:b(['close'])
  finally:
   try:
    fixture.cleanup()
    if a:
     for mid in reversed(menus):
      r=call(a,'GET','/api/admin/menus/'+mid)
      if r.status_code==200:req('DELETE','/admin/menus/'+mid+'?version='+str(r.json()['version']))
     if category:
      c=req('GET','/admin/engine-categories/models/'+category['id']);req('DELETE','/admin/engine-categories/models/'+category['id']+'?version='+str(c['version']))
   finally:(OUT/'browser-results.json').write_text(json.dumps(dict(fixture=fixture.id,checks=checks,timings=timings),ensure_ascii=False,indent=2),'utf-8')
