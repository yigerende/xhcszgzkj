from pathlib import Path
import json, sys, time, base64
import websocket

OUT=Path(__file__).parent
ws=websocket.create_connection(sys.argv[1], suppress_origin=True, timeout=25)
seq=0
session=None
checks=[]
def call(method, params=None, target=True):
    global seq
    seq+=1
    message={'id':seq,'method':method,'params':params or {}}
    if target and session: message['sessionId']=session
    ws.send(json.dumps(message))
    while True:
        result=json.loads(ws.recv())
        if result.get('id')==seq:
            if 'error' in result: raise RuntimeError(result['error'])
            return result.get('result',{})
targets=call('Target.getTargets',target=False)['targetInfos']
page=next(t for t in targets if t['type']=='page' and t['url'].startswith('file:///D:'))
session=call('Target.attachToTarget',{'targetId':page['targetId'],'flatten':True},target=False)['sessionId']
def js(code):
    r=call('Runtime.evaluate',{'expression':code,'awaitPromise':True,'returnByValue':True})
    if 'exceptionDetails' in r: raise RuntimeError(r['exceptionDetails'])
    return r.get('result',{}).get('value')
def check(name,condition):
    value=js(condition)
    checks.append({'name':name,'passed':bool(value)})
    if not value: raise AssertionError(name)
def click(selector): js('document.querySelector('+json.dumps(selector)+').click()')
def fill(selector,value,change=False):
    js('(function(){const el=document.querySelector('+json.dumps(selector)+');el.value='+json.dumps(str(value))+';el.dispatchEvent(new Event("input",{bubbles:true}));'+('el.dispatchEvent(new Event("change",{bubbles:true}));' if change else '')+'})()')
def route(name):
    js('(async()=>{location.hash='+json.dumps(name)+';await new Promise(r=>setTimeout(r,80));})()')
def shot(name):
    js('document.querySelector("#toast-region").replaceChildren()')
    time.sleep(.25)
    js('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
    data=call('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False})
    (OUT/name).write_bytes(base64.b64decode(data['data']))
call('Page.reload')
time.sleep(.7)
call('Emulation.setDeviceMetricsOverride',{'width':1440,'height':1050,'deviceScaleFactor':1,'mobile':False})
js('window.__qaErrors=[];window.addEventListener("error",e=>window.__qaErrors.push(e.message));window.addEventListener("unhandledrejection",e=>window.__qaErrors.push(String(e.reason)));')
click('[data-action="profile"]');click('[data-action="reset-confirm"]');click('[data-action="reset"]');time.sleep(.1)
for name in ['dashboard','workflows','crm','projects','performance','analytics','designer','modeler','organization']:
    route(name)
    check('desktop page '+name,'document.querySelector("h1") && document.documentElement.scrollWidth <= innerWidth')
    if name in ['designer','modeler','organization']: shot('prototype-'+name+'.png')

route('crm');click('[data-action="quote-new"]')
fill('#quote-customer','恒星智控（示例）');fill('#quote-product','QA 控制模组');fill('#quote-qty','200');fill('#quote-price','350')
check('quote calculation','document.querySelector("#quote-total").textContent.includes("70,000.00")')
js('document.querySelector("#quote-form").requestSubmit()');time.sleep(.1)
check('quote submits into tasks',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).tasks[0].amount===70000")
route('workflows');click('tbody [data-action="task"]')
shot('prototype-approval.png')
fill('#approval-comment','演示核验通过');click('[data-action="task-approve"]')
check('approval updates linked quote',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).quotes[0].status==='已批准'")
click('tbody [data-action="task"]');click('[data-action="task-reject"]')
check('reject needs reason','!!document.querySelector(".error-message")')
fill('#approval-comment','请补充报价依据');click('[data-action="task-reject"]')
check('reject updates task and quote',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).quotes.find(q=>q.id==='BJ-20261019-01').status==='已退回'")

route('modeler');click('[data-action="add-field"][data-type="number"]');fill('#field-label','测试批次数量',True);click('[data-action="field-required"]')
check('draft does not change published schema',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).publishedFields===null")
click('[data-action="form-preview"]');click('[data-action="preview-device"][data-value="mobile"]')
check('mobile form preview','!!document.querySelector(".device-frame.mobile") && !document.querySelector("#preview-form").checkValidity()')
click('[data-action="close"]');click('[data-action="form-publish"]');click('[data-action="form-publish-confirm"]')
check('form release keeps immutable snapshot',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).publishedFields.length===7 && JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).formVersion===3")
route('workflows');click('[data-action="new-request"]');click('[data-action="request-type"][data-type="样机借用"]')
check('new request uses published field','document.querySelector("#request-form").textContent.includes("测试批次数量")')
fill('#request-title','QA 样机验证申请');fill('#f_reason','验证申请与审批闭环');fill('#f_customer','远景电子（示例）');fill('#f_borrow_date','2026-10-20');fill('#f_return_date','2026-10-19');fill('#f_items','QA-S1 控制模组')
js("document.querySelector('#request-form input[name^=\"f_field-\"]').value=2")
js('document.querySelector("#request-form").requestSubmit()')
check('invalid date range blocked','document.querySelector(".error-message").textContent.includes("不能早于")')
fill('#f_return_date','2026-10-28');js('document.querySelector("#request-form").requestSubmit()');time.sleep(.1)
check('request retained its form version',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).tasks[0].formVersion===3 && JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).tasks[0].businessDetails.length===7")

route('designer');click('[data-action="condition-edit"]');fill('#condition-amount','10000');js('document.querySelector("#condition-form").requestSubmit()');click('[data-action="flow-simulate"]');fill('#simulation-amount','5000');click('[data-action="simulate-run"]')
check('conditional branch low amount','!document.querySelector("#simulation-result .milestones").textContent.includes("经营负责人加审")')
fill('#simulation-amount','20000');click('[data-action="simulate-run"]')
check('conditional branch high amount','document.querySelector("#simulation-result .milestones").textContent.includes("经营负责人加审")')
click('[data-action="close"]');click('[data-action="add-node"][data-id="manager"]');fill('#new-node-name','技术负责人确认');js('document.querySelector("#node-form").requestSubmit()')
check('insert approval node',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).nodes.length===5")
click('[data-action="flow-publish"]');click('[data-action="flow-publish-confirm"]')
check('flow release snapshot',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).publishedFlow.nodes.length===5")

route('organization');click('[data-action="org-tab"][data-value="roles"]');click('[data-action="role"][data-value="research"]');click('[data-permission="1:1"]')
check('permission edits not persisted before save',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).roles.research.permissions[1][1]===false")
click('[data-action="save-role"]');check('permission save persisted',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).roles.research.permissions[1][1]===true")
click('[data-action="permission-preview"]');check('permission scope preview','document.querySelector("#overlay-panel").textContent.includes("字段隐藏")');click('[data-action="close"]')
shot('prototype-permissions.png')
click('[data-action="employee-add"]');fill('#employee-name','测试成员');fill('#employee-id','XHC003');fill('#employee-job','测试工程师');js('document.querySelector("#employee-form").requestSubmit()')
check('duplicate employee ID blocked','document.querySelector(".error-message").textContent.includes("工号已存在")')
fill('#employee-id','XHC-QA');js('document.querySelector("#employee-form").requestSubmit()')
check('new employee is unprivileged',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).extraEmployees[0].role==='待授权'")
click('[data-action="search"]');fill('#global-query','测试成员');check('global search indexes new employee','document.querySelector("#search-results").textContent.includes("测试成员")');click('[data-action="close"]')
click('[data-action="agent"]');time.sleep(.1);click('[data-action="agent-prompt"][data-text="帮我汇总待办事项"]');check('agent uses live demo tasks','document.querySelector("#chat-messages").textContent.includes("QA 样机验证申请")');click('[data-action="aw-back"]');time.sleep(.1)
check('dialogs release inert and scroll lock','!document.querySelector(".app-shell").inert && document.body.style.overflow===""')

route('performance');click('[data-action="performance-review"][data-id="XHC004"]');fill('#performance-0','100');fill('#performance-1','90');fill('#performance-2','80')
check('performance weighted score','document.querySelector("#performance-score").textContent==="92.5"')
fill('#performance-comment','已核对项目交付与协作记录。');js('document.querySelector("#performance-form").requestSubmit()')
check('performance confirmation saved',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).performance['2026-09'].find(p=>p.id==='XHC004').confirmed")
click('[data-action="performance-review"][data-id="XHC004"]');check('confirmed result readonly','document.querySelector("#performance-0").readOnly');click('[data-action="close"]')
shot('prototype-performance.png')

call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
for name in ['dashboard','workflows','crm','projects','performance','analytics','designer','modeler','organization']:
    route(name)
    check('mobile no viewport overflow '+name,'document.documentElement.scrollWidth <= innerWidth')
    if name in ['dashboard','modeler']:shot('prototype-mobile-'+name+'.png')
click('[data-action="menu"]');check('mobile nav opens','document.body.classList.contains("nav-open")');click('#nav-scrim');check('mobile nav closes','!document.body.classList.contains("nav-open")')
check('no browser runtime errors','window.__qaErrors.length===0')
call('Emulation.setDeviceMetricsOverride',{'width':1440,'height':1050,'deviceScaleFactor':1,'mobile':False})
click('[data-action="profile"]');click('[data-action="reset-confirm"]');click('[data-action="reset"]');time.sleep(.1)
check('reset restores initial data',"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).tasks.filter(t=>t.status==='pending').length===8 && JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).fields.length===6")
js('document.querySelector("#toast-region").replaceChildren()')
shot('prototype-dashboard.png')
(OUT/'prototype-check-results.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'checks':len(checks),'passed':sum(c['passed'] for c in checks),'screenshots':len(list(OUT.glob('prototype-*.png')))},ensure_ascii=False))
ws.close()
