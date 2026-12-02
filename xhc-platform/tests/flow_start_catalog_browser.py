"""Real browser: classification, popup, deep link, dirty guard, submit and H5. Local fixture cleanup."""
import json, os, subprocess, tempfile, uuid
from pathlib import Path
from smoke import ROOT, login, call, check, checks, credentials
from fixture_cleanup import FixtureCleanup

OUT=ROOT/'docs/verification/flow-start-catalog'
EXE=Path(os.environ['APPDATA'])/'npm/node_modules/agent-browser/bin/agent-browser-win32-x64.exe'
tag='catui_'+uuid.uuid4().hex[:8];session=tag;a=None;fixture=FixtureCleanup();categories=[];reports=[]

def req(method,path,body=None):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise AssertionError(method+' '+path+' '+str(r.status_code))
 return r.json() if r.content else {}

def b(*commands):
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  p=subprocess.run([str(EXE),'--session',session,'batch','--bail','--json'],input=json.dumps(commands,ensure_ascii=False).encode(),stdout=out,stderr=err,timeout=45)
  out.seek(0);result=out.read().decode()
  if p.returncode:
   err.seek(0);raise AssertionError('Browser failure: '+result+' '+err.read().decode())
  return json.loads(result)

def value(script):return b(['eval',script])[-1]['result']['result']

def main():
 global a
 a=login('admin')
 for kind,parent in [('models',None),('flows',None),('flows',1)]:
  c=req('POST','/admin/engine-categories/'+kind,dict(name=tag+' '+str(len(categories)),description='浏览器验收后清理',sortOrder=9999,parentId=categories[parent][1]['id'] if parent is not None else None));categories.append((kind,c))
 mid=tag+'_model';fid=tag+'_flow';name='目录浏览器申请 '+tag
 schema=dict(titleField='title',fields=[dict(key='title',label='验收标题',type='text',required=True,width=1,options=[])])
 m=req('POST','/admin/models',dict(id=mid,name=name,description='临时验收',categoryId=categories[0][1]['id'],schema=schema));fixture.register('models',mid)
 req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
 definition=dict(modelId=mid,modelVersion=1,nodes=[dict(id='nreview',name='审批',approver=dict(type='USER',id='admin',includeDescendants=False),approverPolicy=dict(self='ALLOW'),fields={'title':'READ'},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 f=req('POST','/admin/flow-designs',dict(id=fid,name=name,categoryId=categories[2][1]['id'],definition=definition));fixture.register('flows',fid)
 req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=f['version']))
 b(['open','http://127.0.0.1:5173/requests/new'],['set','viewport','1440','1000'],['wait','#username'],['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'],['wait','--fn',"!!document.querySelector('[aria-label=顶部模块]')"])
 b(['open','http://127.0.0.1:5173/requests/new'],['wait','.fc-card'],['fill','input[aria-label="搜索流程或分类"]',tag],['wait','a[href$="'+fid+'"]'])
 check('Directory uses category cards without a tree',not value("!!document.querySelector('.fc-sidebar,.fc-mobile-filter')"))
 check('Directory has no horizontal overflow',not value('document.documentElement.scrollWidth>innerWidth'))
 b(['click','.fc-card a'],['set','viewport','1440','1000'],['wait','.start-sheet'])
 check('Click opened new tab',len(b(['tab','list'])[-1]['result']['tabs'])==2)
 check('Application hides directory and foundation buttons',not value("[...document.querySelectorAll('button')].some(x=>['业务审批','基础事项','基础事项申请','返回流程目录'].includes(x.textContent.trim()))"))
 check('Chosen flow loaded without selector',value('location.search')=='?flow='+fid and not value("!!document.querySelector('.start-choice')"))
 b(['reload'],['wait','.start-sheet'])
 check('Deep-link refresh retains chosen form',value("document.querySelector('.flow-start h2').textContent")==name)
 b(['fill','.start-sheet input[type="text"]',tag],['click','.ep-portal-brand'],['wait','.el-message-box'])
 check('Unsaved form asks before leaving',value("document.querySelector('.el-message-box').textContent.includes('未保存')"))
 b(['click','.el-message-box__btns button:first-child'],['wait','--fn',"!document.querySelector('.el-message-box')?.checkVisibility()"])
 check('Cancel keeps typed value',value("document.querySelector('.start-sheet input[type=text]').value")==tag)
 b(['eval',"document.querySelector('.flow-start button[type=submit]').scrollIntoView({block:'center'});true"],['click','.flow-start button[type=submit]'],['wait','.el-message-box'],['click','.el-message-box__btns button:last-child'],['wait','--fn',"location.search.includes('run=')"])
 check('Successful submission navigates to full run',value('location.pathname')=='/requests')
 b(['tab','0'])
 check('Original directory remains open',value('location.pathname')=='/requests/new' and value('location.search')=='')
 b(['open','http://127.0.0.1:15175/m/requests/new'],['set','viewport','390','844'],['wait','.fc-card'],['fill','input[aria-label="搜索流程或分类"]',tag],['wait','a[href$="'+fid+'"]'])
 check('H5 directory has cards without a category switch',not value("!!document.querySelector('.fc-mobile-filter')"))
 check('H5 no horizontal overflow',not value('document.documentElement.scrollWidth>innerWidth'))
 b(['screenshot',str(OUT/'mobile-category-fixture.png')],['click','.fc-card a'],['wait','.start-sheet'])
 check('H5 application hides directory and foundation buttons',not value("[...document.querySelectorAll('button')].some(x=>['业务审批','基础事项','基础事项申请','返回流程目录'].includes(x.textContent.trim()))"))
 check('H5 uses same tab full page',len(b(['tab','list'])[-1]['result']['tabs'])==2 and value('location.pathname')=='/m/requests/new')
 b(['screenshot',str(OUT/'mobile-application-fixture.png')])

if __name__=='__main__':
 OUT.mkdir(parents=True,exist_ok=True)
 try:main()
 finally:
  try:b(['close'])
  finally:
   try:fixture.cleanup()
   finally:
    if a:
     for kind,c in reversed(categories):
      current=req('GET','/admin/engine-categories/'+kind+'/'+c['id'])
      req('DELETE','/admin/engine-categories/'+kind+'/'+c['id']+'?version='+str(current['version']))
    (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,measurements=reports,fixtureId=fixture.id),ensure_ascii=False,indent=2),'utf-8')
