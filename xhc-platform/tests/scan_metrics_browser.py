"""Real API/browser scan, linkage and configurable statistic cards. Exact-ID cleanup in finally."""
import json,sys,uuid,time
from pathlib import Path
import qrcode
from smoke import ROOT,login,call,check,checks,credentials
from fixture_cleanup import FixtureCleanup
import flow_start_catalog_browser as browser
sys.path.insert(0,str(ROOT/'scripts'))
from application_config import field,ref,metric,view

OUT=ROOT/'docs/verification/scan-metrics';OUT.mkdir(parents=True,exist_ok=True)
tag='scan_'+uuid.uuid4().hex[:8];fixture=FixtureCleanup();session=None;category=None;menus=[]
browser.session=tag
value=browser.value
def b(*commands):
 expanded=[]
 for command in commands:
  if command[0]=='click':
   selector=json.dumps(command[1],ensure_ascii=False)
   expanded.extend([['eval',f"document.querySelector({selector})?.scrollIntoView({{block:'center'}});true"],['wait','--fn',f"(()=>{{const e=document.querySelector({selector});if(!e)return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}})()"]])
  expanded.append(command)
 return browser.b(*expanded)

def req(method,path,body=None,status=200):
 r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:raise AssertionError(method+' '+path+': '+str(r.status_code)+' '+r.text[:500])
 return r.json() if r.content else {}

def model(mid,schema):
 m=req('POST','/admin/models',dict(id=mid,name='扫码与卡片验收 '+mid,description='临时验收，结束后删除',categoryId=category['id'],schema=schema));fixture.register('models',mid)
 return req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))

def record(mid,data,version=1):
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=version,data=data,requestId=str(uuid.uuid4()),draft=False));fixture.register('records',r['id']);return r

def press_text(text):return b(['find','text',text,'click','--exact'])

def main():
 global session,category
 session=login('admin');category=req('POST','/admin/engine-categories/models',dict(name=tag,description='测试后删除',sortOrder=9999))
 master=tag+'_master';mid=tag+'_entry'
 model(master,dict(titleField='title',columns=2,fields=[field('title','物料名称',required=True),field('code','物料编码'),field('unit','单位')]))
 source=record(master,dict(title='电源芯片·临时验收',code='00123',unit='个'))
 schema=dict(titleField='title',columns=2,view=dict(columns=[dict(field='code',width=160),dict(field='quantity',width=160),dict(field='unit',width=160)],filters=[],sort='number',direction='DESC',detailLinks=[]),fields=[field('title','单据名称',required=True),field('code','标签编码',scan=dict(formats=['QR_CODE','CODE_128'],mode='JSON',key='code')),ref('material','物料',master),field('unit','单位'),field('quantity','数量','number'),field('status','办理状态','select',options=['待处理','已完成'])],workspace=dict(views=[view('main','业务台账',['code','material','quantity','status'])],relations=[],metrics=[metric('all','全部单据',icon='clipboard'),metric('open','待处理',filters={'status':'待处理'},icon='clock'),metric('closed','已完成',filters={'status':'已完成'},icon='clipboardCheck',tone='teal'),metric('qty','数量合计','quantity',icon='boxes')],appearance=dict(metricRows=2,mobileMetricRows=2,metricsVisible=True,icon='warehouse')),presentation=dict(columns=2,horizontalPadding=32,mobileHorizontalPadding=16,dataLinks=[dict(id='lookup',name='按编码匹配物料',trigger='code',source=dict(type='MODEL',modelId=master,version=1),matches=[dict(source='code',field='code')],conditions=[],match='ALL',mappings=[dict(source='$record',target='material'),dict(source='unit',target='unit')],empty='ERROR',multiple='ERROR')]))
 model(mid,schema)
 for data in [dict(title='第一单',code='00123',quantity=7,status='待处理'),dict(title='第二单',code='00123',quantity=5,status='已完成')]:record(mid,data)
 p=req('POST','/admin/menus',dict(name=tag,kind='TOP_MENU',pageKey=None,icon='warehouse',sortOrder=999,enabled=True,minLevel=0,description='临时验收'));menus.append(p['id'])
 child=req('POST','/admin/menus',dict(name='扫码与统计验收',kind='SIDE_MENU',parentId=p['id'],pageKey='model:'+mid,icon='warehouse',sortOrder=1,enabled=True,minLevel=0,description='临时验收'));menus.append(child['id'])
 for menu in menus:
  a=req('GET','/admin/access/resources/'+menu);req('PUT','/admin/access/resources/'+menu,dict(name=a['resource']['name'],enabled=True,minLevel=0,version=a['resource']['version'],rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]))
 stats=req('GET','/models/'+mid+'/workspaces/main/metrics')['items'];check('Metrics count all matching records and sums exact values',[m['value'] for m in stats]==[2,1,1,12])
 for size in [10,50,100,1000]:check('Real backend pagination '+str(size),req('GET','/models/'+mid+'/workspaces/main/records?pageSize='+str(size))['total']==2)
 linked=req('POST','/form-links/resolve',dict(modelId=mid,modelVersion=1,changed=['code'],data=dict(title='第三单',code='00123')))
 check('Lookup fills reference identity and unit',linked['patch']['material']['id']==source['id'] and linked['patch']['unit']=='个')
 req('POST','/form-links/resolve',dict(modelId=mid,modelVersion=1,changed=['code'],data=dict(title='第三单',code='missing')),400)
 check('Unknown barcode rejected without a false material',True)
 other=login('employee');denied=call(other,'GET','/api/models/'+mid+'/workspaces/main/metrics');check('Unauthorized employee cannot read statistic data',denied.status_code in [403,404])
 b(['open','http://127.0.0.1:15174/models?model='+mid],['set','viewport','1440','1000'],['wait','--fn',"!!document.querySelector('#username,.studio-tabs')"])
 if value("!!document.querySelector('#username')"):b(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'])
 b(['open','http://127.0.0.1:15174/models?model='+mid],['wait','.studio-tabs'])
 press_text('应用视图');b(['wait','.metric-settings'])
 check('Admin exposes metric rows, per-card configuration and preview',value("document.querySelector('.metric-settings').innerText.includes('电脑显示行数')&&document.querySelectorAll('.metric-preview-row>div').length===4"))
 # Modify through visible controls, then verify the persisted configuration and published release.
 b(['fill','.metric-layout .el-form-item:nth-child(2) input','1'],['press','Tab'])
 b(['eval',"document.querySelector('.studio-tabs').scrollIntoView({block:'center'});true"])
 press_text('台账列表');b(['wait','.list-link-settings'],['click','.list-link-settings .el-select'],['wait','--fn',"(()=>{const e=document.querySelector('[data-detail-link-choice=code]');if(!e)return false;const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))})()"],['click','[data-detail-link-choice=code]'],['wait','--fn',"document.querySelector('.list-link-settings .el-select').innerText.includes('标签编码')"],['press','Escape'])
 before=req('GET','/admin/models/'+mid)['version']
 b(['eval',"document.querySelector('.studio-tools [data-audit=save]').scrollIntoView({block:'center'});true"],['click','.studio-tools [data-audit="save"]'])
 for attempt in range(30):
  if req('GET','/admin/models/'+mid)['version']>before:break
  time.sleep(.1)
 else:
  print(b(['errors']))
  b(['screenshot',str(OUT/'save-failure.png')])
  raise AssertionError('No save committed: '+str(value("document.querySelector('.studio')?.innerText")))
 print('Saved detail links:',req('GET','/admin/models/'+mid)['schema']['view']['detailLinks'])
 check('Admin configures detail links through visible controls',req('GET','/admin/models/'+mid)['schema']['view']['detailLinks']==['code'])
 check('Admin saves row count through real API',req('GET','/admin/models/'+mid)['schema']['workspace']['appearance']['metricRows']==1)
 b(['click','.studio-tools button.el-button--primary'],['wait','.el-message-box'])
 b(['click','.el-message-box__btns button:last-child'],['wait','--fn',"document.body.innerText.includes('V2')"])
 b(['screenshot',str(OUT/'admin-list-links.png')]);press_text('应用视图');b(['eval',"document.querySelector('.metric-settings').scrollIntoView({block:'start'});true"],['screenshot',str(OUT/'admin-metrics.png')])
 b(['open','http://127.0.0.1:5173/ledger/'+mid],['wait','.mw-metrics article'])
 for width in [1920,1366,768]:
  b(['set','viewport',str(width),'900'],['wait','--fn',"document.querySelector('.mw-metrics').getBoundingClientRect().width>0"])
  measured=value("JSON.stringify({columns:getComputedStyle(document.querySelector('.mw-metrics')).gridTemplateColumns.split(' ').length,overflow:document.documentElement.scrollWidth>innerWidth,widths:[...document.querySelectorAll('.mw-metrics article')].map(x=>x.getBoundingClientRect().width)})")
  m=json.loads(measured);check('Responsive metric grid at '+str(width),not m['overflow'] and max(m['widths'])-min(m['widths'])<2)
 b(['set','viewport','1366','900'],['screenshot',str(OUT/'desktop-cards.png')])
 b(['eval',"document.querySelector('[data-detail-field=code]').scrollIntoView({block:'center'});true"],['click','[data-detail-field=code]'],['wait','.mw-detail'])
 check('Configured desktop field opens this record detail',value("document.querySelector('.mw-detail h1').innerText")=='第二单')
 check('Read-only detail does not offer scanning',not value("!!document.querySelector('button[aria-label=扫码录入标签编码]')"))
 b(['click','.mw-back'],['wait','.mw-rows'])
 b(['open','http://127.0.0.1:15175/m/ledger/'+mid],['set','viewport','390','844'],['wait','.mw-metrics article'])
 check('Mobile metric grid avoids page overflow',not value('document.documentElement.scrollWidth>innerWidth'))
 b(['screenshot',str(OUT/'mobile-cards.png')],['eval',"document.querySelector('[data-detail-field=code]').scrollIntoView({block:'center'});true"],['click','[data-detail-field=code]'],['wait','.mw-detail'])
 check('Configured mobile field opens this record detail',value("document.querySelector('.mw-detail h1').innerText")=='第二单')
 b(['click','.mw-back'],['wait','.mw-rows'])
 b(['open','http://127.0.0.1:15175/m/ledger/'+mid+'?record=new'],['wait','button[aria-label="扫码录入标签编码"]'],['click','button[aria-label="扫码录入标签编码"]'],['wait','dialog.scan-dialog'])
 qr=OUT/(tag+'.png');qrcode.make('{"code":"00123"}').save(qr)
 try:
  b(['wait','--fn',"!document.querySelector('input[aria-label=选择二维码或条码照片]')?.disabled"],['upload','input[aria-label="选择二维码或条码照片"]',str(qr)])
  try:b(['wait','.scan-result strong'])
  except Exception:
   print('Scanner error:',value("document.querySelector('dialog.scan-dialog').innerText"));print(b(['errors']));b(['screenshot',str(OUT/'scanner-failure.png')]);raise
 finally:qr.unlink(missing_ok=True)
 check('Real QR photo decoded with configured JSON extraction',value("document.querySelector('.scan-result strong').textContent")=='00123')
 b(['screenshot',str(OUT/'mobile-scanner.png')]);press_text('确认填入')
 b(['wait','--fn',"document.querySelector('input[aria-label=单位]')?.value==='个'"])
 check('Scan fills text and triggers real server reference lookup',value("document.querySelector('input[aria-label=标签编码]').value")=='00123' and value("document.body.innerText.includes('电源芯片·临时验收')"))
 b(['click','.mw-back'],['wait','.van-dialog'],['click','.van-dialog__confirm'],['wait','.mw-metrics'])
 # Change the ONE field policy; ordinary list, workspace, detail, export and summary must all honor it immediately.
 policy=req('POST','/admin/model-security/'+mid+'/fields',dict(field='quantity'))
 def grants(resource,rules):
  current=req('GET','/admin/access/resources/'+resource)
  req('PUT','/admin/access/resources/'+resource,{**current['resource'],'rules':rules})
 grants(policy['write_resource'],[])
 row=req('GET','/models/'+mid+'/records')['items'][0]
 detail=req('GET','/models/'+mid+'/records/'+row['id'])
 check('One policy makes the detail field read-only',next(f for f in detail['schema']['fields'] if f['key']=='quantity')['readOnly'])
 req('PUT','/models/'+mid+'/records/'+row['id'],dict(version=row['version'],data={**detail['data'],'quantity':999},draft=False),403)
 check('Read-only field cannot be changed through API',True)
 grants(policy['read_resource'],[])
 listing=req('GET','/models/'+mid+'/records');workspace=req('GET','/models/'+mid+'/workspaces/main/records');detail=req('GET','/models/'+mid+'/records/'+row['id'])
 check('Same live field policy hides ordinary and workspace list data',all('quantity' not in r['data'] for page in [listing,workspace] for r in page['items']) and not any(f['key']=='quantity' for f in workspace['columns']))
 check('Same live field policy hides detail data and schema','quantity' not in detail['data'] and not any(f['key']=='quantity' for f in detail['schema']['fields']))
 check('Metric cannot aggregate a hidden field',req('GET','/models/'+mid+'/workspaces/main/metrics')['items'][3]['status']=='RESTRICTED')
 exported=call(session,'GET','/api/models/'+mid+'/export')
 check('Export cannot reveal hidden quantity field',exported.status_code==200 and '数量' not in exported.text)
 # Verification does not submit a real stock movement; all source records are isolated fixtures.
 b(['open','http://127.0.0.1:5173/ledger/sc_receipt'],['set','viewport','1366','900'],['wait','.mw-metrics article'],['screenshot',str(OUT/'receipt-workspace.png')])
 directory=json.loads((ROOT/'.local/application-directory-receipt.json').read_text('utf-8'))
 b(['open','http://127.0.0.1:5173/portals/'+directory['portal']],['wait','.pdirectory-person'],['screenshot',str(OUT/'work-directory.png')])
 check('Mounted configurable directory shows authorized work contacts',not value("document.querySelector('.pdirectory-table').innerText.includes('工资')"))

if __name__=='__main__':
 try:main()
 finally:
  try:b(['close'])
  finally:
   try:
    fixture.cleanup()
    if session:
     for mid in reversed(menus):
      r=call(session,'GET','/api/admin/menus/'+mid)
      if r.status_code==200:req('DELETE','/admin/menus/'+mid+'?version='+str(r.json()['version']))
     if category:
      c=req('GET','/admin/engine-categories/models/'+category['id']);req('DELETE','/admin/engine-categories/models/'+category['id']+'?version='+str(c['version']))
   finally:(OUT/'results.json').write_text(json.dumps(dict(checks=checks,fixtureId=fixture.id),ensure_ascii=False,indent=2),'utf-8')
