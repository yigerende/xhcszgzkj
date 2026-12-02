"""Read-only PC/H5 browser acceptance, including mobile filter draft/apply/cancel."""
import json
import flow_start_catalog_browser as b
from smoke import ROOT,credentials
b.session='xhc_ceo_overview_20261111'
OUT=ROOT/'docs/verification/ceo-overview';checks=[]
PID='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'browser-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def settled():b.b(['wait','--fn',"!document.querySelector('.pa[aria-busy=true]') && document.getAnimations().every(x=>x.playState!=='running'||x.effect?.getTiming().iterations===Infinity)"])
def main():
 b.b(['open',f'http://127.0.0.1:5173/portals/{PID}'],['set','viewport','1600','1050'],['wait','.pa-overview']);settled()
 check('All six overview blocks visible together on 1600x1050',b.value("document.querySelectorAll('.pa-overview').length===6 && [...document.querySelectorAll('.pa-overview')].every(x=>x.getBoundingClientRect().bottom<=innerHeight)"))
 check('Three business charts follow the overview',b.value("document.querySelectorAll('.pa.trend,.pa.composition').length===3"))
 check('Sources and formulas available without opening a different page',b.value("document.querySelectorAll('.pa-overview footer details').length===6 && document.querySelector('.pmo').textContent.includes('所选会计期间')"))
 b.b(['screenshot',str(OUT/'desktop.png')],['set','viewport','1366','900'])
 check('Common laptop width has no horizontal overflow',not b.value('document.documentElement.scrollWidth>innerWidth'))
 check('All six domains and main values remain visible on laptop',b.value("[...document.querySelectorAll('.pmo-main-value')].every(x=>x.getBoundingClientRect().bottom<=innerHeight)"))
 b.b(['click','[aria-label="切换深色主题"]']);settled();b.b(['screenshot',str(OUT/'desktop-dark.png')],['click','[aria-label="切换浅色主题"]'])
 b.b(['open',f'http://127.0.0.1:15175/m/portals/{PID}'],['set','viewport','390','844'],['wait','.pa-overview']);settled()
 check('Mobile has the same six configured overview blocks',b.value("document.querySelectorAll('.pa-overview').length===6"))
 b.b(['screenshot',str(OUT/'mobile-overview.png')])
 b.b(['eval',"[...document.querySelectorAll('nav[aria-label=门户页签] button')].find(x=>x.textContent==='销售与客户').click();true"],['wait','.psm-trigger']);settled()
 for width in [360,390,414]:
  b.b(['set','viewport',str(width),'844'])
  check('Mobile filter is one 44px row without overflow '+str(width),b.value("document.querySelector('.psm').getBoundingClientRect().height===44 && document.documentElement.scrollWidth<=innerWidth && !document.querySelector('.subject-nav.mobile')"))
 b.b(['set','viewport','390','844'],['screenshot',str(OUT/'mobile-filter.png')],['click','.psm-trigger'],['wait','dialog[open]']);settled();b.b(['screenshot',str(OUT/'mobile-sheet.png')])
 check('Bottom sheet traps focus using native dialog',b.value("!!document.activeElement?.closest('dialog') && document.body.style.overflow==='hidden'"))
 b.b(['click','button[aria-label="展开部门"]'],['wait','.subject-org'],['click','.subject-org'])
 check('Choosing department does not reload dashboard before Apply',b.value("document.querySelector('.psm-summary').textContent==='全公司'"))
 b.b(['click','.psm-apply'],['wait','--fn',"!document.querySelector('dialog[open]')"]);settled()
 check('Apply shows selected scope',b.value("document.querySelector('.psm-summary').textContent!=='全公司'"))
 name=b.value("document.querySelector('.psm-summary').textContent")
 b.b(['click','.psm-trigger'],['click','.psm-reset'],['click','[aria-label="关闭范围筛选"]'])
 check('Cancel discards draft reset',b.value("document.querySelector('.psm-summary').textContent")==name)
 b.b(['click','.psm-trigger'],['click','.psm-reset'],['click','.psm-apply']);settled()
 check('Reset plus Apply restores whole-company view',b.value("document.querySelector('.psm-summary').textContent==='全公司'"))
 b.b(['click','[aria-label="切换深色主题"]'],['click','.psm-trigger']);settled();b.b(['screenshot',str(OUT/'mobile-sheet-dark.png')],['press','Escape'])
 check('Escape restores focus and scroll',b.value("!document.querySelector('dialog[open]') && document.activeElement===document.querySelector('.psm-trigger') && document.body.style.overflow!=='hidden'"))
 b.b(['click','[aria-label="切换浅色主题"]'])
 check('No browser runtime errors',not b.b(['errors'])[-1]['result']['errors'])
if __name__=='__main__':main()
