"""V23 browser checks via agent-browser. Uses local labelled acceptance fixtures."""
import json, subprocess, uuid
from smoke import ROOT, login, call

CLI = 'C:/Users/Administrator/AppData/Roaming/npm/agent-browser.cmd'
OUT = ROOT/'docs/verification/workflow-center'
checks = []

def batch(*commands):
    r = subprocess.run([CLI, '--session', 'xhc-v23', 'batch', '--json'], input=json.dumps(commands,ensure_ascii=False), capture_output=True, text=True, encoding='utf-8', timeout=120)
    result = json.loads(r.stdout)
    assert r.returncode == 0 and all(x['success'] for x in result), result
    return result

def evaluate(code):
    return batch(['eval',code])[0]['result']['result']

def check(name,condition=True):
    assert condition,name
    checks.append({'name':name,'passed':True});print('PASS '+name,flush=True)

def main():
    f=json.loads((ROOT/'.local/v23-ui-fixture.json').read_text(encoding='utf-8'))
    a=login('admin');menus=[]
    try:
        batch(['set','viewport','1366','768'],['open','http://127.0.0.1:15174/models'],['wait','--fn','document.querySelectorAll(".el-table__body tbody tr").length===10'])
        first=evaluate('document.querySelector(".el-table__body tbody tr").innerText')
        batch(['scrollintoview','.page-bar'],['click','.page-bar button[aria-label="下一页"]'],['wait','--fn','document.querySelector(".page-bar").innerText.includes("2 /") && !document.querySelector(".page-bar select").disabled'])
        check('Admin page two loads different records',first!=evaluate('document.querySelector(".el-table__body tbody tr").innerText'))
        batch(['screenshot',str(OUT/'models-page-two.png')])
        for size in [50,100,1000,10]:
            batch(['scrollintoview','.page-bar'],['select','.page-bar select',str(size)],['wait','--fn',f'!document.querySelector(".page-bar select").disabled && document.querySelectorAll(".el-table__body tbody tr").length===Math.min({size},Number(document.querySelector(".page-bar span").innerText.match(/\d+/)[0]))'])
            check('Admin real page size '+str(size))
        paths=evaluate('performance.getEntriesByType("resource").filter(r=>r.name.includes("/api/admin/lists/models?")).map(r=>new URL(r.name).search)')
        check('Browser sends page and size to backend',any('page=2' in x for x in paths) and all(any('pageSize='+str(n) in x for x in paths) for n in [10,50,100,1000]))
        batch(['open','http://127.0.0.1:5173/requests/handled'],['wait','.flow-search'],['fill','.flow-search',f['flow']],['find','role','button','click','--name','查询','--exact'],['wait','--fn','document.querySelectorAll(".flow-run-row").length===3 && [...document.querySelectorAll(".flow-run-row")].every(r=>r.innerText.includes('+json.dumps(f['flow'])+'))'])
        batch(['screenshot',str(OUT/'handled-pc.png')],['scrollintoview','.flow-run-row'],['click','.flow-run-row'],['wait','.flow-modal'],['click','.route-preview>header button'],['wait','.route-branches'],['screenshot',str(OUT/'route-preview-pc.png')])
        check('Handled graph shows real people, conditional branches and readonly form',evaluate('document.querySelector(".route-steps").innerText.includes("平台管理员") && [...document.querySelectorAll(".flow-modal input")].every(e=>e.disabled) && !document.querySelector("#configured-approval-form button[type=submit]")'))
        batch(['set','viewport','1920','1080'],['screenshot',str(OUT/'route-preview-wide.png')])
        # Preview a new form, without saving or starting any workflow.
        batch(['open','http://127.0.0.1:5173/requests/new'],['wait','.start-choice select'],['wait','--fn','[...document.querySelectorAll(".start-choice option")].some(o=>o.value==='+json.dumps(f['flow'])+')'],['select','.start-choice select',f['flow']],['wait','.route-preview'],['click','.route-preview>header button'],['wait','.route-steps'])
        check('New-form route is unresolved before condition value is entered',evaluate('document.querySelector(".route-preview").innerText.includes("待确定")'))
        batch(['screenshot',str(OUT/'start-preview.png')])
        # Fresh mobile URL shares the existing browser authentication cookie.
        batch(['set','viewport','390','844'],['open','http://127.0.0.1:15175/m/requests/handled'],['wait','.flow-search'],['fill','.flow-search',f['flow']],['find','role','button','click','--name','查询','--exact'],['wait','--fn','document.querySelectorAll(".flow-run-row").length===3 && [...document.querySelectorAll(".flow-run-row")].every(r=>r.innerText.includes('+json.dumps(f['flow'])+'))'],['screenshot',str(OUT/'handled-mobile.png')])
        check('Mobile inbox fits viewport',evaluate('document.documentElement.scrollWidth<=innerWidth'))
        batch(['scrollintoview','.flow-run-row'],['click','.flow-run-row'],['wait','.flow-modal'],['click','.route-preview>header button'],['wait','.route-branches'],['screenshot',str(OUT/'route-preview-mobile.png')])
        check('Mobile graph scrolls locally without page overflow',evaluate('document.documentElement.scrollWidth<=innerWidth && document.querySelector(".flow-modal").getBoundingClientRect().width<=innerWidth'))
        # Six nested menus; real pointer movement is in workflow_nested_drag.py.
        parent=None;tag='层级验收'+uuid.uuid4().hex[:5]
        for i in range(6):
            r=call(a,'POST','/api/admin/menus',json=dict(name=tag+str(i),kind='SIDE_MENU' if parent else 'TOP_MENU',parentId=parent,pageKey='workspace',icon='grid',sortOrder=0,enabled=True,minLevel=0,description='V23 浏览器临时菜单'))
            assert r.status_code==200,r.text
            parent=r.json()['id'];menus.append(parent)
        leaf=call(a,'GET','/api/admin/menus/'+parent).json()
        batch(['set','viewport','1366','768'],['open','http://127.0.0.1:5173'+leaf['path']],['wait','--fn','document.querySelector("main").innerText.includes('+json.dumps(leaf['name'])+')'])
        check('Portal opens sixth-level page and its ancestors',evaluate('document.querySelector("aside").innerText.includes('+json.dumps(tag+'4')+')'))
        batch(['screenshot',str(OUT/'nested-portal.png')],['open','http://127.0.0.1:15174/navigation'],['wait','[data-menu-id]'],['fill','input[placeholder="搜索菜单名称或说明"]',tag],['wait','--fn','document.querySelectorAll("[data-menu-id]").length===6'])
        batch(['screenshot',str(OUT/'nested-menu-admin.png')])
        # Select the leaf row's first Element button: 新增下级.
        batch(['scrollintoview','tr:has([data-menu-id="'+menus[-1]+'"])'],['click','tr:has([data-menu-id="'+menus[-1]+'"]) .el-button'],['wait','.el-dialog'])
        check('Leaf menu can add another child',evaluate('document.querySelector(".el-dialog").innerText.includes('+json.dumps(tag+'5')+')'))
        batch(['screenshot',str(OUT/'add-submenu.png')])
    finally:
        for id in reversed(menus):
            m=call(a,'GET','/api/admin/menus/'+id).json();r=call(a,'DELETE','/api/admin/menus/'+id,params={'version':m['version']});assert r.status_code==200,r.text
        (OUT/'browser.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
