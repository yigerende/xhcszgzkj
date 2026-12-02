"""Read-only PC/H5 portal consolidation and subject navigation UX acceptance."""
import json
import sys
import assistant_frontend_browser as b
b.SESSION='xhc_rd_optimization'
b.OUT=b.ROOT/'docs/verification/research-optimization-20261110'
CEO='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
HR='502c2f64-4b60-44b8-8514-ea88d20aa17a'
MARKETING='70bc5537-9720-47a6-b8f3-e260adcb35ff'

def save():
    (b.OUT/'subjects-browser-checks.json').write_text(json.dumps(b.checks,ensure_ascii=False,indent=2),'utf-8')
    (b.OUT/'subjects-browser-transcript.json').write_text(json.dumps(b.transcript,ensure_ascii=False,indent=2),'utf-8')
b.save=save

def tab(title,selector):
    b.ev(f'[...document.querySelectorAll({json.dumps(selector+" button")})].find(x=>x.textContent.trim()==={json.dumps(title)}).click()')

def loaded():
    b.batch([['wait','--fn','[...document.querySelectorAll("section.pa")].every(x=>x.getAttribute("aria-busy")==="false")']])

def main():
    for mobile,width in [(False,1440),(False,1280),(True,390),(True,360)]:
        base='http://127.0.0.1:15175/m/' if mobile else 'http://127.0.0.1:5173/'
        tabs='.pmt-tabs' if mobile else '.pd-pages'
        suffix=('H5' if mobile else 'PC')+' '+str(width)
        b.batch([['set','viewport',str(width),'844' if mobile else '960'],['open',base+'portals/'+CEO],['wait','--fn',f'document.querySelector({json.dumps(tabs+",input[type=password]")})']])
        if b.ev('!!document.querySelector("input[type=password]")'):
            secret=json.loads((b.ROOT/'.local/credentials.json').read_text('utf-8'))['admin']
            b.batch([['fill','input[autocomplete=username]','admin'],['fill','input[type=password]',secret],['eval','document.querySelector("form").requestSubmit()'],['wait',tabs]])
        b.check('Company overview retains company context '+suffix,'!document.querySelector(".subject-nav")')
        b.check('AI mark visible in shared employee header '+suffix,'!!document.querySelector("header .ai-mark")')
        if not mobile:
            b.check('Compact banner is below 115px '+suffix,'document.querySelector(".workplace-welcome").offsetHeight<=115')
            b.check('Tabs and period stay on a single line '+suffix,'Math.abs(document.querySelector(".pd-pages").getBoundingClientRect().y-document.querySelector(".ed-controls").getBoundingClientRect().y)<12&&document.querySelector(".pd-tools").offsetHeight<80')
        tab('研发经营',tabs);b.batch([['wait','.subject-select']])
        b.check('Three full-width search fields '+suffix,'document.querySelectorAll(".subject-select input[role=combobox]").length===3&&document.documentElement.scrollWidth<=innerWidth')
        b.batch([['click','input[aria-label=搜索部门]']] if mobile else [['hover','.subject-select:first-child']])
        b.batch([['wait','.subject-tree']])
        b.check('Department expands on hover or touch '+suffix,'!!document.querySelector(".subject-options .subject-tree")')
        b.batch([['fill','input[aria-label=搜索部门]','财务'],['wait','.subject-option-list .subject-option']])
        b.check('Department fuzzy search loads real matching rows '+suffix,'[...document.querySelectorAll(".subject-option-list b")].every(x=>x.textContent.includes("财务"))')
        b.batch([['click','.subject-option-list .subject-option:first-child']]);loaded()
        b.check('Whole department row selects '+suffix,'document.querySelector(".subject-summary strong").textContent.includes("财务")')
        b.batch([['click','.subject-reset'],['click','input[aria-label=搜索岗位]'],['wait','.subject-option-list .subject-option']])
        b.check('Real positions can be selected '+suffix,'document.querySelectorAll(".subject-option-list .subject-option").length>0')
        b.batch([['click','.subject-option-list .subject-option:first-child']]);loaded()
        b.check('Position changes scope without frontend errors '+suffix,'document.querySelector("input[aria-label=搜索岗位]").placeholder!=="全部岗位"&&!document.querySelector(".pa-error")')
        b.batch([['click','.subject-reset'],['click','input[aria-label=搜索人员]'],['fill','input[aria-label=搜索人员]','平台管'],['wait','--fn','document.querySelectorAll(".subject-option-list .subject-option").length===1']])
        b.batch([['press','ArrowDown'],['press','Enter'],['wait','--fn','!document.querySelector(".subject-options")']]);loaded()
        b.check('Keyboard can choose filtered person '+suffix,'document.querySelector(".subject-summary strong").textContent==="平台管理员"&&!document.querySelector(".pa-error")')
        if mobile:b.ev('document.querySelector(".pmt-period").click()')
        b.batch([['wait','.ed-period button']]);tab('本周','.ed-period');loaded()
        b.check('Week keeps selected person '+suffix,'document.querySelector(".subject-summary strong").textContent==="平台管理员"&&document.querySelector(".ed-period button.active").textContent==="本周"')
        b.check('Week starts on Shanghai Monday '+suffix,'document.querySelector("input[aria-label=统计开始日期]").value==="2026-11-09"')
        if mobile:b.ev('document.querySelector(".pmt-period").click()')
        b.check('Scope and metric notes fit viewport '+suffix,'document.querySelector(".pa-kpi .pa-formula-note").textContent.trim().length>0&&document.documentElement.scrollWidth<=innerWidth')
        if width in [1440,390]:b.shot(('h5' if mobile else 'pc')+'-ceo-final-person.png')
        tab('财务与成本',tabs);loaded()
        b.check('Unattributed amounts stay explicitly unavailable '+suffix,'document.body.innerText.includes("暂不能分摊")&&!document.querySelector(".pa-error")')
        for pid,title,page in [(HR,'绩效管理','performance'),(MARKETING,'管理分析','management')]:
            b.batch([['open',base+'portals/'+pid],['wait',tabs]])
            tab(title,tabs)
            b.check('Merged portal still visible and fits '+title+' '+suffix,'document.documentElement.scrollWidth<=innerWidth')
            if not mobile:b.check('Merged portal tabs stay inline '+title+' '+suffix,'document.querySelector(".pd-tools").offsetHeight<80')
            if width in [1440,390]:b.shot(('h5' if mobile else 'pc')+'-merged-final-'+page+'.png')
    save()

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
