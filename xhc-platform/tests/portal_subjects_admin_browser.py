"""Read-only verification that new runtime options remain editable in the ordinary admin engine."""
import json
import assistant_frontend_browser as b
b.SESSION='xhc_rd_optimization'
b.OUT=b.ROOT/'docs/verification/research-optimization-20261110'
def save():
    (b.OUT/'subjects-admin-checks.json').write_text(json.dumps(b.checks,ensure_ascii=False,indent=2),'utf-8')
b.save=save
def main():
    b.batch([['set','viewport','1440','960'],['open','http://127.0.0.1:15174/portals'],['wait','input[aria-label="搜索门户"]'],['fill','input[aria-label="搜索门户"]','CEO'],['press','Enter'],['wait','--fn','document.querySelectorAll(".cw-table tbody tr").length===1'],['click','.cw-table tbody tr .cw-link:first-child'],['wait','.portal-page-tabs'],['click','.portal-page-tabs button:nth-child(3)'],['click','.portal-properties .cw-tabs button:nth-child(2)']])
    b.check('Subject filtering has an editable admin switch','document.querySelector("input[aria-label=启用部门人员岗位筛选]").checked')
    b.check('Slim header is saved configuration','document.querySelector("select[aria-label=横幅高度]").value==="slim"')
    b.check('Brief header motion is saved configuration','document.querySelector("input[aria-label=横幅轻动效]").checked')
    b.ev('document.querySelector("select[aria-label=横幅高度]").scrollIntoView({block:"center",behavior:"instant"})');b.shot('admin-portal-scope-polish.png')
    b.batch([['eval','document.querySelector(".portal-properties .cw-tabs button:first-child").click()'],['click','.portal-widget:first-child'],['wait','select[aria-label=指标人员归属]']])
    b.check('Actual business ownership is editable in generic metric configuration','document.querySelector("select[aria-label=指标人员归属]").value==="manager"')
    b.check('Calculation note remains editable','!!document.querySelector("textarea[aria-label=数值下方计算说明]").value')
    b.batch([['open','http://127.0.0.1:15174/settings'],['wait','.brand-options']])
    b.check('AI icon is configured through enterprise branding','[...document.querySelectorAll(".brand-options button")].some(x=>x.getAttribute("aria-label")==="助手 · AI 助手"&&x.getAttribute("aria-pressed")==="true")')
    b.shot('admin-ai-brand.png');save()
if __name__=='__main__':main()
