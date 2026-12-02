"""Verify the consolidated sales entry and non-administrator HR announcement access."""
import json
from smoke import ROOT,login,call
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-logic-workplaces-20261116'
checks=[]
def check(name,value):
    checks.append(dict(name=name,passed=bool(value)));(OUT/'crm-hr-navigation-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if value else 'FAIL ')+name,flush=True);assert value,name
def main():
    a=login('admin')
    def req(method,path,body=None,session=None,status=200):
        r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:250]);return r.json() if r.content else None
    menus=req('GET','/admin/menus');index={m['id']:m for m in menus};old='menu:custom:8be502364f534b21ad2baf418bd95e6a'
    check('Separate marketing top menu is disabled',not index[old]['enabled'])
    moved=[m for m in menus if str(m.get('pageKey')).startswith(('model:mk_','model-view:mk_'))]
    for m in moved:
        ancestor=m;depth=1
        while ancestor['parentId']:
            ancestor=index[ancestor['parentId']];depth+=1
        assert ancestor['id']=='menu:crm' and depth<=3,(m['name'],depth)
    check('Marketing business entries now belong to CRM within three levels',bool(moved))
    with employee_identity(a,['EMPLOYEE']) as (who,e):
        def role(code):
            u=next(x for x in req('GET','/admin/access/options')['users'] if x['username']==who)
            req('PUT','/admin/access/users/'+who,dict(version=u['version'],orgId=u['orgId'],securityLevel=30,roles=['EMPLOYEE']+([code] if code else []),positions=[]))
        for code in ['MK_SALES','MK_MANAGER','MK_ENGINEER','MK_QUALITY','MK_LOGISTICS']:
            role(code);me=req('GET','/auth/me',session=e)
            check(code+' uses one CRM entry and retains relevant model permissions',any(m['id']=='menu:crm' for m in me['menus']) and all(m['id']!=old for m in me['menus']) and any(p.startswith('model:mk_') and p.endswith(':read') for p in me['permissions']))
            if code=='MK_SALES':
                check('Salesperson cannot enter global sales management',all(m['id']!='menu:custom:6086807c23fb4596ad10c4e77d9a8d41' for m in me['menus']))
                req('GET','/auth/navigation?path=/portals/9204430b-6f07-46c5-a82a-762244d37586',session=e)
        role('HR_OPERATOR')
        me=req('GET','/auth/me',session=e);check('HR notice editor does not require ADMIN','ROLE_ADMIN' not in me['permissions'])
        req('GET','/auth/navigation?path=/manage/notices',session=e)
        req('GET','/admin/notices?pageSize=10',session=e);req('GET','/admin/notice-categories?pageSize=10',session=e)
        req('POST','/admin/notices',{},session=e,status=400)
        req('GET','/admin/users',session=e,status=403)
        check('HR may manage announcements without gaining unrelated administration',True)
        with sync_playwright() as pw:
            b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1600,height=1000));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in e.cookies]);p=c.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
            try:
                p.goto('http://127.0.0.1:5173/manage/notices');expect(p.get_by_role('heading',name='公告资讯管理',exact=True)).to_be_visible(timeout=15000)
                p.screenshot(path=str(OUT/'hr-announcement-entry.png'));check('HR employee opens announcement management in employee shell',not errors and '/manage/notices' in p.url)
            finally:c.close();b.close()
        role('HR_REVIEW');req('GET','/admin/notices?pageSize=10',session=e)
        role('');req('GET','/admin/notices?pageSize=10',session=e,status=403);req('POST','/admin/notices',{},session=e,status=403)
        check('Removing HR role immediately denies list and write in the same session',True)
    check('Navigation test identity disabled',not next(u for u in req('GET','/admin/users') if u['username']==who)['enabled'])
if __name__=='__main__':main()
