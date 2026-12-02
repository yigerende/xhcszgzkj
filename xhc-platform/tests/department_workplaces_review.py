"""Read-only published portal review plus disposable department identity checks."""
import json
from smoke import ROOT,login,call
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect

OUT=ROOT/'docs/verification/flow-logic-workplaces-20261116'
CONFIG=json.loads((ROOT/'configurations/department-workplaces-single-page-20261116.json').read_text('utf8'))
MENUS=json.loads((ROOT/'.local/department-portals-20261116/menu-access-receipt.json').read_text('utf8'))
checks=[]
def check(name,value):
    checks.append(dict(name=name,passed=bool(value)))
    (OUT/'department-review-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if value else 'FAIL ')+name,flush=True);assert value,name

def main():
    a=login('admin')
    def req(method,path,body=None,session=None):
        r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:250]);return r.json()
    before={pid:req('GET','/admin/portals/'+pid) for pid in CONFIG}
    with employee_identity(a,['EMPLOYEE']) as (who,employee):
        for pid,cfg in CONFIG.items():
            org=next(r['id'] for r in cfg['audience'] if r['type']=='DEPARTMENT')
            u=next(u for u in req('GET','/admin/access/options')['users'] if u['username']==who)
            req('PUT','/admin/access/users/'+who,dict(orgId=org,securityLevel=30,version=u['version'],roles=['EMPLOYEE'],positions=[]))
            mid=next(k for k,v in MENUS.items() if v['resource']['pageKey']=='portal:'+pid)
            nav=req('GET','/auth/navigation?path=/portals/'+pid+'&admin=false',session=employee)
            check(cfg['name']+' department membership exposes mounted menu',any(m['id']==mid for m in nav['user']['menus']) and nav['target']=='/portals/'+pid)
            layout=req('GET','/portal/layout?portalId='+pid,session=employee)['configuration']
            check(cfg['name']+' ordinary employee receives own authorized content',layout['name']==cfg['name'] and not any(w['id'].startswith('team_') for w in layout['widgets']))
    check('Department fixture identity disabled after verification',not next(u for u in req('GET','/admin/users') if u['username']==who)['enabled'])
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        try:
            for mobile in [False,True]:
                context=b.new_context(viewport=dict(width=390 if mobile else 1600,height=844 if mobile else 1000),is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
                context.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies])
                p=context.new_page();p.set_default_timeout(18000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
                try:
                    for pid,cfg in CONFIG.items():
                        p.goto(('http://127.0.0.1:15175/m' if mobile else 'http://127.0.0.1:5173')+'/portals/'+pid)
                        expect(p.locator('.pd-grid')).to_be_visible()
                        expect(p.get_by_text('常用办理',exact=True)).to_be_visible()
                        expect(p.locator('.pd-pages')).to_have_count(0)
                        expect(p.locator('.pw-tabs')).to_have_count(0)
                        expect(p.locator('.pd-grid [aria-busy="true"]')).to_have_count(0,timeout=45000)
                        expect(p.locator('.pd-grid .cw-error')).to_have_count(0)
                        if not mobile:
                            check(cfg['name']+' shortcuts occupy a card instead of a full row',p.locator('[data-widget="daily_shortcuts"]').bounding_box()['width']<p.locator('.pd-grid').bounding_box()['width']*.45)
                        p.wait_for_timeout(450)
                        check(cfg['name']+(' H5' if mobile else ' PC')+' renders without horizontal overflow',p.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2') and p.locator('.pd-error').count()==0)
                        if cfg['name'] in ['研发门户','财务门户']:
                            p.screenshot(path=str(OUT/(('mobile-' if mobile else 'pc-')+('research' if cfg['name']=='研发门户' else 'finance')+'.png')),full_page=True)
                        if mobile:
                            p.set_viewport_size(dict(width=360,height=800));check(cfg['name']+' 360px layout fits',p.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));p.set_viewport_size(dict(width=390,height=844))
                    check(('H5' if mobile else 'PC')+' department portals have no uncaught errors',not errors)
                    if not mobile:
                        p.goto('http://127.0.0.1:15174/portals');p.get_by_label('搜索门户',exact=True).fill('研发门户');p.get_by_role('button',name='查询',exact=True).click()
                        p.get_by_role('row').filter(has_text='研发门户').get_by_role('button',name='设计与分配',exact=True).click()
                        expect(p.locator('.portal-widget-access')).to_be_visible()
                        check('Component permission editor is expanded at top of widget properties',p.locator('.portal-widget-access').get_attribute('open') is not None)
                        p.screenshot(path=str(OUT/'admin-widget-permissions.png'),full_page=True)
                finally:context.close()
        finally:b.close()
    check('Visual inspection left all published portal configurations unchanged',all(req('GET','/admin/portals/'+pid)==v for pid,v in before.items()))

if __name__=='__main__':main()
