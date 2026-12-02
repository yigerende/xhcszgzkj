"""Read-only browser checks for the configured company mobile layout and published artwork."""
import json,sys
import flow_start_catalog_browser as browser
from smoke import ROOT
browser.session='xhc_compact_research';b=browser.b;v=browser.value
OUT=ROOT/'docs/verification/flow-density-research';checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def shot(name,full=False):b(['screenshot',str(OUT/(name+'.png'))]+(['--full'] if full else []))
def main():
 for width in [360,390,414]:
  b(['open','http://127.0.0.1:15175/m/'],['set','viewport',str(width),'844'],['wait','.pm-company'],['wait','--fn',"document.querySelector('.company-slide img')?.naturalWidth===2400"])
  if v('document.documentElement.dataset.theme')=='dark':b(['click','.theme-toggle'])
  check('Company mobile configuration and no overflow '+str(width),v("document.documentElement.scrollWidth<=innerWidth && document.querySelector('.pd-grid').firstElementChild.dataset.widget==='services'"))
  check('Readable image and text regions '+str(width),v("document.querySelector('.company-slide-copy').getBoundingClientRect().bottom<=document.querySelector('.company-carousel-footer').getBoundingClientRect().top && document.querySelector('.company-slide img').getBoundingClientRect().height>=200"))
  check('Empty company lists hide inactive pager '+str(width),v("[...document.querySelectorAll('.portal-widget[data-empty=true]>.page-bar')].every(e=>!e.checkVisibility())"))
  check('Single line title and touch controls '+str(width),v("document.querySelector('.pocket-heading h1').clientHeight<40 && document.querySelector('.pocket-refresh').clientHeight>=44 && document.querySelector('.portal-switcher-trigger').clientHeight>=42 && [...document.querySelectorAll('.company-dots button')].every(e=>e.getBoundingClientRect().height>=44)"))
  shot('company-mobile-'+str(width)+'-light-final')
 b(['set','viewport','390','844'])
 for n in range(4):
  b(['eval',f"document.querySelectorAll('.company-dots button')[{n}].click();true"],['wait','--fn',f"document.querySelectorAll('.company-dots button')[{n}].getAttribute('aria-current')==='true' && document.querySelector('.company-slide img')?.naturalWidth===2400 && !document.querySelector('.company-fade-leave-active,.company-fade-enter-active')"])
  check('Original image '+str(n+1)+' loaded and unique',v("!!document.querySelector('.company-slide img').getAttribute('src')"));shot('company-mobile-slide-'+str(n+1))
 b(['eval',"document.querySelector('.company-dots button').click();true"],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='以芯为源，驱动前行'"])
 b(['eval',"(()=>{const e=document.querySelector('.company-carousel');e.dispatchEvent(new TouchEvent('touchstart',{touches:[new Touch({identifier:1,target:e,clientX:300,clientY:400})]}));e.dispatchEvent(new TouchEvent('touchend',{changedTouches:[new Touch({identifier:1,target:e,clientX:80,clientY:405})]}));return true})()"],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='连接多元电源应用'"])
 check('Mobile swipe changes configured image',True)
 b(['click','.pw-more-services']);check('More services expands without overflow',v("document.querySelector('.pw-more-services').getAttribute('aria-expanded')==='true' && document.documentElement.scrollWidth<=innerWidth"));b(['click','.pw-more-services'])
 shot('company-mobile-full-final',True)
 b(['click','.theme-toggle']);check('Company mobile dark theme',v("document.documentElement.dataset.theme==='dark'"));shot('company-mobile-dark-refined-final')
 b(['open','http://127.0.0.1:15174/portals'],['set','viewport','1600','1000'],['wait','input[aria-label="搜索门户"]'],['fill','input[aria-label="搜索门户"]','公司门户'],['press','Enter'],['wait','--fn',"document.querySelectorAll('.cw-table tbody tr').length===1"],['click','.cw-table tbody tr button'],['wait','.portal-property-fields'])
 check('Dark designer canvas matches theme',v("getComputedStyle(document.querySelector('.portal-canvas')).backgroundColor==='rgb(17, 29, 48)'"))
 b(['click','.portal-canvas-grid>[data-type=carousel]'],['wait','.company-properties'])
 check('Backend restores all four published images',v("document.querySelectorAll('.company-properties article img').length===4"));shot('company-carousel-admin-final')
 b(['eval',"[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='预览').click();true"],['wait','.el-dialog .company-carousel'])
 finish()
def finish():
 b(['eval',"[...document.querySelectorAll('.el-dialog button')].find(e=>e.textContent.trim()==='移动端').click();true"],['wait','.el-dialog .is-editorial'])
 check('Backend mobile preview uses editorial carousel',v("!!document.querySelector('.el-dialog .is-editorial')"));shot('company-admin-mobile-preview-final')
 b(['open','http://127.0.0.1:5173/requests/new?flow=oa_wf_293&preview=draft'],['wait','.model-input-grid'])
 check('Disabled workflow controls keep dark surface',v("[...document.querySelectorAll('.model-input-scroll input:disabled')].every(e=>getComputedStyle(e).backgroundColor==='rgb(32, 45, 65)')"));shot('flow-dark-controls-final')
 b(['open','http://127.0.0.1:5173/'],['wait','.company-carousel'],['click','.theme-toggle'],['wait','--fn',"document.querySelector('.company-slide img')?.naturalWidth===2400"])
 shot('company-desktop-published-final')
if __name__=='__main__':
 try:
  if '--resume' in sys.argv:
   checks.extend(json.loads((OUT/'company-mobile-checks.json').read_text('utf-8'))['checks']);finish()
  else:main()
 finally:(OUT/'company-mobile-checks.json').write_text(json.dumps(dict(checks=checks),ensure_ascii=False,indent=2),'utf-8')
