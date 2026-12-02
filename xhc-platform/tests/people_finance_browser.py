"""Local role-based real-browser navigation probe; temporary users are always disabled."""
import json, os, secrets, subprocess, tempfile, uuid
from pathlib import Path
from smoke import ROOT, login, call

EXE=Path(os.environ['APPDATA'])/'npm/node_modules/agent-browser/bin/agent-browser-win32-x64.exe'
OUT=ROOT/'docs/verification/people-finance-continuity'
tag='pfui_'+uuid.uuid4().hex[:8]
a=None;users=[];reports=[];sessions=[]

def req(method,path,body=None):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise AssertionError(method+' '+path+' '+str(r.status_code))
 return r.json() if r.content else {}

def b(session,commands):
 # stdin keeps temporary credentials out of process arguments and test logs.
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  p=subprocess.run([str(EXE),'--session',session,'batch','--bail','--json'],input=json.dumps(commands,ensure_ascii=False).encode('utf-8'),stdout=out,stderr=err,timeout=40)
  out.seek(0);text=out.read().decode('utf-8')
  if p.returncode:raise AssertionError('Browser command failed; role='+session)
  return text

def main():
 global a
 a=login('admin')
 for role,start,targets in [
  ('EMPLOYEE','/ledger/hr_profile',['/ledger/hr_contract','/ledger/hr_profile']),
  ('HR_OPERATOR','/model-view/hr_profile/main',['/model-view/hr_contract/main','/model-view/hr_profile/main']),
  ('PAYROLL_OPERATOR','/ledger/pay_batch',['/ledger/pay_calculation','/ledger/pay_standard'])]:
  name=tag+'_'+role.lower();password=secrets.token_urlsafe(20);session=name
  req('POST','/admin/users',dict(username=name,displayName='页面验收 '+role,orgId='example',securityLevel=30,roles=['EMPLOYEE']+([] if role=='EMPLOYEE' else [role]),positions=[],password=password));users.append(name);sessions.append(session)
  b(session,[['open','http://127.0.0.1:5173/'],['set','viewport','1440','900'],['wait','#username'],['fill','#username',name],['fill','#password',password],['click','.xhc-login-submit'],['wait','--fn',"!!document.querySelector('[aria-label=顶部模块]')"]])
  b(session,[['open','http://127.0.0.1:5173'+start],['wait','--fn',"!!document.querySelector('.mw-heading button:not([disabled])') && !document.querySelector('.mw-error')"]])
  for target in targets:
   selector='a[href="'+target+'"]'
   # Observe only rendered DOM; do not access Vue state or replace application APIs.
   script="""(()=>{const link=document.querySelector(SELECTOR);if(!link)throw Error('Missing menu');link.scrollIntoView({block:'center'});window.navProbe={target:TARGET};document.addEventListener('click',function begin(e){if(!e.target.closest(SELECTOR))return;document.removeEventListener('click',begin,true);const start=performance.now();function scan(){const main=document.querySelector('#content');if(!navProbe.feedbackMs&&main?.getAttribute('aria-busy')==='true')navProbe.feedbackMs=performance.now()-start;if(location.pathname===TARGET&&main?.getAttribute('aria-busy')!=='true'&&document.querySelector('.mw-heading h1')?.textContent&&!document.querySelector('.mw-heading h1').textContent.includes('正在')&&document.querySelector('.mw-heading button:not([disabled])')&&!document.querySelector('.mw-error')){navProbe.readyMs=performance.now()-start;navProbe.overflow=document.documentElement.scrollWidth>innerWidth;navProbe.done=true;}else if(performance.now()-start>12000){navProbe.error='List not ready';navProbe.done=true;}else requestAnimationFrame(scan);}requestAnimationFrame(scan);},true);return true})()""".replace('SELECTOR',json.dumps(selector)).replace('TARGET',json.dumps(target))
   output=b(session,[['eval',script],['click',selector],['wait','--fn','window.navProbe?.done'],['eval','JSON.stringify(window.navProbe)']])
   measurements=json.loads(json.loads(output)[-1]['result']['result'])
   reports.append(dict(role=role,target=target,result=output,measurements=measurements))
   assert measurements.get('done') and not measurements.get('error') and not measurements.get('overflow') and measurements.get('readyMs',0)>0
  b(session,[['screenshot',str(OUT/(role.lower()+'-1440.png'))]])
  print('Browser completed',role,flush=True)

if __name__=='__main__':
 try:main()
 finally:
  if a:
   existing={u['username']:u for u in req('GET','/admin/users')}
   for name in users:req('PUT','/admin/users/'+name+'/state',dict(version=existing[name]['version'],enabled=False))
  for session in sessions:
   try:b(session,[['close']])
   except Exception:pass
  OUT.mkdir(parents=True,exist_ok=True)
  (OUT/(tag+'.json')).write_text(json.dumps(dict(reports=reports,usersDisabled=users),ensure_ascii=False,indent=2),'utf-8')
