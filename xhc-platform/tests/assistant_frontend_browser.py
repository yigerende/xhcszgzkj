"""Bounded assistant UI acceptance through agent-browser. No business fixture writes."""
import json,subprocess,tempfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/verification/assistant-frontend';OUT.mkdir(parents=True,exist_ok=True)
EXE=Path(r'C:\Users\Administrator\AppData\Roaming\npm\node_modules\agent-browser\bin\agent-browser-win32-x64.exe')
SESSION='xhc_assistant_frontend'
checks=[];transcript=[]
def batch(commands):
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  proc=subprocess.run([str(EXE),'--session',SESSION,'batch','--bail','--json'],input=json.dumps(commands).encode(),stdout=out,stderr=err,timeout=60)
  out.seek(0);raw=out.read().decode('utf-8','replace');err.seek(0);error=err.read().decode('utf-8','replace')
 try:data=json.loads(raw)
 except:raise RuntimeError('Browser command returned invalid JSON '+error[:200])
 for x in data:
  if x['command'][0]!='fill':transcript.append(x)
  if not x['success']:raise RuntimeError(str(x))
 return data

def ev(script):return batch([['eval',script]])[-1]['result']['result']
def check(name,expression):
 ok=bool(ev(expression));checks.append(dict(name=name,passed=ok));save();print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

def save():
 OUT.joinpath('browser-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
 OUT.joinpath('browser-transcript.json').write_text(json.dumps(transcript,ensure_ascii=False,indent=2),'utf-8')

def click(selector,wait=None):
 q=json.dumps(selector)
 cmds=[['eval',f'document.querySelector({q}).scrollIntoView({{block:"center",behavior:"instant"}})'],['wait','--fn',f'(()=>{{let e=document.querySelector({q}),r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}})()'],['click',selector]]
 if wait:cmds.append(['wait',wait])
 return batch(cmds)

def shot(name):batch([['screenshot',str(OUT/name)]])
def login(base,user='admin'):
 batch([['open',base],['wait','input[type=password]']])
 secret=json.loads((ROOT/'.local/credentials.json').read_text('utf-8'))[user]
 batch([['fill','input[autocomplete=username]',user],['fill','input[type=password]',secret],['click','.assistant-login-card button'],['wait','.shell,.client-denied']])
def main():
 batch([['open','http://127.0.0.1:15179/assistant'],['wait','.shell']])
 check('Live company identity and explicit example state','document.querySelector(".account b").textContent.length>0&&document.querySelector(".surface-notice").textContent.includes("示例")')
 for w,h in [(1366,768),(1440,960),(1920,1080)]:
  batch([['set','viewport',str(w),str(h)]])
  check('PC width '+str(w)+' no overflow','document.documentElement.scrollWidth<=innerWidth')
 batch([['set','viewport','1440','960']]);shot('desktop-home.png')
 click('.history-item:first-of-type','.task-view')
 check('Task opens with result pane','!!document.querySelector(".paper")')
 click('.confirmation .primary')
 check('Confirmation never claims a real business write','document.querySelector(".confirmed").textContent.includes("没有创建单据")')
 click('.result-tabs button:nth-child(2)')
 check('Sources carry disconnected labels','document.querySelector(".result-content").textContent.includes("未读取真实业务")')
 click('.result-tabs button:nth-child(3)')
 check('Execution trail is explicitly a fixture','document.querySelector(".result-content").textContent.includes("不是真实执行审计")')
 click('.result-tabs button:first-child');shot('desktop-task.png')
 before=ev('document.querySelector(".results").offsetWidth')
 batch([['focus','.resizer'],['press','ArrowLeft']])
 check('Keyboard resizing changes result width',f'document.querySelector(".results").offsetWidth>{before}')
 click('.composer .pill.tinted')
 check('Existing task cannot silently migrate','document.querySelector(".toast").textContent.includes("更换位置请新建任务")')
 click('.new-task','.home');click('.expert-card:nth-child(2)')
 check('Expert fills composer without sending','document.querySelector("textarea").value.includes("PD20W")&&!document.querySelector(".task-view")')
 payload='<img src=x onerror="window.__assistantInjection=true">'
 batch([['fill','textarea',payload]]);click('.send','.task-view')
 check('User input is text escaped','!window.__assistantInjection&&!document.querySelector(".user-bubble img")&&document.querySelector(".user-bubble").textContent.includes("<img")')
 batch([['fill','textarea','补充说明，仅本页']]);click('.send')
 check('Follow-up remains local and honest','document.querySelector(".chat-body").textContent.includes("补充要求已留在本页")')
 click('.nav-item:nth-child(2)','.library');batch([['fill','.workspace-search','不存在的专家']])
 check('Expert search empty state','!!document.querySelector(".empty-search")')
 click('.nav-item:nth-child(3)','.recent-list');batch([['fill','.workspace-search','库存']])
 check('Artifact search filters fixtures','document.querySelectorAll(".library .recent-row").length===1')
 click('.nav-item:nth-child(4)','.device-empty')
 check('No invented live devices','document.querySelector(".device-empty").textContent.includes("还没有绑定")')
 click('.top-actions button[aria-label="打开个人设置"]','dialog[open]')
 click('dialog input[type=checkbox]')
 check('Motion setting applies to workspace','document.querySelector(".shell").classList.contains("still")')
 click('dialog [aria-label="关闭窗口"]')
 check('Dialog returns focus to opener','document.activeElement.getAttribute("aria-label")==="打开个人设置"')
 check('No browser persistence','localStorage.length===0&&sessionStorage.length===0')
 click('.download-entry','dialog[open]')
 check('Download center has no fabricated installer','document.querySelector(".downloads").textContent.includes("尚未打包")&&document.querySelectorAll(".downloads button:disabled").length===2&&!document.querySelector(".downloads a[download]")')
 shot('download-center.png');click('dialog [aria-label="关闭窗口"]')
 batch([['open','http://127.0.0.1:15180/m/assistant'],['wait','.shell'],['set','viewport','390','844']]);shot('mobile-home.png')
 for w in [320,360,390,414]:
  batch([['set','viewport',str(w),'844']])
  check('Mobile width '+str(w)+' layout and touch area','document.documentElement.scrollWidth<=innerWidth&&document.querySelector(".send").getBoundingClientRect().height>=44&&!document.querySelector(".sidebar").contains(document.activeElement)')
 batch([['set','viewport','390','844']]);click('.recent-row:first-child','.task-view')
 check('Mobile task does not auto-open result','!document.querySelector(".results")');shot('mobile-task.png')
 click('.mobile-taskbar button','.results')
 check('Mobile result uses full screen','Math.abs(document.querySelector(".results").getBoundingClientRect().width-innerWidth)<2');shot('mobile-result.png')
 click('.result-head button');click('.mobile-menu')
 check('Mobile task drawer focuses within navigation','document.querySelector(".sidebar").contains(document.activeElement)&&document.querySelector("main").inert')
 batch([['press','Escape']]);check('Escape restores navigation focus','!document.querySelector(".menu-open")&&document.activeElement.classList.contains("mobile-menu")')
 click('.top-actions button[aria-label="打开个人设置"]','dialog[open]');shot('mobile-settings.png');click('dialog [aria-label="关闭窗口"]')
 batch([['open','http://127.0.0.1:15175/m/'],['wait','.m-header']])
 for w in [320,360,390,414]:
  batch([['set','viewport',str(w),'844']])
  check('Employee H5 top dynamic entry '+str(w),'!!document.querySelector(".m-assistant-entry .animated")&&document.documentElement.scrollWidth<=innerWidth&&document.querySelector(".m-assistant-entry").getBoundingClientRect().width>=44')
 shot('employee-mobile-entry.png');click('.m-assistant-entry','.shell')
 check('Employee mobile icon opens standalone mobile','location.port==="15180"&&location.pathname==="/m/assistant"')
 batch([['open','http://127.0.0.1:5173/'],['wait','.assistant-system-entry'],['set','viewport','1440','960']])
 check('PC authorized icon points to standalone app','document.querySelector(".assistant-system-entry").href==="http://127.0.0.1:15179/assistant"&&document.querySelector(".assistant-system-entry").target==="_blank"')
 batch([['open','http://127.0.0.1:5173/assistant'],['wait','--url','**/15179/assistant']]) if False else None
 batch([['open','http://127.0.0.1:5173/assistant'],['wait','.shell']])
 check('Legacy PC path redirects compatibly','location.port==="15179"')
 batch([['open','http://127.0.0.1:15174/agent'],['wait','.agent-admin']]);shot('admin-experts.png')
 check('Admin explicitly shows temporary configuration','document.querySelector(".agent-draft-notice").textContent.includes("尚未保存服务端")')
 for i,name in enumerate(['专家','技能','模型','审计','容量','设备'],1):
  click(f'.agent-tabs button:nth-child({i})')
  check('Admin tab '+name,'document.querySelector(".agent-content").textContent.length>30')
  if i==3:check('Model form does not collect credentials','!document.querySelector(".agent-admin input[type=password]")')
 click('.agent-tabs button:first-child');click('.agent-expert-card:first-child footer button','.el-dialog')
 check('Expert configuration opens','document.querySelector(".el-dialog").textContent.includes("范围名称")')
 # Dialog changes are isolated until its draft action is pressed.
 before=ev('document.querySelector(".agent-expert-card h3").textContent')
 batch([['fill','.el-dialog .el-form-item:first-child input','仅测试草稿取消']]);click('.el-dialog__footer button:first-child')
 check('Cancel leaves configuration unchanged','document.querySelector(".agent-expert-card h3").textContent==='+json.dumps(before))
 click('.agent-tabs button:nth-child(3)');shot('admin-models.png')
 batch([['open','http://127.0.0.1:15179/assistant'],['wait','.shell']]);click('.top-actions button[aria-label="打开个人设置"]','dialog[open]');click('.setting-row .btn','input[type=password]')
 check('Logout clears task workspace','!document.querySelector(".shell")&&!document.querySelector(".user-bubble")')
 click('.login-download','dialog[open]')
 check('Unauthenticated page offers download info only','!!document.querySelector(".downloads")&&!document.querySelector(".shell")');click('dialog [aria-label="关闭窗口"]')
 login('http://127.0.0.1:15180/m/assistant')
 check('Same account can log into mobile directly','!!document.querySelector(".mobile-ui")')
 batch([['errors']]);save()
 print('Completed',len(checks),'checks',flush=True)
if __name__=='__main__':
 try:main()
 finally:save()
