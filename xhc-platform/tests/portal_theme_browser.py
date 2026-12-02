"""Multi-client visual regression for current configured portals and continuous forms."""
import json,sys
import flow_start_catalog_browser as browser
from smoke import ROOT
browser.session='xhc_compact_research';b=browser.b;v=browser.value
OUT=ROOT/'docs/verification/flow-density-research';checks=[]
def check(name,ok):checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def shot(name):b(['screenshot',str(OUT/(name+'.png'))])
def open_page(url,selector,width=1600,height=1000):b(['open',url],['set','viewport',str(width),str(height)],['wait',selector])
def main():
 open_page('http://127.0.0.1:5173/','.company-carousel')
 if v('document.documentElement.dataset.theme')=='dark':b(['click','.theme-toggle'])
 check('Toggle restores light theme',v('document.documentElement.dataset.theme')=='light')
 check('Company portal is root landing with hero and service panel',v("document.querySelector('.workplace-heading h1')?.textContent.trim()==='公司门户' && document.querySelector('.pd-grid').children[0].dataset.widget==='company_hero' && document.querySelector('.pd-grid').children[1].dataset.widget==='services'"))
 check('Four approved original images and eight supplied milestones',v("!!document.querySelector('.company-carousel img') && document.querySelectorAll('.company-dots button').length===4 && document.querySelectorAll('.journey-years button').length===8"))
 shot('company-light-final')
 b(['click','.theme-toggle']);check('Toggle enables dark theme',v('document.documentElement.dataset.theme')=='dark')
 b(['reload'],['wait','.company-carousel']);check('Reload remembers dark theme',v('document.documentElement.dataset.theme')=='dark');shot('company-dark-final')
 b(['eval',"[...document.querySelectorAll('[aria-label=顶部模块] a')].find(e=>e.textContent.trim()==='流程中心').click();true"],['wait','.fc-card'])
 check('Workflow top menu opens start catalog first',v('location.pathname')=='/requests/new')
 check('Compact catalog retains independent category cards',v("document.querySelectorAll('.fc-card').length>1 && !document.querySelector('.fc-sidebar')"));shot('catalog-dark-final')
 for flow in ['oa_wf_192','oa_wf_293']:
  open_page('http://127.0.0.1:5173/requests/new?flow='+flow+'&preview=draft','.model-input-grid')
  check('Continuous form without group tabs '+flow,v("!document.querySelector('.form-group-heading,.form-group-tabs')"))
  check('Standalone workflow retains theme control '+flow,v("!!document.querySelector('.theme-toggle')"))
  shot('flow-'+flow+'-dark-final')
 open_page('http://127.0.0.1:5173/requests/new?flow=rd_initiation','.model-input-grid')
 check('Published start form is continuous',v("!document.querySelector('.form-group-heading,.form-group-tabs')"))
 finish()
def finish():
 open_page('http://127.0.0.1:5173/portals/3a998f10-4288-4d88-9d4c-4a509bbbbeab','.pew-view')
 check('Research uses configured project and task widgets',v("!!document.querySelector('[data-widget=rd_tasks]') && !!document.querySelector('[data-widget=rd_projects]')"));shot('research-dark-final')
 pid=json.loads((ROOT/'.local/marketing-personal-20261110-receipt.json').read_text('utf-8'))['portal']
 open_page('http://127.0.0.1:5173/portals/'+pid,'[data-widget=my_orders]')
 b(['eval',"document.querySelector('[data-widget=my_orders] header a').scrollIntoView({block:'center'});true"],['click','[data-widget=my_orders] header a'],['wait','.crm-list-tabs'])
 check('Personal order detail link retains mine filter',v("location.search.includes('tab=mine') && document.querySelector('.crm-list-tabs button.active').textContent.includes('我负责的')"));shot('crm-dark-final')
 open_page('http://127.0.0.1:15175/m/','.company-carousel',360,800)
 check('H5 shares theme preference across port',v('document.documentElement.dataset.theme')=='dark')
 check('H5 header and company portal do not overflow at 360px',v('document.documentElement.scrollWidth<=innerWidth'));shot('company-mobile-dark-final')
 b(['click','.theme-toggle']);check('Mobile toggle switches to light',v('document.documentElement.dataset.theme')=='light');shot('company-mobile-light-final')
 open_page('http://127.0.0.1:15174/portals','.cw-table tbody tr')
 check('Admin picks up cross-port light preference',v('document.documentElement.dataset.theme')=='light')
 b(['click','.theme-toggle']);shot('admin-portals-dark-final')
 b(['fill','input[aria-label="搜索门户"]','公司门户'],['press','Enter'],['wait','--fn',"document.querySelectorAll('.cw-table tbody tr').length===1"],['click','.cw-table tbody tr button'],['wait','.portal-property-fields'])
 check('Admin designer shows shared dark palette',v("document.documentElement.dataset.theme==='dark' && !!document.querySelector('.portal-property-fields')"));shot('admin-designer-dark-final')
 for app,url,width,height in [('assistant','http://127.0.0.1:15179/assistant',1440,1000),('assistant-mobile','http://127.0.0.1:15180/m/assistant',390,844)]:
  open_page(url,'.theme-toggle',width,height);check(app+' shares dark preference',v('document.documentElement.dataset.theme')=='dark');shot(app+'-dark-final')
 open_page('http://127.0.0.1:5173/','.company-carousel')
 b(['click','.theme-toggle']);shot('company-ready-final')
if __name__=='__main__':
 try:
  if '--resume' in sys.argv:
   checks.extend(x for x in json.loads((OUT/'theme-browser-checks.json').read_text('utf-8'))['checks'] if x['passed']);finish()
  else:main()
 finally:(OUT/'theme-browser-checks.json').write_text(json.dumps(dict(checks=checks),ensure_ascii=False,indent=2),'utf-8')
