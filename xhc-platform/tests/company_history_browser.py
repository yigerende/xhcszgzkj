"""Confirm supplied company history is published and editable on all intended surfaces."""
import json
import flow_start_catalog_browser as browser
from smoke import ROOT,login,call
browser.session='xhc_compact_research';b=browser.b;v=browser.value
OUT=ROOT/'docs/verification/flow-density-research';checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
 a=login('admin');r=call(a,'GET','/api/admin/portals/3efd873f-ec36-48b8-aee7-908d0c9b0fdf');assert r.status_code==200
 p=r.json();source=json.loads((ROOT/'configurations/company-history-20261110.json').read_text('utf-8'))
 check('Saved company milestones equal supplied history',next(w for w in p['configuration']['widgets'] if w['type']=='timeline')['milestones']==source['milestones'])
 for width in [360,390,414]:
  b(['open','http://127.0.0.1:15175/m/'],['set','viewport',str(width),'844'],['wait','.journey-years button'])
  check('Eight configured history years accessible at '+str(width),v("document.querySelectorAll('.journey-years button').length===8 && !!document.querySelector('.journey-mobile') && document.documentElement.scrollWidth<=innerWidth"))
  if width==390:
   b(['eval',"document.querySelector('.journey-story').scrollIntoView({block:'start'});true"],['screenshot',str(OUT/'company-history-mobile-final.png')])
 b(['open','http://127.0.0.1:5173/'],['set','viewport','1600','1000'],['wait','.journey-years button'])
 check('Desktop contains every supplied year',v("JSON.stringify([...document.querySelectorAll('.journey-years button span')].map(e=>e.textContent))")==json.dumps([m['date'] for m in source['milestones']],separators=(',',':')))
 b(['eval',"document.querySelector('.journey-story').scrollIntoView({block:'center'});true"],['screenshot',str(OUT/'company-history-desktop-final.png')])
 b(['open','http://127.0.0.1:15174/portals'],['wait','input[aria-label="搜索门户"]'],['fill','input[aria-label="搜索门户"]','公司门户'],['press','Enter'],['wait','--fn',"document.querySelectorAll('.cw-table tbody tr').length===1"],['click','.cw-table tbody tr button'],['wait','.portal-property-fields'],['eval',"document.querySelector('.portal-canvas-grid>[data-type=timeline]').scrollIntoView({block:'center'});true"],['click','.portal-canvas-grid>[data-type=timeline]'],['wait','.company-properties article'])
 check('Backend exposes eight editable history entries',v("document.querySelectorAll('.company-properties article').length===8"))
 b(['screenshot',str(OUT/'company-history-admin-final.png')])
 b(['open','http://127.0.0.1:5173/'],['wait','.company-carousel'],['wait','--fn',"document.querySelector('.company-slide img')?.naturalWidth===2400"],['screenshot',str(OUT/'company-ready-final.png')])
if __name__=='__main__':
 try:main()
 finally:(OUT/'company-history-checks.json').write_text(json.dumps(dict(checks=checks),ensure_ascii=False,indent=2),'utf-8')
