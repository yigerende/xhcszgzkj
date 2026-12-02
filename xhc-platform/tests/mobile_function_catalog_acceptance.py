"""All configured mobile workbench menus; real authorization, no business writes."""
import json
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,login,call
OUT=ROOT/'docs/verification/system-ux-optimization-20261119';OUT.mkdir(parents=True,exist_ok=True)
def main():
 a=login('admin');checks=[];errors=[]
 def check(name,ok):
  checks.append(dict(name=name,passed=bool(ok)));(OUT/'mobile-functions-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');assert ok,name;print('PASS '+name,flush=True)
 with sync_playwright() as pw:
  b=pw.chromium.launch();c=b.new_context(viewport=dict(width=390,height=844),is_mobile=True,has_touch=True)
  c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));expect.set_options(timeout=20000)
  for slug in ['crm','research','supply','finance','hr']:
   r=call(a,'GET','/api/mobile-applications/'+slug);assert r.status_code==200;r=r.json()
   p.goto('http://127.0.0.1:15175/m'+r['path']);p.get_by_role('button',name='打开本应用全部功能',exact=True).click();d=p.get_by_role('dialog',name='本应用全部功能');expect(d).to_be_visible();p.wait_for_timeout(350)
   links=d.locator('.function-grid>a');check(slug+' has authorized function links',links.count()>0)
   for width in [320,390,430]:
    p.set_viewport_size(dict(width=width,height=844));p.wait_for_timeout(100)
    result=d.evaluate('''e=>{const r=e.getBoundingClientRect(),items=[...e.querySelectorAll('.function-grid>a')],body=e.querySelector('.module-drawer-body');return {width:r.width,left:r.left,overflow:body.scrollWidth-body.clientWidth,rows:items.every(x=>{const b=x.getBoundingClientRect();return b.left>=r.left&&b.right<=r.right+1&&b.height>=44}),vertical:[...e.querySelectorAll('.module-function-catalog>section')].every((x,i,a)=>i===0||x.getBoundingClientRect().top>=a[i-1].getBoundingClientRect().bottom)}}''')
    check(slug+' '+str(width)+'px fits and groups vertically',abs(result['width']-width)<=1 and abs(result['left'])<=1 and result['overflow']<=1 and result['rows'] and result['vertical'])
   p.set_viewport_size(dict(width=390,height=844));p.screenshot(path=str(OUT/(slug+'-all-functions.png')))
   search=d.get_by_role('searchbox');target=links.first.inner_text().strip();search.fill(target);expect(links.first).to_be_visible();check(slug+' search preserves a matching function',target in d.inner_text())
   search.fill('不存在的功能-UX');expect(d.get_by_text('没有匹配的功能',exact=True)).to_be_visible();check(slug+' empty search state',links.count()==0)
   search.fill('');expect(links.first).to_be_visible();path=links.first.get_attribute('href');links.first.click();expect(d).to_be_hidden();p.wait_for_url('**'+path);check(slug+' function closes panel and navigates',p.url.endswith(path))
  check('No browser runtime errors',not errors);c.close();b.close()
 call(a,'POST','/api/auth/logout')
if __name__=='__main__':main()
