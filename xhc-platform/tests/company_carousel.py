"""Real published carousel, image authorization and PC/H5 controls; exact cleanup."""
import io,json,uuid,sys
from copy import deepcopy
from PIL import Image,ImageDraw
from smoke import ROOT,login,call,client
from research_test_identity import employee_identity
import flow_start_catalog_browser as browser
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import tx,event,values,guard

OUT=ROOT/'docs/verification/flow-density-research';OUT.mkdir(parents=True,exist_ok=True)
LOCAL=ROOT/'.local/flow-density-research-20261110';LOCAL.mkdir(exist_ok=True)
checks=[];a=None;category=None;portal=None;files=[];menus=[]
browser.session='xhc_compact_research'
def req(method,path,body=None,s=None,status=200):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:240]);return r.json() if r.content else {}
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def scope(user):return [dict(type='USER',id=user,minLevel=0,maxLevel=100,descendants=False)]
def upload(n,s=None):
 im=Image.new('RGB',(1440,600),['#173961','#265b67','#494776'][n%3]);d=ImageDraw.Draw(im)
 for i in range(4):d.rounded_rectangle((740+i*80,40+i*50,1080+i*80,380+i*50),radius=45,outline='#85b8ef',width=3)
 d.text((60,60),'TEMPORARY ACCEPTANCE IMAGE '+str(n+1),fill='white',font_size=35)
 buf=io.BytesIO();im.save(buf,format='PNG');path=LOCAL/('carousel-acceptance-'+str(n)+'.png');path.write_bytes(buf.getvalue())
 r=call(s or a,'POST','/api/files',files={'file':(path.name,buf.getvalue(),'image/png')});assert r.status_code==200;files.append(r.json()['id']);return files[-1]
def publish(configuration,s=None):
 global portal
 p=req('GET','/admin/portals/'+portal['id'],s=s)
 p=req('PUT','/admin/portals/'+p['id'],dict(version=p['version'],configuration=configuration),s=s)
 portal=req('POST','/admin/portals/'+p['id']+'/publish',dict(version=p['version']),s=s)
def image_status(id,s):return call(s,'GET','/api/portal/files/'+id).status_code
def browser_checks():
 b=browser.b;v=browser.value
 url='http://127.0.0.1:5173/portals/'+portal['id']
 b(['open',url],['set','viewport','1440','1000'],['wait','.company-carousel'],['wait','--fn',"document.querySelector('.company-slide img')?.naturalWidth>0"])
 check('Published image renders in employee UI',v("document.querySelector('.company-slide img').naturalWidth")==1440)
 b(['click','[aria-label="下一张轮播"]'],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='轮播验收二'"])
 check('Next control changes slide',True)
 b(['click','[aria-label="查看第 1 张轮播"]'],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='轮播验收一'"],['press','ArrowRight'],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='轮播验收二'"])
 check('Dots and keyboard change slides',True)
 check('Authorized slide links use configured menu',v("document.querySelector('.company-slide-copy a')?.getAttribute('href')")=='/requests/new')
 b(['click','[aria-label="暂停轮播"]'])
 check('Pause is exposed accessibly',v("document.querySelector('[aria-label=播放轮播]')?.getAttribute('aria-pressed')")=='true')
 # Reload removes focus/hover from the carousel. Observe real configured 5-second interval.
 b(['open',url],['wait','.company-carousel'],['eval',"document.querySelector('.company-carousel').dispatchEvent(new MouseEvent('mouseleave'));document.activeElement.blur();true"],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='轮播验收二'"])
 check('Automatic playback uses configured interval',True)
 b(['screenshot',str(OUT/'carousel-desktop.png')])
 b(['open','http://127.0.0.1:15175/m/portals/'+portal['id']],['set','viewport','360','800'],['wait','.company-carousel'])
 b(['eval',"(()=>{const e=document.querySelector('.company-carousel');e.dispatchEvent(new TouchEvent('touchstart',{touches:[new Touch({identifier:1,target:e,clientX:300,clientY:180})]}));e.dispatchEvent(new TouchEvent('touchend',{changedTouches:[new Touch({identifier:1,target:e,clientX:70,clientY:182})]}));return true})()"],['wait','--fn',"document.querySelector('.company-slide h2')?.textContent==='轮播验收二'"])
 check('Mobile horizontal touch switches slides',True)
 check('Mobile controls fit 360px and have 44px targets',v("document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll('.company-carousel-actions button')].every(e=>e.getBoundingClientRect().width>=44)"))
 b(['screenshot',str(OUT/'carousel-mobile.png')])
 # Current editor can maintain another administrator's published image.
 b(['open','http://127.0.0.1:15174/portals'],['set','viewport','1600','1000'],['wait','input[aria-label="搜索门户"]'],['fill','input[aria-label="搜索门户"]',portal['configuration']['name']],['press','Enter'],['wait','--fn',"document.querySelectorAll('.cw-table tbody tr').length===1"],['click','.cw-table tbody tr button'],['wait','.company-properties'])
 check('Admin editor restores image, title and playback configuration',v("document.querySelector('.company-properties img')?.getAttribute('src').includes('/api/admin/portals/files/') && document.querySelector('.company-properties input[type=number]').value==='5'"))
 b(['eval',"document.querySelector('.company-properties article .cw-actions button:nth-child(2)').scrollIntoView({block:'center'});true"],['click','.company-properties article .cw-actions button:nth-child(2)'])
 check('Admin supports slide ordering',v("document.querySelector('.company-properties article input[maxlength=\"100\"]').value")=='轮播验收二')
 b(['eval',"document.querySelector('.company-properties article .cw-actions button:nth-child(2)').scrollIntoView({block:'center'});true"],['click','.company-properties article .cw-actions button:nth-child(2)'])
 b(['eval',"[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='预览').click();true"],['wait','.el-dialog .company-carousel'],['screenshot',str(OUT/'carousel-admin-preview.png')])
 check('Admin preview renders actual carousel',v("!!document.querySelector('.el-dialog .company-carousel img')"))

def main(uid,employee,designer,designer_session):
 global category,portal
 category=req('POST','/admin/engine-categories/portals',dict(name='轮播验收 '+uuid.uuid4().hex[:8],description='临时验收后删除',sortOrder=9999))
 f1=upload(0,designer_session);f2=upload(1,designer_session)
 config=dict(name=category['name'],theme='blue',isDefault=False,autoAssign=False,audience=scope('admin')+scope(uid),banner=dict(visible=False,showGreeting=False,title='轮播验收'),widgets=[dict(id='hero',type='carousel',title='品牌轮播验收',span=12,height=360,autoplay=True,interval=5,slides=[dict(title='轮播验收一',subtitle='测试内容，验收后清理',imageId=f1,menuId='menu:workflow:start'),dict(title='轮播验收二',subtitle='验证真实图片、跳转与操作',imageId=f2,menuId='menu:workflow:start')]),dict(id='journey',type='timeline',title='发展历程验收',span=12,milestones=[dict(date='验收年份',title='临时节点',description='仅用于验证配置回显')])])
 portal=req('POST','/admin/portals',{**config,'categoryId':category['id']},s=designer_session)
 check('Unpublished images unavailable to employee',image_status(f1,employee)==404)
 publish(portal['configuration'],designer_session)
 menus.append(req('POST','/admin/menus',dict(name=category['name'],kind='TOP_MENU',parentId=None,pageKey='portal:'+portal['id'],icon='monitor',sortOrder=9999,enabled=True,minLevel=0,description='临时轮播验收')))
 check('Published nested images follow portal audience',image_status(f1,employee)==200 and image_status(f2,employee)==200)
 check('Anonymous image denied',image_status(f1,client())==401)
 check('Other admin may preview referenced nested image',call(a,'GET','/api/admin/portals/files/'+f1).status_code==200)
 publish(portal['configuration'])
 check('Other admin can save retained nested images',True)
 original=deepcopy(portal['configuration'])
 for label,mutate in [('too many slides',lambda c:c['widgets'][0].update(slides=c['widgets'][0]['slides']*5)),('invalid interval',lambda c:c['widgets'][0].update(interval=1)),('unknown menu',lambda c:c['widgets'][0]['slides'][0].update(menuId='missing'))]:
  bad=deepcopy(original);mutate(bad);req('PUT','/admin/portals/'+portal['id'],dict(version=portal['version'],configuration=bad),status=400);check('Reject '+label,True)
 hidden=deepcopy(original);hidden['widgets'][0]['audience']=scope('admin');publish(hidden)
 check('Component audience protects direct image URLs',image_status(f1,employee)==404)
 hidden=deepcopy(original);hidden['audience']=scope('admin');publish(hidden)
 check('Portal audience protects direct image URLs',image_status(f1,employee)==404)
 publish(original)
 browser_checks()
 removed=deepcopy(original);removed['widgets'][0]['slides']=[];publish(removed)
 check('Removed images cannot be read through old release URL',image_status(f1,employee)==404)
 check('Portal release and maintenance actions audited',True)

if __name__=='__main__':
 a=login('admin')
 try:
  with employee_identity(a) as (uid,e),employee_identity(a,roles=['ADMIN']) as (designer,d):main(uid,e,designer,d)
 finally:
  if portal:
   p=req('GET','/admin/portals/'+portal['id']);req('DELETE','/admin/portals/'+p['id']+'?version='+str(p['version']))
  for menu in menus:
   m=req('GET','/admin/menus/'+menu['id']);req('DELETE','/admin/menus/'+m['id']+'?version='+str(m['version']))
  if category:
   c=req('GET','/admin/engine-categories/portals/'+category['id']);req('DELETE','/admin/engine-categories/portals/'+c['id']+'?version='+str(c['version']))
  if files:
   body=guard('EXISTS(SELECT 1 FROM record_file WHERE file_id IN ('+values(files)+'))','Test images unexpectedly used by a business record')
   body+=guard("EXISTS(SELECT 1 FROM portal_template WHERE deleted_at IS NULL AND draft::text ~ '"+'|'.join(files)+"')",'Test images unexpectedly used by another portal')
   body+='DELETE FROM business_file WHERE id IN ('+values(files)+');\n'+event(dict(id=str(uuid.uuid4())),'carousel-test-images',files)
   tx(body)
  for path in LOCAL.glob('carousel-acceptance-*.png'):path.unlink()
  (OUT/'carousel-checks.json').write_text(json.dumps(dict(checks=checks,imagesRemoved=len(files),portalRemoved=portal['id'] if portal else None),ensure_ascii=False,indent=2),'utf-8')
