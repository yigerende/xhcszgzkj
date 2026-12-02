"""Read-only PC/H5/admin checks, own browser session, no submitted business data."""
import json
import assistant_frontend_browser as b
b.SESSION='xhc_rd_optimization'
b.OUT=b.ROOT/'docs/verification/research-optimization-20261110'
def opened(base,path,selector):b.batch([['open',base+path],['wait',selector]])
def main():
    pc='http://127.0.0.1:5173';h5='http://127.0.0.1:15175/m'
    b.batch([['set','viewport','1440','960']])
    for path,title in [('/ledger/rd_project','研发项目总览'),('/model-view/rd_project/customer','客户项目跟踪'),('/ledger/rd_task','研发任务台账'),('/ledger/rd_hours','研发工时记录'),('/ledger/rd_score_rule','研发积分规则'),('/ledger/rd_score','研发积分确认'),('/ledger/rd_validation','客户验证跟进'),('/model-view/rd_task/acceptance','待验收任务'),('/model-view/rd_task/scoring','待积分定标')]:
        opened(pc,path,'.mw-heading h1')
        b.batch([['wait','--fn','document.querySelector(".mw-heading h1")?.textContent==='+json.dumps(title)]])
        b.check('PC mounted '+title,'!document.querySelector(".mw-error")&&document.documentElement.scrollWidth<=innerWidth')
        if 'customer' in path:b.shot('pc-customer-projects.png')
        if path.endswith('rd_score_rule'):
            b.batch([['click','.mw-toolbar button.primary'],['wait','.mw-form input']])
            b.check('Rule form exposes all scoring dimensions','["项目类型","功率段 / 规格","协议","研发步骤","标准积分"].every(x=>document.querySelector(".mw-form").textContent.includes(x))')
            b.shot('pc-rule-form.png')
    pid='3a998f10-4288-4d88-9d4c-4a509bbbbeab'
    opened(pc,'/?portal='+pid,'.pd-pages button')
    b.batch([['wait','--fn','document.querySelectorAll(".pd-pages button").length===4']])
    b.check('Research portal keeps four pages including historical data','document.querySelector(".pd-pages").textContent.includes("历史配置统计")')
    b.shot('pc-research-portal.png')
    b.batch([['click','.pd-pages button:nth-child(3)'],['wait','--fn','document.body.innerText.includes("人员投入工时")']]);b.shot('pc-research-analysis.png')
    b.check('Portal distinguishes pending hours','document.body.innerText.includes("含待确认")')
    for width in [390,360]:
        b.batch([['set','viewport',str(width),'844']])
        for path in ['/ledger/rd_project','/ledger/rd_score_rule','/ledger/rd_validation']:
            opened(h5,path,'.mw.mobile .mw-panel')
            b.check('H5 '+str(width)+path,'document.documentElement.scrollWidth<=innerWidth&&!document.querySelector(".mw-error")')
        if width==390:b.shot('h5-customer-validation.png')
    opened(h5,'/ledger/rd_score_rule?record=new','.mw-form input')
    b.check('Mobile rule form retains PC grid','document.querySelector(".mw-form").textContent.includes("协议")&&document.documentElement.scrollWidth<=innerWidth')
    b.shot('h5-rule-form.png')
    opened(h5,'/?portal='+pid,'.pd-mobile')
    b.batch([['wait','--fn','document.body.innerText.includes("研发门户")']])
    b.check('Mobile R&D portal stays within screen','document.documentElement.scrollWidth<=innerWidth')
    b.shot('h5-research-portal.png')
    b.batch([['set','viewport','1440','960']])
    opened('http://127.0.0.1:15174','/models','.engine-workspace')
    b.check('Configuration remains in common model designer','document.body.innerText.includes("建模管理")')
    b.shot('admin-models.png')
    b.save()
if __name__=='__main__':main()


