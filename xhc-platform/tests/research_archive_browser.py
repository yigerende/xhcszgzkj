"""Owned PC/H5/admin UI checks; form edits are unsaved and discarded."""
import json,sys
import assistant_frontend_browser as b
b.SESSION='xhc_rd_archive_tabs'
b.OUT=b.ROOT/'docs/verification/research-archive-and-tabs-20261110'
def page(url,selector):
    b.batch([['tab','new'],['set','viewport',*(['390','844'] if ':15175/' in url else ['1440','960'])],['open',url],['wait',selector]])
def clicktext(selector,text):
    b.batch([['eval',f'[...document.querySelectorAll({json.dumps(selector)})].find(x=>x.textContent.includes({json.dumps(text)})).click()']])
def login(url,ready):
    page(url,'input[type=password]')
    secret=json.loads((b.ROOT/'.local/credentials.json').read_text('utf8'))['admin']
    b.batch([['fill','input[autocomplete=username]','admin'],['fill','input[type=password]',secret],['click','button[type=submit]'],['wait',ready]])
def main():
    pc='http://127.0.0.1:5173';h5='http://127.0.0.1:15175/m';admin='http://127.0.0.1:15174'
    b.batch([['set','viewport','1440','960']]);page(pc+'/ledger/rd_project','.mw-tabs')
    b.check('PC model tabs visible','document.querySelectorAll(".mw-tabs a").length===5')
    b.check('Left sidebar no duplicated project views','!["项目状态看板","客户项目跟踪","待技术验收"].some(x=>document.querySelector(".portal-menu-tree").innerText.includes(x))')
    b.check('Project create button opens initiation','document.querySelector(".mw-toolbar .primary").textContent.includes("发起项目立项")')
    clicktext('.mw-tabs a','项目状态看板');b.batch([['wait','.mw-board']])
    b.check('Tab switches within model route','location.pathname==="/ledger/rd_project"&&location.search.includes("view=board")')
    b.check('Tab counts not fetched when disabled','!performance.getEntriesByType("resource").some(x=>x.name.endsWith("/tabs"))')
    b.batch([['back'],['wait','.mw-table,.mw-empty']])
    b.check('Browser back restores list','document.querySelector(".mw-tabs .active").textContent.includes("研发项目总览")')
    b.shot('pc-project-tabs.png')
    page(pc+'/ledger/rd_task?view=mine','.mw-tabs')
    b.check('Task has model-owned execution views','document.querySelectorAll(".mw-tabs a").length===6&&!document.querySelector(".mw-toolbar .primary")')
    clicktext('.mw-tabs a','排期');b.batch([['wait','.mw-schedule']]);b.shot('pc-task-schedule.png')
    page(pc+'/requests/new?flow=rd_initiation','.detail-choices')
    b.check('Initiation opens a full document','!document.querySelector(".portal-menu-tree")&&document.querySelectorAll(".detail-choices input[type=checkbox]").length===7')
    b.click('.detail-choices label:nth-child(2) span');b.batch([['wait','--fn','document.querySelectorAll(".detail-table article").length===1']])
    b.click('.detail-choices label:nth-child(3) span');b.batch([['wait','--fn','document.querySelectorAll(".detail-table article").length===2']])
    b.check('Checkboxes create exactly two named task details','[...document.querySelectorAll(".detail-table article header b")].map(x=>x.textContent).join(",")==="原理图,Layout"')
    b.batch([['fill','.detail-table article:first-of-type input[aria-label="子任务名称"]','保留填写内容']])
    b.click('.detail-choices label:nth-child(3) span');b.batch([['wait','--fn','document.querySelectorAll(".detail-table article").length===1']])
    b.check('Deselecting another task preserves entered values','document.querySelector(".detail-table article input").value==="保留填写内容"')
    b.shot('pc-research-task-choices.png')
    b.batch([['set','viewport','390','844']]);page(h5+'/ledger/rd_project','.mw.mobile')
    b.batch([['wait','.mw-tabs']])
    b.check('H5 model tabs and no page overflow','document.querySelectorAll(".mw-tabs a").length===5&&document.documentElement.scrollWidth<=innerWidth')
    clicktext('.mw-tabs a','客户项目跟踪');b.batch([['wait','--fn','document.querySelector(".mw-tabs .active")?.textContent.includes("客户项目跟踪")']])
    b.check('H5 tabs preserve model route','location.search.includes("view=customer")')
    b.shot('h5-project-tabs.png')
    page(h5+'/requests/new?flow=rd_initiation','.detail-choices')
    b.click('.detail-choices label:nth-child(2) span');b.batch([['wait','--fn','document.querySelectorAll(".detail-table article").length===1']])
    b.check('H5 task choices and consistent form columns','document.querySelector(".detail-table article").textContent.includes("执行工程师")&&document.documentElement.scrollWidth<=innerWidth')
    b.shot('h5-task-selection.png')
    b.batch([['set','viewport','1440','960']]);page(admin+'/models?model=rd_project','.studio-tabs')
    clicktext('.studio-tabs button','应用视图');b.batch([['wait','.model-view-navigation']])
    b.check('Admin has independent tab editor','document.querySelector(".model-view-navigation").textContent.includes("保存页签配置")')
    b.check('Five project views configurable','document.querySelectorAll(".model-view-navigation .el-collapse-item").length===5')
    b.batch([['click','.model-view-navigation .el-collapse-item:first-child .el-collapse-item__header']])
    b.check('Admin controls view filters and own grants','["可见范围","固定筛选","展示列","配置可见范围"].every(x=>document.querySelector(".model-view-navigation").textContent.includes(x))')
    b.shot('admin-model-tabs.png')
    b.save()
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8');main()
