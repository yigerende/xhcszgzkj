"""Read-only checks of configured industry dashboard at PC/H5 widths and editor controls."""
import json,sys
import assistant_frontend_browser as b
b.SESSION='xhc_rd_optimization'
b.OUT=b.ROOT/'docs/verification/research-optimization-20261110'
PID='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
def save():
    (b.OUT/'industry-browser-checks.json').write_text(json.dumps(b.checks,ensure_ascii=False,indent=2),'utf-8')
b.save=save
def main():
    for mobile,width in [(False,1440),(False,1280),(True,390),(True,360)]:
        base='http://127.0.0.1:15175/m/' if mobile else 'http://127.0.0.1:5173/'
        tabs='.pmt-tabs' if mobile else '.pd-pages'
        b.batch([['set','viewport',str(width),'844' if mobile else '960'],['open',base+'portals/'+PID],['wait','--fn',f'document.querySelector({json.dumps(tabs+",input[type=password]")})']])
        if b.ev('!!document.querySelector("input[type=password]")'):
            secret=json.loads((b.ROOT/'.local/credentials.json').read_text('utf-8'))['admin']
            b.batch([['fill','input[autocomplete=username]','admin'],['fill','input[type=password]',secret],['eval','document.querySelector("form").requestSubmit()'],['wait',tabs]])
        b.ev(f'[...document.querySelectorAll({json.dumps(tabs+" button")})].find(x=>x.textContent.includes("研发经营")).click()')
        b.batch([['wait','.pa-stage-flow'],['wait','--fn','[...document.querySelectorAll("section.pa")].every(x=>x.getAttribute("aria-busy")==="false")']])
        suffix=('H5 ' if mobile else 'PC ')+str(width)
        b.check('No overflow or source errors '+suffix,'document.documentElement.scrollWidth<=innerWidth&&!document.querySelector(".pa-error")&&!document.body.innerText.includes("请重新绑定")')
        b.check('Five core metrics with formula notes '+suffix,'document.querySelectorAll("[data-widget=research_overview] .pa-kpi").length===5&&[...document.querySelectorAll(".pa-kpi")].every(x=>x.querySelector(".pa-formula-note"))')
        b.check('Configured stage order and distinct terminal states '+suffix,'[...document.querySelectorAll(".pa-stage-flow article>span")].map(x=>x.textContent).join("|")==="待验证|验证中|客户采用|小批试产|批量应用|暂停|客户取消"')
        b.check('Unavailable financial values stay compact and explicit '+suffix,'document.querySelectorAll("[data-widget=research] .pa-ledger-metrics article").length===6&&[...document.querySelectorAll("[data-widget=research] .pa-ledger-metrics article")].slice(1).every(x=>x.textContent.includes("待接入")&&x.textContent.includes("—"))')
        b.check('Three scope selectors and AI mark retained '+suffix,'document.querySelectorAll(".subject-select input[role=combobox]").length===3&&!!document.querySelector("header .ai-mark")')
        if not mobile:
            b.check('Tabs and period stay inline '+suffix,'document.querySelector(".pd-tools").offsetHeight<80&&document.querySelector(".workplace-welcome").offsetHeight<=115')
        if width in [1440,390]:
            b.shot(('h5' if mobile else 'pc')+'-research-industry-top.png')
            b.ev('document.querySelector("[data-widget=research]").scrollIntoView({block:"center",behavior:"instant"})')
            b.shot(('h5' if mobile else 'pc')+'-research-industry-finance.png')
    b.batch([['set','viewport','1440','960'],['open','http://127.0.0.1:15174/portals'],['wait','input[aria-label="搜索门户"]'],['fill','input[aria-label="搜索门户"]','CEO'],['press','Enter'],['wait','--fn','document.querySelectorAll(".cw-table tbody tr").length===1'],['click','.cw-table tbody tr .cw-link:first-child'],['wait','.portal-page-tabs']])
    b.ev('[...document.querySelectorAll(".portal-page-tabs button")].find(x=>x.textContent.includes("研发经营")).click()')
    b.ev('[...document.querySelectorAll(".portal-widget")].find(x=>x.textContent.includes("客户导入与量产进展")).click()')
    b.batch([['wait','textarea[aria-label=阶段顺序]']])
    b.check('Stage presentation configured in ordinary editor','document.querySelector("select[aria-label=构成图样式]").value==="stages"&&document.querySelector("textarea[aria-label=阶段顺序]").value.split(String.fromCharCode(10)).length===7')
    b.ev('document.querySelector("textarea[aria-label=阶段顺序]").scrollIntoView({block:"center",behavior:"instant"})');b.shot('admin-research-stages.png')
    b.ev('[...document.querySelectorAll(".portal-widget")].find(x=>x.textContent.includes("项目收益核算")).click()')
    b.batch([['wait','select[aria-label=指标排列]']])
    b.check('Compact metric rows configured in ordinary editor','document.querySelector("select[aria-label=指标排列]").value==="rows"')
    save()
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
