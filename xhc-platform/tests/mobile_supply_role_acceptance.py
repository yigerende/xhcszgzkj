"""Check one published supply application with distinct buyer and storekeeper queues."""
import os
import secrets
import uuid

from playwright.sync_api import expect, sync_playwright
from fixture_cleanup import rows
from smoke import call, credentials, login

base = os.environ.get('XHC_MOBILE_URL', 'http://127.0.0.1:15175/m/').rstrip('/')
admin = login('admin')
options = call(admin, 'GET', '/api/admin/mobile-applications/options').json()
positions = {p['name'].split(' · ')[-1]: p['id'] for p in options['positions']}
buyer, store = positions['采购工程师'], positions['仓库管理员']
labels = {'待采购': ['my_delivery','overdue_delivery','my_shortage'], '待收发': ['my_receipts','my_issues']}
username = 'deskqa' + uuid.uuid4().hex[:12]
password = secrets.token_urlsafe(25)+'1aA!'
org = rows("select org_id from app_position where id='"+buyer+"'")[0]['org_id']
profile = dict(displayName='采购库存工作台验收', orgId=org, securityLevel=30)
users = '/api/admin/users'
created = call(admin,'POST',users,json=dict(profile,username=username,password=password,
             roles=['EMPLOYEE','SC_BUYER'],positions=[buyer]))
created.raise_for_status()
try:
    credentials[username] = password
    session = login(username)
    session.headers['X-XHC-Client'] = 'mobile'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=['--no-proxy-server'])
        for selected,roles,label in [([buyer],['SC_BUYER'],'待采购'),([store],['SC_STOREKEEPER'],'待收发'),
                                    ([buyer,store],['SC_BUYER','SC_STOREKEEPER'],'待采购'),
                                    ([store,buyer],['SC_BUYER','SC_STOREKEEPER'],'待收发')]:
            current=next(u for u in call(admin,'GET',users).json() if u['username']==username)
            call(admin,'PUT',users+'/'+username,json=dict(profile,version=current['version'],positions=selected,
                 roles=['EMPLOYEE',*roles])).raise_for_status()
            me=call(session,'GET','/api/auth/me').json()
            assert me['mobileHomePath']=='/modules/supply',me['mobileHomePath']
            assert all(a['id']!='warehouse' for a in me['applications'])
            desk=call(session,'GET','/api/mobile-applications/supply').json()
            assert desk['portalId'] and desk['todoLabel']==label and desk['todoWidgets']==labels[label],desk['todoLabel']
            ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            page=ctx.new_page()
            page.goto(base+'/')
            page.get_by_label('企业账号').fill(username)
            page.get_by_label('登录密码').fill(password)
            page.get_by_role('button',name='登录工作空间').click()
            expect(page).to_have_url(base+'/modules/supply')
            page.get_by_role('button',name=label,exact=True).click()
            expect(page.locator('.desk-todo h1')).to_have_text(label)
            for widget in labels[label]:
                expect(page.locator('.desk-todo [data-widget="'+widget+'"]')).to_be_attached()
            expect(page.locator('.desk-todo .cw-error:visible')).to_have_count(0)
            ctx.close()
            print('PASS',label,len(selected),'岗位',flush=True)
        browser.close()
finally:
    version=next(u['version'] for u in call(admin,'GET',users).json() if u['username']==username)
    call(admin,'DELETE',users+'/'+username+'?version='+str(version)).raise_for_status()

