"""Real PC/H5 category cards and read-only draft preview; no business mutation."""
import json,os
from smoke import ROOT,credentials,check,checks,login,call
import flow_start_catalog_browser as b

OUT=ROOT/os.environ.get('XHC_VERIFICATION_DIR','docs/verification/flow-category-preview');OUT.mkdir(parents=True,exist_ok=True)
b.session='xhc_flow_categories'

def run(*commands):return b.b(*commands)
def value(script):return b.value(script)

def main():
    run(['open','http://127.0.0.1:5173/requests/new'],['set','viewport','1600','1000'])
    if value('!!document.querySelector("#username")'):
        run(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'],['wait','.fc-card'])
    run(['open','http://127.0.0.1:5173/requests/new'],['wait','.fc-card'])
    session=login('admin')
    def expected(state):
        response=call(session,'GET','/api/flows/start-options/page',params=dict(includeDrafts='true',state=state,page=1,pageSize=1000))
        response.raise_for_status()
        data=response.json()
        rows=data['items']
        for page in range(2,(data['total']+999)//1000+1):
            response=call(session,'GET','/api/flows/start-options/page',params=dict(includeDrafts='true',state=state,page=page,pageSize=1000))
            response.raise_for_status()
            rows.extend(response.json()['items'])
        return sorted(r['id'] for r in rows)
    def check_directory(state):
        ids=expected(state)
        links='Array.from(document.querySelectorAll(".fc-card a"),a=>new URL(a.href).searchParams.get("flow")).sort()'
        run(['wait','--fn',f'!document.querySelector(".fc-skeleton") && JSON.stringify({links})===JSON.stringify({json.dumps(ids)})'])
        check(state+' shows every authorized flow in one navigation view',value(links)==ids)
        check(state+' has no category or flow pager',not value('!!document.querySelector(".fc-catalog .page-bar")'))
    check_directory('PUBLISHED')
    check('Desktop has no page horizontal overflow',value('document.documentElement.scrollWidth<=innerWidth'))
    run(['screenshot',str(OUT/'desktop-categories.png')],['find','role','button','click','--name','待配置预览','--exact'])
    check_directory('DRAFT')
    run(['fill','input[aria-label="搜索流程或分类"]','订单报价申请表'],['wait','--fn','document.querySelectorAll(".fc-card").length===1&&!!document.querySelector("a[href*=oa_wf_303]")'])
    target=value('document.querySelector(".fc-card a").href')
    check('Desktop draft opens independent preview tab',value('document.querySelector(".fc-card a").target')=='_blank' and 'preview=draft' in target)
    run(['tab','new',target],['wait','.workflow-document .model-input-grid'])
    check('Preview is full document without portal shell or submit',value('!document.querySelector(".topbar,.ep-module-nav,.wd-footer")&&document.querySelector(".wd-status").textContent==="待配置"'))
    run(['find','role','tab','click','--name','流程图','--exact'],['wait','.connection-node'])
    check('Preview shows exact five nodes and seven connections',value('document.querySelectorAll(".connection-node").length===5&&document.querySelectorAll(".connection-label").length===7'))
    run(['screenshot',str(OUT/'desktop-draft-route.png')],['find','role','tab','click','--name','流程表单','--exact'])
    check('Preview form controls cannot save or upload',value('[...document.querySelectorAll(".model-input-grid input,.model-input-grid select,.model-input-grid textarea")].every(e=>e.disabled)&&!document.querySelector(".attachment-upload")'))
    run(['open','http://127.0.0.1:15175/m/requests/new'],['set','viewport','390','844'],['wait','.fc-card'])
    check_directory('PUBLISHED')
    run(['find','role','button','click','--name','待配置预览','--exact'])
    check_directory('DRAFT')
    check('Mobile categories fit viewport',value('document.documentElement.scrollWidth<=innerWidth'))
    run(['screenshot',str(OUT/'mobile-categories.png')],['fill','input[aria-label="搜索流程或分类"]','订单报价申请表'],['wait','a[href*=oa_wf_303]'],['click','a[href*=oa_wf_303]'],['wait','.workflow-document .model-input-grid'])
    check('Mobile draft opens full page on same client',value('location.pathname==="/m/requests/new"&&location.search.includes("preview=draft")&&!document.querySelector(".wd-footer")'))
    run(['screenshot',str(OUT/'mobile-draft-form.png')])

if __name__=='__main__':
    try:main()
    finally:
        (OUT/'browser-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
        run(['close'])
