from pathlib import Path
import json, sys, time, base64
import websocket

OUT=Path(__file__).parent
ws=websocket.create_connection(sys.argv[1],suppress_origin=True,timeout=20)
seq=0
session=None
checks=[]
def call(method,params=None,target=True):
    global seq
    seq+=1
    message={'id':seq,'method':method,'params':params or {}}
    if target and session:message['sessionId']=session
    ws.send(json.dumps(message))
    while True:
        r=json.loads(ws.recv())
        if r.get('id')==seq:
            if 'error' in r:raise RuntimeError(r['error'])
            return r.get('result',{})
targets=call('Target.getTargets',target=False)['targetInfos']
page=next(t for t in targets if t['type']=='page' and t['url'].startswith('file:///D:'))
session=call('Target.attachToTarget',{'targetId':page['targetId'],'flatten':True},target=False)['sessionId']
def js(code):
    r=call('Runtime.evaluate',{'expression':code,'awaitPromise':True,'returnByValue':True})
    if 'exceptionDetails' in r:raise RuntimeError(r['exceptionDetails'])
    return r.get('result',{}).get('value')
def check(name,code):
    result=bool(js(code));checks.append({'name':name,'passed':result})
    if not result:raise AssertionError(name)
def click(selector):js('document.querySelector('+json.dumps(selector)+').click()')
def fill(selector,value,change=False):
    js('(function(){const e=document.querySelector('+json.dumps(selector)+');e.value='+json.dumps(value)+';e.dispatchEvent(new Event("input",{bubbles:true}));'+('e.dispatchEvent(new Event("change",{bubbles:true}));' if change else '')+'})()')
def route(page):js('(async()=>{location.hash='+json.dumps(page)+';await new Promise(r=>setTimeout(r,100));})()')
def shot(name):
    js('document.querySelector("#toast-region").replaceChildren()');time.sleep(.25)
    r=call('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False})
    (OUT/name).write_bytes(base64.b64decode(r['data']))
def viewport(width,height,mobile=False):
    call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':mobile});time.sleep(.1)
call('Page.addScriptToEvaluateOnNewDocument',{'source':'window.__awErrors=[];window.addEventListener("error",e=>window.__awErrors.push(e.message));window.addEventListener("unhandledrejection",e=>window.__awErrors.push(String(e.reason)));'})
call('Page.reload');time.sleep(.6)
js('window.__awErrors=[];window.addEventListener("error",e=>window.__awErrors.push(e.message));window.addEventListener("unhandledrejection",e=>window.__awErrors.push(String(e.reason)));')
route('dashboard');viewport(1440,1000)
click('[data-action="profile"]');click('[data-action="reset-confirm"]');click('[data-action="reset"]');time.sleep(.1)
click('[data-action="agent"]');time.sleep(.12)
check('assistant is a full workspace',"location.hash==='#assistant' && document.body.classList.contains('assistant-mode') && getComputedStyle(document.querySelector('.app-shell>.sidebar')).display==='none' && document.querySelector('#overlay').hidden")
check('empty send is disabled','document.querySelector(".aw-send").disabled')
shot('assistant-workspace-desktop.png')
baseline=js("JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations.length")
click('[data-action="aw-fill"][data-text="帮我起草一份报价"]')
check('skill fills draft without sending',f"document.querySelector('#chat-input').value.includes('报价') && JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations.length==={baseline}")
click('[data-action="aw-mode"][data-value="knowledge"]')
check('mode change preserves typed draft',"document.querySelector('#chat-input').value.includes('报价') && document.querySelector('[data-value=knowledge]').getAttribute('aria-selected')==='true'")
click('[data-action="aw-context"]');click('[data-action="aw-add-context"][data-type="customer"]');click('[data-action="close"]')
check('customer context attached','document.querySelector("#aw-contexts").textContent.includes("恒星智控")')
js("const transfer=new DataTransfer();transfer.items.add(new File(['demo'],'产品需求.txt',{type:'text/plain'}));const f=document.querySelector('#aw-file-input');f.files=transfer.files;f.dispatchEvent(new Event('change',{bubbles:true}));")
check('local attachment metadata shown','document.querySelector("#aw-contexts").textContent.includes("产品需求.txt")')
fill('#chat-input','帮我汇总待办事项')
js("document.querySelector('#chat-input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,shiftKey:true}));")
check('shift enter does not submit',f"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations.length==={baseline}")
js("document.querySelector('#chat-input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,isComposing:true}));")
check('IME enter does not submit',f"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations.length==={baseline}")
js("document.querySelector('#chat-input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));")
check('enter creates a persistent task',f"JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations.length==={baseline+1} && !!document.querySelector('.aw-conversation-heading')")
check('reply is linked to current business tasks',"document.querySelector('#chat-messages').textContent.includes('项待办') && document.querySelectorAll('.aw-result-row[data-action=task]').length>0")
check('message retains context metadata',"document.querySelector('.aw-message-context').textContent.includes('恒星智控') && document.querySelector('.aw-message-context').textContent.includes('仅文件名')")
check('attachment file content not stored',"!JSON.stringify(JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations[0]).includes('text/plain')")
shot('assistant-conversation-desktop.png')
conversation=js("JSON.parse(localStorage.getItem('xhc-product-prototype-v1')).agentConversations[0].id")
click('[data-action="task"]');check('business drawer opens over assistant','!document.querySelector("#overlay").hidden && document.querySelector("#overlay-title").textContent.includes("审批")');click('[data-action="close"]')
check('closing business drawer preserves conversation','!!document.querySelector("#chat-messages") && !document.querySelector(".app-shell").inert')
click('[data-action="aw-new"]');check('new task opens clean composer','!!document.querySelector(".aw-home") && document.querySelector("#chat-input").value===""')
click('[data-action="aw-history"][data-id="'+conversation+'"]');check('reopen task restores messages','document.querySelectorAll(".aw-user-message").length===1')
fill('#chat-input','本周有哪些回款要跟进');js("document.querySelector('#chat-form').requestSubmit()")
check('followup adds another turn','document.querySelectorAll(".aw-user-message").length===2 && document.querySelector("#chat-messages").textContent.includes("286,000")')
click('[data-action="aw-rename"][data-id="'+conversation+'"]');fill('#aw-task-title','跟进重点业务事项');js("document.querySelector('#aw-rename-form').requestSubmit()")
check('rename updates title','document.querySelector(".aw-conversation-heading h1").textContent==="跟进重点业务事项"')
click('[data-action="aw-task-search"]');fill('#aw-history-query','跟进重点');check('task history search filters','document.querySelectorAll("#aw-history-results .dialog-list-item").length===1');click('[data-action="aw-history-result"]')
check('search result resumes conversation','document.querySelectorAll(".aw-user-message").length===2')
click('[data-action="aw-library"]');click('[data-action="aw-doc"][data-id="sample"]');click('[data-action="aw-add-doc"]')
check('knowledge document can be attached','document.querySelector("#aw-contexts").textContent.includes("样机借用")')
click('[data-action="aw-skills"]');check('connector states are explicit','document.querySelector("#overlay-panel").textContent.includes("未连接")');click('[data-action="aw-skill"][data-text="帮我整理一份本周经营简报"]')
check('skill selection fills composer','document.querySelector("#chat-input").value.includes("经营简报")')
click('[data-action="aw-back"]');time.sleep(.1);check('return restores business shell',"location.hash==='#dashboard' && !document.body.classList.contains('assistant-mode')")
check('no runtime errors before reload','window.__awErrors.length===0')
call('Page.reload');time.sleep(.5)
js('window.__awErrors=[];window.addEventListener("error",e=>window.__awErrors.push(e.message));window.addEventListener("unhandledrejection",e=>window.__awErrors.push(String(e.reason)));')
click('[data-action="agent"]');time.sleep(.1);click('[data-action="aw-history"][data-id="'+conversation+'"]')
check('task history survives refresh','document.querySelectorAll(".aw-user-message").length===2 && document.querySelector(".aw-conversation-heading h1").textContent.includes("跟进重点")')

for width,height in [(900,950),(760,900),(390,844)]:
    viewport(width,height,width<700)
    check('conversation fits '+str(width),'document.documentElement.scrollWidth <= innerWidth && document.querySelector(".aw-chat-composer").getBoundingClientRect().bottom <= innerHeight+1')
    if width==390:shot('assistant-conversation-mobile.png')
    click('[data-action="aw-new"]')
    check('home fits '+str(width),'document.documentElement.scrollWidth <= innerWidth')
    if width==390:shot('assistant-workspace-mobile.png')
    if width!=390:click('[data-action="aw-history"][data-id="'+conversation+'"]')
check('mobile hidden sidebar is not focusable','document.querySelector("#aw-sidebar").inert')
click('[data-action="aw-menu"]');check('mobile task navigation opens',"document.body.classList.contains('aw-sidebar-open') && !document.querySelector('#aw-sidebar').inert && document.querySelector('.aw-main').inert")
js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));")
check('mobile escape restores content',"!document.body.classList.contains('aw-sidebar-open') && !document.querySelector('.aw-main').inert")
check('no assistant runtime errors','window.__awErrors.length===0')
viewport(1440,1000)
# Restore the local test browser to initial business data and assistant home.
click('[data-action="profile"]');click('[data-action="reset-confirm"]');click('[data-action="reset"]');time.sleep(.1);click('[data-action="agent"]');time.sleep(.1)
shot('assistant-workspace-desktop.png')
(OUT/'assistant-check-results.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'checks':len(checks),'passed':sum(x['passed'] for x in checks)},ensure_ascii=False))
ws.close()
