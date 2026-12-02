"""Check transient portal rendering with delayed responses, on PC and H5.

Read-only against existing published portals. Network delay/failure injection is
restricted to this isolated browser session; no configuration or data is changed.
"""
import json
import uuid
import flow_start_catalog_browser as browser
from smoke import ROOT, credentials

OUT = ROOT / 'docs/verification/portal-transition'
browser.session = 'portal_transition_' + uuid.uuid4().hex[:8]
b, value = browser.b, browser.value
report = []

PROBE = r"""(() => {
 const nativeFetch = window.fetch.bind(window);
 const p = window.__portalProbe = {frames:[],requests:0,delay:650,fail:false,active:false};
 window.fetch = async (...args) => {
  const url=String(args[0] instanceof Request ? args[0].url : args[0]);
  if(!url.includes('/api/portal/layout'))return nativeFetch(...args);
  p.requests++;
  const response=await nativeFetch(...args);
  await new Promise(resolve=>setTimeout(resolve,p.delay));
  return p.fail ? new Response(JSON.stringify({message:'切换验收：模拟请求失败'}),{status:503,headers:{'Content-Type':'application/json'}}) : response;
 };
 p.start=()=>{p.frames=[];p.requests=0;p.active=true;p.header=document.querySelector('.workplace-welcome,.pocket-heading')};
 const frame=()=>{
  if(p.active){
   const header=document.querySelector('.workplace-welcome,.pocket-heading');
   p.frames.push({legacy:!!document.querySelector('.ep-welcome-banner,.m-hero,.ed-heading'),header:!!header,sameHeader:header===p.header,busy:document.querySelector('.ep-portal-page,.pd-mobile')?.getAttribute('aria-busy')==='true',widgets:!!document.querySelector('.pd-grid'),placeholder:!!document.querySelector('.pd-header-placeholder')});
  }
  p.raf=requestAnimationFrame(frame);
 };
 p.raf=requestAnimationFrame(frame);
 return true;
})()"""


def ready():
 b(['wait','--fn',"!!document.querySelector('.workplace-welcome,.pocket-heading')&&document.querySelector('.ep-portal-page,.pd-mobile')?.getAttribute('aria-busy')==='false'"],
   ['wait','.portal-switcher-trigger:not(:disabled)'])


def start():
 value('window.__portalProbe.start();true')


def finish(name, mobile, preserve=True, failure=False, initial=False):
 raw=value('window.__portalProbe.active=false;JSON.stringify({frames:window.__portalProbe.frames,requests:window.__portalProbe.requests})')
 data=json.loads(raw)
 frames=data['frames'];loading=[f for f in frames if f['busy']]
 result={'case':name,'mobile':mobile,'requests':data['requests'],'frames':len(frames),'loadingFrames':len(loading),'legacyFrames':sum(f['legacy'] for f in frames),'headerRemounts':sum(not f['sameHeader'] for f in frames) if preserve else None}
 report.append(result)
 assert data['requests']>0 and loading, result
 assert not any(f['legacy'] for f in frames), result
 assert not any(f['widgets'] for f in loading), result
 if preserve:assert all(f['header'] and f['sameHeader'] for f in frames),result
 if initial:assert any(f['placeholder'] for f in loading),result
 if failure:assert not value("!!document.querySelector('.workplace-welcome,.pocket-heading,.pd-grid')"),result
 print(('H5' if mobile else 'PC'),name,result['frames'],'frames verified',flush=True)


def main():
 for mobile in [False,True]:
  base='http://127.0.0.1:15175/m/' if mobile else 'http://127.0.0.1:5173/'
  b(['set','viewport','390' if mobile else '1440','844' if mobile else '1000'],['open',base],['wait','--fn',"!!document.querySelector('#username,.workplace-welcome,.pocket-heading')"])
  if value("!!document.querySelector('#username')"):
   b(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'])
  ready();value(PROBE)
  # Exercise the actual configured entry buttons, preserving the same header DOM.
  if mobile:
   names=json.loads(value('(async()=>JSON.stringify((await (await fetch("/api/portal/options?featured=true")).json()).items.map(p=>p.name)))()'))
   for name in [*names[1:],names[0],names[1],names[0]]:
    b(['click','.portal-switcher-trigger'],['fill','input[aria-label="搜索门户名称"]',name],['wait','--fn','document.querySelector(".portal-switcher-panel")?.getAttribute("aria-busy")==="false"&&!!document.querySelector(".portal-switcher-option")'])
    start();b(['click','.portal-switcher-option']);ready();finish('switch-'+name,mobile)
  else:
   count=value("document.querySelectorAll('.peb-items button').length")
   for index in [*range(1,count),0,1,0]:
    selector=f'.peb-items button:nth-child({index+1})'
    b(['eval',f"document.querySelector({json.dumps(selector)}).scrollIntoView({{block:'center'}});true"])
    start();b(['click',selector]);ready();finish('switch-'+str(index),mobile)
  start();b(['click','.workplace-refresh,.pocket-refresh']);ready();finish('refresh',mobile)
  # Error must remove the old body/header instead of silently showing another portal.
  value('window.__portalProbe.fail=true;true');start()
  b(['click','.workplace-refresh,.pocket-refresh'],['wait','.pd-error'])
  finish('failed-request',mobile,preserve=False,failure=True)
  value('window.__portalProbe.fail=false;true');start()
  b(['click','.pd-error button']);ready();finish('retry-from-empty',mobile,preserve=False,initial=True)
  b(['screenshot',str(OUT/('mobile.png' if mobile else 'desktop.png'))])
  # Remove only browser instrumentation; no server fixtures were created.
  b(['reload']);ready()


if __name__=='__main__':
 OUT.mkdir(parents=True,exist_ok=True)
 try:
  main()
 finally:
  (OUT/'browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
  b(['close'])
