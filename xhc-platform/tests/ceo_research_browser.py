"""Read-only CEO PC/H5 and administrator configuration acceptance."""
import json
import assistant_frontend_browser as b

b.SESSION='xhc_rd_optimization'
b.OUT=b.ROOT/'docs/verification/research-optimization-20261110'
PID='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'

def save():
    (b.OUT/'ceo-browser-checks.json').write_text(json.dumps(b.checks,ensure_ascii=False,indent=2),'utf-8')
    (b.OUT/'ceo-browser-transcript.json').write_text(json.dumps(b.transcript,ensure_ascii=False,indent=2),'utf-8')
b.save=save

def research(base,tabs):
    b.batch([['open',base+'portals/'+PID],['wait',tabs+' button'],['eval',f'[...document.querySelectorAll({json.dumps(tabs+" button")})].find(x=>x.textContent.includes("研发经营")).click()'],['wait','--fn','document.querySelectorAll("[data-widget=research_overview] .pa-kpi").length===5']])
    b.batch([['wait','--fn','[...document.querySelectorAll("section.pa")].every(x=>x.getAttribute("aria-busy")==="false")']])

def main():
    for width in [1440,1280]:
        b.batch([['set','viewport',str(width),'960']]);research('http://127.0.0.1:5173/','.pd-pages')
        b.check('CEO PC no overflow '+str(width),'document.documentElement.scrollWidth<=innerWidth&&!document.querySelector(".pa-error")')
        b.check('Each KPI has a calculation note '+str(width),'[...document.querySelectorAll(".pa-kpi")].every(x=>x.querySelector(".pa-formula-note")?.textContent.trim())')
        if width==1440:
            b.check('Highlighted formula remains legible','getComputedStyle(document.querySelector(".pa-kpi .pa-formula-note")).color==="rgb(196, 214, 236)"')
            b.shot('pc-ceo-research-top.png')
            b.ev('document.querySelector("[data-widget=rd_ceo_efficiency]").scrollIntoView({block:"start",behavior:"instant"})');b.shot('pc-ceo-research-efficiency.png')
            b.ev('document.querySelector("[data-widget=rd_ceo_work_kinds]").scrollIntoView({block:"center",behavior:"instant"})');b.shot('pc-ceo-research-details.png')
        b.ev('document.querySelector(".pd-pages button:first-child").click()')
        b.batch([['wait','section.pa[data-widget=core]']])
        b.check('Existing CEO overview still accessible '+str(width),'document.body.innerText.includes("经营关键指标")')
    for width in [390,360]:
        b.batch([['set','viewport',str(width),'844']]);research('http://127.0.0.1:15175/m/','.pmt-tabs')
        b.check('CEO H5 no viewport overflow '+str(width),'document.documentElement.scrollWidth<=innerWidth&&!document.querySelector(".pa-error")')
        b.check('CEO H5 formula follows KPI value '+str(width),'[...document.querySelectorAll(".pa-kpi")].every(x=>x.querySelector(".pa-number")?.nextElementSibling.classList.contains("pa-formula-note"))')
        if width==390:
            b.shot('h5-ceo-research-top.png')
            b.ev('document.querySelector("[data-widget=rd_ceo_efficiency]").scrollIntoView({block:"start",behavior:"instant"})');b.shot('h5-ceo-research-efficiency.png')
    b.batch([['set','viewport','1440','960'],['open','http://127.0.0.1:15174/portals'],['wait','input[aria-label="搜索门户"]'],['fill','input[aria-label="搜索门户"]','CEO'],['press','Enter'],['wait','--fn','document.querySelectorAll(".cw-table tbody tr").length===1'],['click','.cw-table tbody tr .cw-link:first-child'],['wait','.portal-page-tabs'],['click','.portal-page-tabs button:nth-child(3)'],['click','.portal-widget:first-child'],['wait','.pap']])
    b.check('CEO tab configured in ordinary portal designer','document.querySelector(".portal-page-tabs").textContent.includes("研发经营")')
    b.check('Version scope configured in administrator UI','document.querySelector("select[aria-label=统计版本范围]").value==="compatible"')
    # Only switch the property inspector's selected metric. No saved business edits.
    b.ev('(()=>{let e=document.querySelectorAll(".pap select")[1];e.value="2";e.dispatchEvent(new Event("change",{bubbles:true}))})()')
    b.batch([['wait','select[aria-label="统计筛选值"]']])
    b.check('Confirmed-state filter uses actual model options','document.querySelector("select[aria-label=统计筛选字段]").value==="status"&&document.querySelector("select[aria-label=统计筛选值]").value==="已确认"')
    b.check('Calculation description editable through configuration','document.querySelector("textarea[aria-label=数值下方计算说明]").value.includes("工时")')
    b.ev('document.querySelector("select[aria-label=统计版本范围]").scrollIntoView({block:"center",behavior:"instant"})');b.shot('admin-ceo-calculation-settings.png')
    b.check('Date calculation types available without special R&D code','[...document.querySelectorAll(".pap option")].some(x=>x.value==="durationDays")&&[...document.querySelectorAll(".pap option")].some(x=>x.value==="onTimeRate")')
    save()

if __name__=='__main__':main()
