from pathlib import Path
import sys,json,time,base64,re
import websocket
sys.stdout.reconfigure(encoding='utf-8')
OUT=Path(__file__).parent
BASE=OUT.parent
ws=websocket.create_connection(sys.argv[1],suppress_origin=True,timeout=20)
seq=0;session=None;checks=[]
def call(method,params=None,target=True):
 global seq
 seq+=1;m={'id':seq,'method':method,'params':params or {}}
 if session and target:m['sessionId']=session
 ws.send(json.dumps(m))
 while True:
  r=json.loads(ws.recv())
  if r.get('id')==seq:
   if 'error' in r:raise RuntimeError(r['error'])
   return r.get('result',{})
page=next(p for p in call('Target.getTargets',target=False)['targetInfos'] if p['type']=='page' and p['url'].startswith('file:'))
session=call('Target.attachToTarget',{'targetId':page['targetId'],'flatten':True},target=False)['sessionId']
def js(code):
 r=call('Runtime.evaluate',{'expression':code,'returnByValue':True,'awaitPromise':True})
 if 'exceptionDetails' in r:raise RuntimeError(r['exceptionDetails'])
 return r.get('result',{}).get('value')
def check(name,code):
 passed=bool(js(code));checks.append({'name':name,'passed':passed})
 if not passed:raise AssertionError(name)
def open_page(mode,route='dashboard',persona='sales'):
 name='芯华超-企业协同平台-'+('后台管理' if mode=='admin' else '产品原型')+'.html'
 call('Page.navigate',{'url':(BASE/name).as_uri()+'?persona='+persona+'#'+route});time.sleep(.25)
 js('window.__errors=window.__errors||[];')
def route(name):js('(async()=>{location.hash='+json.dumps(name)+';await new Promise(r=>setTimeout(r,70));})()')
def click(selector):js('document.querySelector('+json.dumps(selector)+').click()')
def viewport(w,h):call('Emulation.setDeviceMetricsOverride',{'width':w,'height':h,'deviceScaleFactor':1,'mobile':False});time.sleep(.05)
def screenshot(name):
 js('document.querySelector("#toast-region").replaceChildren()');time.sleep(.15)
 result=call('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False})
 (OUT/name).write_bytes(base64.b64decode(result['data']))
call('Page.enable')
call('Page.addScriptToEvaluateOnNewDocument',{'source':'window.__errors=[];window.addEventListener("error",e=>__errors.push(e.message));window.addEventListener("unhandledrejection",e=>__errors.push(String(e.reason)));'})
stored=js("localStorage.getItem('xhc-enterprise-experience-v2')")
try:
 viewport(1600,1050);open_page('portal')
 check('employee header has no administration menu',"!document.querySelector('.ep-top-nav').innerText.match(/组织|权限|建模|配置/)")
 check('employee portal default sales identity',"document.querySelector('h1').innerText.includes('陈嘉宁')")
 screenshot('enterprise-portal-desktop.png')
 for identity,name,first in [('executive','林知远','insight'),('research','周予安','projects'),('employee','江晓','work')]:
  js(f"{{const s=document.querySelector('#ep-persona');s.value='{identity}';s.dispatchEvent(new Event('change',{{bubbles:true}}));}}")
  check(identity+' has a distinct portal',f"document.querySelector('h1').innerText.includes('{name}') && document.querySelector('.ep-widget').dataset.widget==='{first}'")
  screenshot('enterprise-portal-'+identity+'.png')
 open_page('portal','dashboard','sales')
 for name in ['workflows','applications','knowledge','assistant','crm','projects','analytics']:
  route(name);check('front route '+name,"document.querySelector('#content').innerText.length>80 && window.__errors.length===0")
  if name=='workflows':screenshot('enterprise-workflows-desktop.png')
 open_page('admin','portals');check('independent administration shell',"document.body.dataset.surface==='admin' && document.querySelector('#navigation').innerText.includes('门户配置')")
 screenshot('enterprise-admin-portals-desktop.png')
 click('[data-action="ep-preview"]');check('portal preview is shown',"!document.querySelector('#overlay').hidden && !!document.querySelector('.ep-preview-frame')")
 click('[data-action="close"]');click('[data-action="ep-publish"]')
 check('regular dialog width restored after preview',"!document.querySelector('#overlay-panel').classList.contains('ep-wide-preview')")
 click('[data-action="close"]')
 js("document.querySelector('#ep-portal-name').value='销售协同门户 · 样式测试';document.querySelector('#ep-portal-name').dispatchEvent(new Event('change',{bubbles:true}));")
 check('draft does not overwrite published portal',"JSON.parse(localStorage.getItem('xhc-enterprise-experience-v2')).templates.sales.name!=='销售协同门户 · 样式测试'")
 click('[data-action="ep-publish"]');click('[data-action="ep-publish-confirm"]')
 open_page('portal');check('published configuration visible across separate HTML entries',"document.querySelector('.ep-context-tag').textContent==='销售协同门户 · 样式测试'")
 js("{const s=document.querySelector('#ep-persona');s.value='research';s.dispatchEvent(new Event('change',{bubbles:true}));}")
 check('other employee template unaffected',"!document.querySelector('.ep-context-tag').textContent.includes('样式测试')")
 if stored is None:js("localStorage.removeItem('xhc-enterprise-experience-v2')")
 else:js("localStorage.setItem('xhc-enterprise-experience-v2',"+json.dumps(stored)+")")
 open_page('admin','dashboard');screenshot('enterprise-admin-overview.png')
 for name in ['organization','permissions','flow-list','designer','model-list','modeler','navigation','integration','auditpage','settings']:
  route(name);check('admin route '+name,"document.querySelector('#content').innerText.length>60 && window.__errors.length===0")
  if name in ['organization','permissions','flow-list','modeler']:screenshot('enterprise-admin-'+name+'.png')
 for mode,route_name in [('portal','dashboard'),('portal','workflows'),('admin','portals'),('admin','organization')]:
  open_page(mode,route_name)
  for width in [1440,900,390]:
   viewport(width,960 if width>500 else 844)
   check(mode+' '+route_name+' viewport '+str(width),'document.documentElement.scrollWidth<=innerWidth+1 && window.__errors.length===0')
   if width==390:screenshot('enterprise-'+mode+'-'+route_name+'-mobile.png')
 viewport(1600,1050);open_page('portal');screenshot('enterprise-portal-desktop.png')
 for name in ['芯华超-企业协同平台-产品原型.html','芯华超-企业协同平台-后台管理.html']:
  html=(BASE/name).read_text(encoding='utf-8')
  (OUT/('enterprise-admin-script.js' if '后台管理' in name else 'enterprise-portal-script.js')).write_text(re.search(r'<script>([\s\S]*?)</script>',html).group(1),encoding='utf-8')
 print(json.dumps({'checks':len(checks),'passed':sum(c['passed'] for c in checks)},ensure_ascii=False))
finally:
 if stored is None:js("localStorage.removeItem('xhc-enterprise-experience-v2')")
 else:js("localStorage.setItem('xhc-enterprise-experience-v2',"+json.dumps(stored)+")")
 (OUT/'enterprise-style-check-results.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
 ws.close()
