"""Owned browser only. Read-only visual checks on published PC/H5 configurations."""
import sys,json,os
import assistant_frontend_browser as b
b.SESSION='xhc_rd_oa_alignment'
b.OUT=b.ROOT/'docs/verification/research-oa-alignment-20261110'
b.OUT.mkdir(parents=True,exist_ok=True)
def open_page(origin,path,selector):b.batch([['open',origin+path],['wait',selector]])
def main():
    pc=os.environ.get('RD_VERIFY_PC','http://127.0.0.1:5173');h5=os.environ.get('RD_VERIFY_H5','http://127.0.0.1:15175/m')
    b.batch([['set','viewport','1440','960']])
    open_page(pc,'/ledger/rd_project','.mw-panel')
    b.batch([['wait','--fn','document.querySelector(".mw-list-heading h2")?.textContent==="研发项目总览"']])
    b.check('PC has no duplicate horizontal navigation','!document.querySelector(".mw-tabs")')
    b.check('Sidebar groups replace duplicate entry pages','["项目管理","任务执行","资料与变更","积分管理","基础配置","全局项目管理"].every(x=>document.querySelector(".portal-menu-tree")?.textContent.includes(x))')
    b.check('Hidden tabs do not request tab counts','!performance.getEntriesByType("resource").some(x=>x.name.includes("/workspaces/")&&x.name.endsWith("/tabs"))')
    b.check('No document overflow','document.documentElement.scrollWidth<=innerWidth')
    b.shot('pc-navigation.png')
    for path in ['/model-view/rd_task/mine','/model-view/rd_task/board','/ledger/rd_solution','/ledger/rd_score_rule','/ledger/rd_power']:
        open_page(pc,path,'.mw-panel');b.batch([['wait','--fn','!!document.querySelector(".mw-list-heading h2")&&!document.querySelector(".mw-heading h1")?.textContent.includes("正在")']])
        b.check('Accessible mounted view '+path,'!document.querySelector(".mw-tabs")&&!document.querySelector(".mw-error")')
    open_page(pc,'/ledger/rd_request?record=new','.mw-form')
    b.check('Initiation contains structured power specifications','["项目与客户","电源规格与方案","PDO 5V","PPS","选型与技术支持"].every(x=>document.querySelector(".mw-form").textContent.includes(x))')
    b.shot('pc-initiation.png')
    pid='3a998f10-4288-4d88-9d4c-4a509bbbbeab'
    open_page(pc,'/portals/'+pid,'.pd-pages')
    b.batch([['wait','--fn','document.body.innerText.includes("项目进展")']])
    b.check('Research portal focuses on daily work','document.body.innerText.includes("我的研发任务")&&!document.body.innerText.includes("研发分析")')
    b.shot('pc-research-portal.png')
    b.batch([['eval','[...document.querySelectorAll(".pd-pages button")].find(x=>x.textContent.includes("交付与复核")).click()'],['wait','--fn','document.body.innerText.includes("方案复用与资料沉淀")']])
    b.check('Solution reuse appears in delivery workbench','document.body.innerText.includes("方案复用与资料沉淀")')
    b.shot('pc-research-delivery.png')
    for width in [390,360]:
        b.batch([['set','viewport',str(width),'844']])
        for path in ['/ledger/rd_project','/ledger/rd_task','/ledger/rd_power','/ledger/rd_solution']:
            open_page(h5,path,'.mw.mobile .mw-panel')
            b.check('H5 '+str(width)+' '+path,'!document.querySelector(".mw-tabs")&&!document.querySelector(".mw-error")&&document.documentElement.scrollWidth<=innerWidth')
        if width==390:b.shot('h5-solution-library.png')
    open_page(h5,'/ledger/rd_request?record=new','.mw-form')
    b.check('H5 keeps same form columns and field groups','getComputedStyle(document.querySelector(".mw-form")).display!=="none"&&document.querySelector(".mw-form").textContent.includes("PDO 5V")&&document.documentElement.scrollWidth<=innerWidth')
    b.shot('h5-initiation.png')
    b.save()
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
