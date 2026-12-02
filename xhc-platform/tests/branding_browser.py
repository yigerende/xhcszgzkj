"""Public-DOM brand configuration save/reload, navigation and three-client favicon checks."""
import json,uuid
from smoke import ROOT,credentials,login,call,check,checks
import flow_start_catalog_browser as browser
from supply_operations_browser import b
from branding_acceptance import KEYS,png,dataurl
browser.session='branding_'+uuid.uuid4().hex[:8];v=browser.value
OUT=ROOT/'docs/verification/branding';OUT.mkdir(parents=True,exist_ok=True)
admin=login('admin');old=call(admin,'GET','/api/admin/branding').json();last=old['version'];changed=False
imageFile=ROOT/'.local/branding-browser-upload.png';imageFile.write_bytes(png())
original_uploads={k+'Upload':dataurl(call(admin,'GET',old[k+'ImageUrl']).content) for k in ['assistant','favicon'] if old[k+'ImageUrl']}
def open_page(url,selector):
 b(['open',url],['wait','--fn',"!!document.querySelector('#username')||!!document.querySelector('.sidebar,.assistant-entry,.brand-settings')"])
 if v("!!document.querySelector('#username')"):b(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'])
 b(['open',url],['wait',selector])
try:
 b(['set','viewport','1568','980']);open_page('http://127.0.0.1:15174/settings','#brand-assistant-name')
 check('Brand settings editor and live preview visible',v("!!document.querySelector('.brand-preview-browser')&&document.querySelectorAll('.brand-options button').length===8"))
 b(['fill','#brand-assistant-name','芯华超 · 品牌检查'],['click','button[aria-label="助手 · 芯 · 企业印记"]'],['click','button[aria-label="助手 · 科技靛蓝"]'],['click','button[aria-label="标签 · 芯 · 企业印记"]'],['click','button[aria-label="标签 · 曜石银"]'])
 check('Local preview responds before save',v("document.querySelector('.brand-hero strong').textContent==='芯华超 · 品牌检查'"))
 b(['click','.brand-settings footer .el-button--primary'],['wait','--fn',"document.body.innerText.includes('品牌配置已保存')"])
 changed=True;current=call(admin,'GET','/api/admin/branding').json();last=current['version']
 check('Real UI save persisted both icon choices and theme',current['assistantMark']=='XIN' and current['assistantTheme']=='ROYAL' and current['faviconMark']=='XIN' and current['faviconTheme']=='GRAPHITE')
 b(['reload'],['wait','#brand-assistant-name']);check('Brand editor reload retains saved configuration',v("document.querySelector('#brand-assistant-name').value==='芯华超 · 品牌检查'"))
 b(['upload','input[aria-label="上传助手图标"]',str(imageFile)],['wait','.brand-upload-preview img'],['click','.brand-settings footer .el-button--primary'],['wait','--fn',"document.body.innerText.includes('品牌配置已保存')"])
 current=call(admin,'GET','/api/admin/branding').json();last=current['version'];check('Browser upload saved normalized custom icon',bool(current['assistantImageUrl']))
 open_page('http://127.0.0.1:5173/','.assistant-entry img')
 check('Portal reflects configured name and uploaded icon',v("document.querySelector('.assistant-entry').title==='芯华超 · 品牌检查'&&document.querySelector('.assistant-entry img').naturalWidth===256"))
finally:
 if changed:
  current=call(admin,'GET','/api/admin/branding').json();assert current['version']==last,'Concurrent administrator edit: preserve it'
  restored=call(admin,'PUT','/api/admin/branding',json=dict(version=last,settings={k:old[k] for k in KEYS},**original_uploads,clearAssistantImage=not bool(old['assistantImageUrl']),clearFaviconImage=not bool(old['faviconImageUrl'])));assert restored.status_code==200
 imageFile.unlink(missing_ok=True)
 (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,restored=True),ensure_ascii=False,indent=2),'utf-8')
try:
 b(['set','viewport','1920','1000']);open_page('http://127.0.0.1:5173/','.assistant-entry .brand-glyph')
 expected=['工作门户','流程中心','客户管理','营销协同','研发管理','采购库存管理','财务管理','人事管理','知识中心','应用中心']
 check('Confirmed top-menu order is rendered',v("[...document.querySelectorAll('.top-measure [data-measure]')].map(e=>e.textContent.trim())")==expected)
 check('Assistant remains before search and uses the company glyph',v("document.querySelector('.assistant-entry').nextElementSibling?.className.includes('search')||document.querySelector('.assistant-entry').getBoundingClientRect().right<document.querySelector('.ep-search')?.getBoundingClientRect().left"))
 animationTarget='.assistant-entry .spark-part-0' if old['assistantMark']=='SPARK_X' and not old['assistantImageUrl'] else '.assistant-entry .brand-ray'
 check('Decorative brand animation is active',v('getComputedStyle(document.querySelector('+json.dumps(animationTarget)+')).animationName')!='none')
 b(['set','media','light','reduced-motion']);check('Reduced motion disables decorative animation',v('getComputedStyle(document.querySelector('+json.dumps(animationTarget)+')).animationName')=='none');b(['set','media','light','no-preference'])
 b(['screenshot',str(OUT/'portal-default-1920.png')])
 for width in [1366,768]:
  b(['set','viewport',str(width),'900']);check('No page overflow at '+str(width),v('document.documentElement.scrollWidth<=innerWidth+2'));b(['screenshot',str(OUT/('portal-default-'+str(width)+'.png'))])
 open_page('http://127.0.0.1:15174/settings','#brand-assistant-name');b(['set','viewport','1568','1100'],['screenshot',str(OUT/'settings-default.png')])
 check('Default brand restored in UI',v("document.querySelector('#brand-assistant-name').value")==old['assistantName'])
 for base in ['http://127.0.0.1:5173/','http://127.0.0.1:15174/','http://127.0.0.1:15175/m/']:
  b(['open',base],['wait','--fn',"!!document.querySelector('link[rel=icon]')"])
  result=v("(async()=>{const href=document.querySelector('link[rel=icon]').href;const r=await fetch(href);return {ok:r.ok,type:r.headers.get('content-type')}})()")
  check('Browser tab icon loads on '+base,result['ok'] and result['type'].startswith(('image/svg+xml','image/png')))
finally:
 (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,restored=True),ensure_ascii=False,indent=2),'utf-8')
 try:b(['close'])
 except Exception:pass
