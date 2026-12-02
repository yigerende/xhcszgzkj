"""Read-only real iframe and mobile navigation acceptance. No business mutations."""
import json,time
import mobile_business_browser as b

b.session='mobile_preview_acceptance'
def snap():return b.b(['snapshot','-i'])[-1]['result']
def named(name,last=False):
 refs=[k for k,v in snap()['refs'].items() if v['name']==name]
 return '@'+refs[-1 if last else 0]
def until(predicate):
 for _ in range(35):
  result=snap()
  if predicate(result):return result
  time.sleep(.15)
 raise AssertionError('Preview did not reach expected visible state')
def main():
 b.b(['set','viewport','1440','1050'])
 b.enter('http://127.0.0.1:15174/mobile-preview','.mp-device iframe')
 until(lambda s:'返回工作台' in s['snapshot'])
 for i,width in [(1,360),(3,414),(2,390)]:
  b.b(['click',f'.mp-devices button:nth-child({i})'])
  b.check('Actual embedded viewport width '+str(width),b.val("document.querySelector('iframe').clientWidth")==width)
 b.val("document.querySelector('iframe').dataset.instance='retained';true")
 b.b(['click','.mp-orientation button'])
 b.check('Rotation preserves active iframe and form state',b.val("document.querySelector('iframe').clientWidth===844&&document.querySelector('iframe').dataset.instance==='retained'"))
 b.b(['click','.mp-orientation button'])
 b.shot('admin-mobile-preview.png')
 b.b(['frame',named('芯华超移动工作空间实时预览')])
 b.check('Embedded mobile has no persistent bottom navigation','移动工作导航' not in snap()['snapshot'])
 b.b(['click',named('打开工作应用')])
 s=until(lambda s:'搜索业务、流程与服务' in s['snapshot'])
 b.check('Application directory uses authorized business groups','研发管理' in s['snapshot'] and '财务管理' in s['snapshot'])
 b.shot('mobile-app-directory.png')
 b.b(['fill',named('搜索业务、流程与服务'),'文档中心'])
 until(lambda s:len([v for v in s['refs'].values() if v['name']=='文档中心'])>=1)
 b.b(['click',named('文档中心',True)])
 until(lambda s:'搜索文档' in s['snapshot'])
 b.check('User can navigate and use real mobile pages inside preview',True)
 b.b(['click',named('返回工作台')]);until(lambda s:'切换门户' in s['snapshot'])
 b.b(['frame','main'])
 b.check('Embedded navigation preserves the admin page',b.val('location.pathname')=='/mobile-preview')
 admin=b.login('admin');employee=b.login('employee')
 r=b.call(admin,'GET','/api/auth/navigation?admin=true&path=/mobile-preview',headers={'X-XHC-Surface':'admin'})
 b.check('Admin preview is checked by server navigation',r.status_code==200 and r.json()['target']=='/mobile-preview')
 r=b.call(employee,'GET','/api/auth/navigation?admin=true&path=/mobile-preview',headers={'X-XHC-Surface':'admin'})
 b.check('Ordinary employee cannot enter admin preview',r.status_code==403 and r.json()['target']=='/no-access')
 b.check('Preview can be mounted through existing menu registry','mobile-preview' in json.dumps(b.call(admin,'GET','/api/admin/menus/pages').json()))
if __name__=='__main__':
 try:main()
 finally:
  try:b.b(['frame','main'],['close'])
  finally:(b.OUT/'preview-results.json').write_text(json.dumps(b.checks,ensure_ascii=False,indent=2),'utf-8')
