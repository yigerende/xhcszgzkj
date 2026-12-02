"""Real mobile business screens, backend schema publication and exact-ID cleanup."""
import json, os, subprocess, tempfile, time, uuid, sys
from pathlib import Path
import qrcode
from smoke import ROOT, login, call, credentials, check, checks
from fixture_cleanup import FixtureCleanup
sys.path.insert(0,str(ROOT/'scripts'))
from application_config import field, view, metric

OUT=ROOT/'docs/verification/mobile-business';OUT.mkdir(parents=True,exist_ok=True)
EXE=Path(os.environ['APPDATA'])/'npm/node_modules/agent-browser/bin/agent-browser-win32-x64.exe'
session='mobile_business_acceptance';tag='mobile_'+uuid.uuid4().hex[:8]
fixture=FixtureCleanup();a=None;categories=[];menus=[];timings=[];mid=tag;fid=tag+'_flow'

def b(*commands):
 # Never echo command arguments: login inputs can contain credentials.
 expanded=[]
 for command in commands:
  if command[0]=='click' and not command[1].startswith('@'):
   selector=json.dumps(command[1],ensure_ascii=False)
   expanded.extend([['eval',f"document.querySelector({selector})?.scrollIntoView({{block:'center'}});true"],['wait','--fn',f"(()=>{{const e=document.querySelector({selector});if(!e)return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}})()"]])
  expanded.append(command)
 commands=expanded
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  p=subprocess.run([str(EXE),'--session',session,'batch','--bail','--json'],input=json.dumps(commands,ensure_ascii=False).encode(),stdout=out,stderr=err,timeout=45)
  if p.returncode:raise AssertionError('Browser command failed: '+','.join(c[0] for c in commands))
  out.seek(0);result=json.loads(out.read().decode())
 if any(x.get('success') is False for x in result):raise AssertionError('Browser action failed: '+','.join(c[0] for c in commands))
 return result
def val(js):return b(['eval',js])[-1]['result']['result']
def click(text):
 js="[...document.querySelectorAll('button,label,a')].find(e=>e.textContent.trim()==="+json.dumps(text,ensure_ascii=False)+")?.scrollIntoView({block:'center'});true"
 b(['eval',js]);return b(['find','text',text,'click','--exact'])
def shot(name):b(['screenshot',str(OUT/name)])
def wait(js):b(['wait','--fn',js])
def req(method,path,body=None,status=200):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:raise AssertionError(f'{method} {path}: {r.status_code} {r.text[:350]}')
 return r.json() if r.content else {}
def record(data):
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=2,requestId=str(uuid.uuid4()),data=data));fixture.register('records',r['id']);return r
def enter(url,selector):
 b(['open',url],['wait','--fn',"!!document.querySelector('#username,.m-login,input[aria-label=账号],"+selector+"')"])
 if val("!!document.querySelector('input[type=password]')"):
  if val("!!document.querySelector('#username')"):
   b(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'])
  else:
   b(['fill','.m-login input[type=text]','admin'],['fill','.m-login input[type=password]',credentials['admin']],['click','.m-login button[type=submit]'])
  b(['wait',selector])
 b(['wait',selector])
def setup():
 global a
 a=login('admin')
 for kind in ['models','flows']:
  categories.append((kind,req('POST','/admin/engine-categories/'+kind,dict(name=tag,description='手机业务临时验收',sortOrder=9999))))
 schema=dict(titleField='title',columns=2,fields=[field('title','单据名称',required=True),field('status','业务状态','select',options=['待处理','已完成']),field('owner','负责人','person'),field('quantity','数量','number'),field('due','预计完成','date'),field('code','条码',scan=dict(formats=['QR_CODE'],mode='TEXT')),field('files','附件','attachment'),field('place','地点','location')],view=dict(columns=[dict(field=k,width=160) for k in ['title','status','owner','quantity','due']],filters=['status'],sort='number',direction='DESC',detailLinks=['title']),presentation=dict(columns=2,horizontalPadding=32,mobileHorizontalPadding=16),workspace=dict(statusField='status',views=[view('main','业务单据',['title','status','owner','quantity','due'])],relations=[],metrics=[metric('all','全部单据')],appearance=dict(icon='clipboard',metricRows=1,mobileMetricRows=1)))
 model=req('POST','/admin/models',dict(id=mid,name='手机业务验收',description='仅隔离测试',categoryId=categories[0][1]['id'],schema=schema));fixture.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
 model=req('GET','/admin/models/'+mid);schema=model['schema']
 for invalid in [{'fields':['missing']},{'fields':['quantity','quantity']},{'fields':['title']*7},{'statusField':'quantity'},{'showActions':'yes'},{'execute':'bad'}]:
  candidate=json.loads(json.dumps(schema));candidate['view']['mobile']=invalid
  req('PUT','/admin/models/'+mid,dict(name=model['name'],description=model['description'],version=model['version'],schema=candidate),400)
 check('Backend rejects invalid card fields, types, duplicates and unknown properties',req('GET','/admin/models/'+mid)['version']==model['version'])
 for parent in [None,0]:
  menu=req('POST','/admin/menus',dict(name=tag if parent is None else '手机业务验收',kind='TOP_MENU' if parent is None else 'SIDE_MENU',parentId=None if parent is None else menus[parent],pageKey=None if parent is None else 'model:'+mid,icon='clipboard',sortOrder=999,enabled=True,minLevel=0,description='验收后删除'));menus.append(menu['id'])
  resource=req('GET','/admin/access/resources/'+menu['id'])['resource']
  req('PUT','/admin/access/resources/'+menu['id'],dict(name=resource['name'],enabled=True,minLevel=0,version=resource['version'],rules=[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]))
 b(['set','viewport','1440','1000']);enter('http://127.0.0.1:15174/models?model='+mid,'.studio-tabs')
 click('台账列表');b(['wait','.mobile-list-settings']);click('自定义手机列表')
 b(['click','.mls-order:nth-child(2) button:last-child'])
 # Toggle an actual persisted configuration switch, while keeping card actions enabled.
 b(['find','text','单据编号','click','--exact'])
 shot('admin-mobile-cards.png')
 b(['click','.studio-tools [data-audit=save]'])
 for _ in range(40):
  if req('GET','/admin/models/'+mid)['version']>model['version']:break
  time.sleep(.1)
 else:raise AssertionError('Admin did not save card configuration')
 saved=req('GET','/admin/models/'+mid)
 check('Visible admin controls save ordered mobile fields and display switches',saved['schema']['view']['mobile']['showNumber'] is False and saved['schema']['view']['mobile']['fields'][0]=='owner')
 check('Mobile configuration preserves desktop columns and form layout',saved['schema']['view']['columns']==schema['view']['columns'] and saved['schema']['presentation']==schema['presentation'])
 b(['click','.studio-tools button.el-button--primary'],['wait','.el-message-box'],['click','.el-message-box__btns button:last-child'])
 for _ in range(40):
  if req('GET','/models/'+mid)['version']==2:break
  time.sleep(.1)
 else:raise AssertionError('UI publish failed')
 for i in range(13):record(dict(title=f'{tag} 单据 {i:02}',status='待处理',owner={'id':'admin','label':'管理员'},quantity=i,due='2026-11-30'))
 for size in [10,50,100,1000]:
  page=req('GET',f'/models/{mid}/workspaces/main/records?pageSize={size}')
  check('Backend paginates at '+str(size),page['pageSize']==size and len(page['items'])==min(13,size) and page['total']==13)
 page=req('GET',f'/models/{mid}/workspaces/main/records?page=2&pageSize=10')
 check('Second page contains remaining three records',len(page['items'])==3)
 definition=dict(modelId=mid,modelVersion=2,nodes=[dict(id='nreview',name='主管审批',approver=dict(type='USER',id='admin',includeDescendants=False),approverPolicy=dict(self='ALLOW'),fields={f['key']:'READ' for f in schema['fields']},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 flow=req('POST','/admin/flow-designs',dict(id=fid,name='手机审批验收 '+tag,categoryId=categories[1][1]['id'],definition=definition));fixture.register('flows',fid)
 req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))

def lists_and_form():
 b(['set','viewport','390','844']);enter('http://127.0.0.1:15175/m/ledger/'+mid,'.mobile-record-card')
 for width in [360,390,414]:
  b(['set','viewport',str(width),'844'])
  check('Mobile cards fit '+str(width),not val('document.documentElement.scrollWidth>innerWidth'))
  shot('mobile-list-'+str(width)+'.png')
 b(['set','viewport','390','844'],['fill','input[aria-label=搜索记录]',tag],['click','.mw-search button'],['wait','.mobile-record-card'],['click','.mobile-filter-toggle'],['select','.record-filters select','待处理'],['click','.record-filters button[type=submit]'],['wait','.mobile-record-card'],['click','button[aria-label=下一页]'])
 wait("document.querySelectorAll('.mobile-record-card').length===3")
 b(['scroll','down','450'])
 scroll=val('scrollY');first=val("document.querySelector('.mobile-record-card').dataset.recordId")
 start=time.monotonic();b(['click','.mobile-record-card h3 button'],['wait','.mw-detail .model-input-grid'])
 timings.append(dict(action='card-to-detail',seconds=round(time.monotonic()-start,3)))
 check('Detail uses full page and same two-column form',val("getComputedStyle(document.querySelector('.model-input-grid')).gridTemplateColumns.split(' ').length") ==2 and not val("!!document.querySelector('.m-tabbar')"))
 click('编辑记录');b(['fill','input[aria-label=单据名称]','未保存内容'],['click','.mw-back'],['wait','.van-dialog'])
 b(['click','.van-dialog__cancel'])
 check('Cancel leave keeps unsaved edit',val("document.querySelector('input[aria-label=单据名称]').value")=='未保存内容')
 b(['click','.mw-back'],['wait','.van-dialog'],['click','.van-dialog__confirm'],['wait','.mobile-record-card'])
 wait("document.querySelectorAll('.mobile-record-card').length===3")
 check('Back restores page, search and filter',val("document.querySelector('input[aria-label=搜索记录]').value")==tag and val("document.querySelector('.record-filters select').value")=='待处理' and val("document.querySelector('.page-bar').innerText.includes('2 / 2')"))
 check('Back restores scroll position',abs(val('scrollY')-scroll)<100)
 # New record remains at its saved identity, including browser refresh.
 b(['click','.mlh-create']);b(['wait','input[aria-label=单据名称]'],['fill','input[aria-label=单据名称]',tag+' 新增保存'],['fill','input[aria-label=预计完成]','2026-11-30'],['click','button[aria-label=选择负责人]'],['wait','.picker-cards button'])
 check('Mobile chooser does not automatically summon keyboard',val('document.activeElement.tagName')!='INPUT')
 b(['fill','input[aria-label=浏览框搜索]','admin'],['click','.picker-search button'],['wait','.picker-cards button'],['click','.picker-cards button:first-child'])
 check('Chooser displays cancellable selected chip',val("!!document.querySelector('.picker-chosen button')"))
 b(['click','.picker-primary'],['click','button[aria-label=扫码录入条码]'],['wait','dialog.scan-dialog'])
 qr=OUT/'temporary-qr.png';qrcode.make('PD20W-ACCEPTANCE').save(qr)
 try:b(['wait','--fn',"!document.querySelector('input[aria-label=选择二维码或条码照片]')?.disabled"],['upload','input[aria-label=选择二维码或条码照片]',str(qr)],['wait','.scan-result strong']);click('确认填入')
 finally:qr.unlink(missing_ok=True)
 check('Photo QR scan fills configured field',val("document.querySelector('input[aria-label=条码]').value")=='PD20W-ACCEPTANCE')
 check('Location field offers existing positioning control',val("!!document.querySelector('button[aria-label=获取地点]')"))
 # Delay only this upload response to exercise save/upload sequencing against the real server.
 b(['eval',"window.__originalFetch=window.fetch;window.fetch=async(...args)=>{const r=await window.__originalFetch(...args);if(String(args[0]).endsWith('/api/files')&&args[1]?.method==='POST'){await new Promise(done=>setTimeout(done,2500));window.__uploaded=true}return r};true"])
 attachment=OUT/'temporary-upload.txt';attachment.write_text('Isolated attachment acceptance','utf-8')
 try:
  b(['upload','input[aria-label=上传附件]',str(attachment)])
  click('保存记录')
  wait("!location.search.includes('record=new')&&!!document.querySelector('.mw-detail .model-input-grid')")
 finally:attachment.unlink(missing_ok=True)
 saved=val("new URLSearchParams(location.search).get('record')");fixture.register('records',saved)
 data=req('GET','/models/'+mid+'/records/'+saved)
 check('Save waits for upload and persists the actual attachment',len(data['data']['files'])==1 and data['data']['code']=='PD20W-ACCEPTANCE' and data['data']['owner']['id']=='admin')
 shot('mobile-record-detail.png')
 b(['click','.mw-back'],['wait','.mobile-record-card'])
 check('Saved record returns to filtered source list',val("document.querySelector('input[aria-label=搜索记录]').value")==tag)
 b(['open','http://127.0.0.1:15175/m/ledger/'+mid+'?record='+saved],['wait','.mw-detail .model-input-grid'],['reload'],['wait','.mw-detail .model-input-grid'])
 check('Saved record survives refresh without reopening a blank new form',val('location.search').endswith(saved))
 # Field policy is shared by card presentation, list, details and export.
 policy=req('POST','/admin/model-security/'+mid+'/fields',dict(field='quantity'))
 resource=req('GET','/admin/access/resources/'+policy['read_resource'])['resource']
 req('PUT','/admin/access/resources/'+policy['read_resource'],{**resource,'rules':[]})
 listing=req('GET','/models/'+mid+'/workspaces/main/records');definition=req('GET','/models/'+mid+'/workspaces/main');detail=req('GET','/models/'+mid+'/records/'+first)
 check('Live field grants remove card configuration and list/detail values','quantity' not in definition['schema']['view']['mobile']['fields'] and all('quantity' not in r['data'] for r in listing['items']) and 'quantity' not in detail['data'])
 check('Hidden card field cannot leak in export','数量' not in call(a,'GET','/api/models/'+mid+'/export').text)
 b(['open','http://127.0.0.1:5173/ledger/'+mid],['set','viewport','1440','1000'],['wait','.mw-rows'])
 check('Desktop remains a table',val("!!document.querySelector('.mw-rows table,table.mw-rows')") and not val("!!document.querySelector('.mobile-record-card')"))
 shot('desktop-list.png')

def workflow():
 b(['set','viewport','390','844'],['open','http://127.0.0.1:15175/m/requests/new?flow='+fid],['wait','.start-sheet'])
 check('Application hides rejected directory/foundation controls',not val("[...document.querySelectorAll('button')].some(x=>['业务审批','基础事项','返回流程目录'].includes(x.textContent.trim()))"))
 b(['fill','input[aria-label=单据名称]',tag+' 手机申请'])
 shot('mobile-flow-application.png')
 b(['click','.flow-start button[type=submit]'],['wait','.van-dialog'],['click','.van-dialog__confirm'])
 wait("location.search.includes('run=')&&!!document.querySelector('.route-preview')")
 run=val("new URLSearchParams(location.search).get('run')");fixture.register('runs',run)
 b(['click','.mobile-detail-tabs button:first-child']);wait("document.querySelector('.route-preview').innerText.includes('主管审批')")
 check('Application opens actual approval route and assignee',val("document.querySelector('.route-preview').innerText.includes('主管审批')"))
 b(['open','http://127.0.0.1:15175/m/requests/tasks'],['wait','.flow-search'],['fill','.flow-search',tag],['wait','.flow-run-row'],['click','.flow-run-row'],['wait','.flow-document'])
 check('Pending detail has route/content/signature navigation',val("document.querySelector('.mobile-detail-tabs').innerText.includes('签字记录')"))
 shot('mobile-flow-approval.png')
 b(['fill','textarea[aria-label=签字意见]','手机验收通过'],['click','.flow-modal footer .primary-button'],['wait','.van-dialog'],['click','.van-dialog__confirm'])
 wait("document.body.innerText.includes('本次操作已处理')")
 check('Phone approval commits to backend',req('GET','/flows/runs/'+run)['status']=='APPROVED')
 b(['open','http://127.0.0.1:15175/m/requests/handled'],['wait','.flow-search'],['fill','.flow-search',tag],['wait','.flow-run-row'],['click','.flow-run-row'],['wait','.flow-document'])
 check('Handled detail retains opinion and route',val("document.querySelector('.approval-timeline').innerText.includes('手机验收通过')"))
 # Generate enough isolated approval notifications to exercise return to page two.
 option=next(x for x in req('GET',f'/flows/catalog?modelId={mid}&modelVersion=2') if x['id']==fid)
 source=req('GET',f'/models/{mid}/records?pageSize=50')['items']
 for row in [r for r in source if r['approval_status']=='DRAFT'][:11]:
  created=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=option['version'],workflowRevision=option['revision'],recordId=row['id'],recordVersion=row['version'],requestId=str(uuid.uuid4())));fixture.register('runs',created['id'])
  detail=req('GET','/flows/runs/'+created['id'])
  req('POST','/flows/runs/'+created['id']+'/decision',dict(version=detail['version'],recordVersion=detail['recordVersion'],taskId=detail['taskId'],decision='APPROVE',comment='分页验收',patch={}))
 notification=next(r for r in req('GET','/messages?category=APPROVED&page=2&pageSize=10')['items'] if r['target_id']==run)
 b(['open','http://127.0.0.1:15175/m/messages'],['wait','.message-center article'],['select','select[aria-label=消息分类]','APPROVED'])
 wait("!document.querySelector('.message-center .empty')&&document.querySelectorAll('.message-center article').length===10")
 b(['click','button[aria-label=下一页]'])
 selector='article[data-message-id="'+str(notification['id'])+'"] button'
 b(['wait',selector],['click',selector],['wait','.flow-document'])
 check('Message opens one mobile base prefix',val('location.pathname').startswith('/m/requests') and not val('location.pathname').startswith('/m/m/'))
 b(['click','button[aria-label=关闭审批详情]'],['wait','.message-center article'])
 check('Return from message restores category and second page',val("document.querySelector('select[aria-label=消息分类]').value")=='APPROVED' and val("document.querySelector('.message-center>.page-bar').innerText.includes('2 /')"))
 shot('mobile-messages.png')
 b(['open','http://127.0.0.1:15175/m/records?model='+mid],['wait','.mobile-record-card'],['click','.mobile-record-card h3 button'],['wait','.mw-detail .model-input-grid'],['click','.mw-back'],['wait','.mobile-record-card'])
 check('Generic model catalogue opens full detail and returns to chosen model',val('location.search')=='?model='+mid)

if __name__=='__main__':
 try:setup();lists_and_form();workflow()
 except Exception as e:
  print(type(e).__name__+': '+str(e),flush=True)
  try:shot('failure.png');(OUT/'failure-snapshot.json').write_text(json.dumps(b(['snapshot','-i']),ensure_ascii=False,indent=2),'utf-8')
  except Exception:pass
  raise
 finally:
  try:b(['close'])
  finally:
   try:
    fixture.cleanup()
    if a:
     for menu in reversed(menus):
      response=call(a,'GET','/api/admin/menus/'+menu)
      if response.status_code==200:req('DELETE','/admin/menus/'+menu+'?version='+str(response.json()['version']))
      else:assert response.status_code==404
     for kind,c in reversed(categories):
      current=req('GET','/admin/engine-categories/'+kind+'/'+c['id']);req('DELETE','/admin/engine-categories/'+kind+'/'+c['id']+'?version='+str(current['version']))
   finally:(OUT/'browser-results.json').write_text(json.dumps(dict(fixtureId=fixture.id,checks=checks,timings=timings),ensure_ascii=False,indent=2),'utf-8')
