import json,sys
from pathlib import Path
import assistant_frontend_browser as b

def main():
 b.checks=[];b.transcript=[]
 def save():
  b.OUT.joinpath('additional-checks.json').write_text(json.dumps(b.checks,ensure_ascii=False,indent=2),'utf-8')
  b.OUT.joinpath('additional-transcript.json').write_text(json.dumps(b.transcript,ensure_ascii=False,indent=2),'utf-8')
 b.save=save
 b.batch([['open','http://127.0.0.1:15179/assistant'],['wait','.shell'],['set','viewport','1440','960']])
 b.batch([['open','http://127.0.0.1:15179/assistant?view=task&task=__proto__'],['wait','.task-view']])
 b.check('Prototype property query falls back to known task','document.querySelector(".top-title").textContent.includes("PD20W")')
 # Permission loss is simulated only in this browser response; no grant is changed on the server.
 b.ev("""(async()=>{const original=window.fetch.bind(window);const user=await original('/api/auth/me').then(r=>r.json());window.__originalFetch=original;window.fetch=(input,init)=>String(input).includes('/api/auth/navigation')?Promise.resolve(new Response(JSON.stringify({user:{...user,menus:[],permissions:[]}}),{status:403,headers:{'Content-Type':'application/json'}})):original(input,init);return true})()""")
 b.click('.new-task','.client-denied')
 b.check('Simulated live revocation removes workspace','!document.querySelector(".shell")&&!document.querySelector(".user-bubble")')
 b.batch([['open','http://127.0.0.1:15179/assistant'],['wait','.shell']])
 # Session expiry on navigation must unmount all in-memory task content.
 b.ev("""(()=>{const original=window.fetch.bind(window);window.fetch=(input,init)=>String(input).includes('/api/auth/navigation')?Promise.resolve(new Response('{}',{status:401,headers:{'Content-Type':'application/json'}})):original(input,init);return true})()""")
 b.click('.nav-item:nth-child(2)','input[type=password]')
 b.check('Simulated expiry returns login and clears workspace','!document.querySelector(".shell")&&!!document.querySelector(".assistant-login-card")')
 b.batch([['open','http://127.0.0.1:15179/assistant'],['wait','.shell']])
 # Check a real ordinary employee using existing credentials; never add grants for testing.
 b.click('.top-actions button[aria-label="打开个人设置"]','dialog[open]');b.click('.setting-row .btn','input[type=password]')
 b.login('http://127.0.0.1:15179/assistant','employee')
 permitted=b.ev('!!document.querySelector(".shell")')
 b.check('Ordinary employee gets actual current grant result','!!document.querySelector(".shell,.client-denied")')
 if permitted:
  b.check('Employee identity is current','document.querySelector(".account b").textContent.length>0')
  b.click('.top-actions button[aria-label="打开个人设置"]','dialog[open]');b.click('.setting-row .btn','input[type=password]')
 else:b.click('.client-denied button:last-child','input[type=password]')
 b.login('http://127.0.0.1:15179/assistant')
 # No task/config endpoints should be contacted by frontend sample interactions.
 b.ev('window.__apiEvents=[];window.__fetch=window.fetch.bind(window);window.fetch=(input,init)=>{window.__apiEvents.push({path:String(input),method:init?.method||"GET"});return window.__fetch(input,init)};true')
 b.click('.history-item:first-of-type','.task-view');b.click('.confirmation .primary')
 b.check('Example confirmation calls no business write API','window.__apiEvents.every(x=>x.path.includes("/auth/")||x.path.includes("/activity/")||x.path.includes("/branding"))')
 b.ev('window.__idleCount=window.__apiEvents.length;true');b.batch([['wait','1500']])
 b.check('No recurring task polling while idle','window.__apiEvents.length===window.__idleCount')
 b.batch([['open','http://127.0.0.1:15174/agent'],['wait','.agent-admin']]);b.click('.agent-tabs button:nth-child(3)')
 b.batch([['fill','.agent-form-grid .el-form-item:nth-child(3) input','http://unsafe.example/v1?key=test']]);b.click('.agent-head-actions .el-button--primary')
 b.check('Invalid model address cannot apply draft','document.querySelector(".agent-admin .el-alert--error").textContent.includes("HTTPS")')
 b.batch([['fill','.agent-form-grid .el-form-item:nth-child(3) input','https://model.example.com/v1']]);b.click('.agent-head-actions .el-button--primary')
 b.check('Applying draft explicitly says it is not persisted','document.body.textContent.includes("未保存服务端或下发权限")')
 b.batch([['reload'],['wait','.agent-admin']]);b.click('.agent-tabs button:nth-child(3)')
 b.check('Admin draft resets on reload','document.querySelector(".agent-form-grid .el-form-item:nth-child(3) input").value===""')
 # Offline blueprint: native DOM, no embedded application or network data.
 plan=(b.ROOT.parent/'方案/芯华超Agent-云端与员工电脑完整建设方案.html').resolve().as_uri()
 b.batch([['open',plan],['set','viewport','1440','960']]);b.shot('architecture-plan.png')
 b.check('Blueprint contains all 13 sections','document.querySelectorAll(".section").length===13')
 b.click('[data-scene=local]')
 b.check('Local architecture scenario switches','!document.querySelector("#scene-local").hidden&&document.querySelector("#scene-cloud").hidden')
 b.batch([['focus','[data-scene=local]'],['press','ArrowRight']])
 b.check('Blueprint tabs support keyboard','document.querySelector("[data-scene=business]").getAttribute("aria-selected")==="true"')
 b.check('Blueprint has no external resources or storage','performance.getEntriesByType("resource").every(r=>!r.name.startsWith("http"))&&localStorage.length===0&&sessionStorage.length===0')
 for w in [320,390,768,1440]:
  b.batch([['set','viewport',str(w),'900']]);b.check('Blueprint no page overflow '+str(w),'document.documentElement.scrollWidth<=innerWidth')
 b.batch([['set','viewport','390','844'],['eval','scrollTo(0,0)']]);b.shot('architecture-plan-mobile.png')
 b.batch([['errors']]);save();print('Completed additional checks:',len(b.checks),flush=True)
if __name__=='__main__':main()
