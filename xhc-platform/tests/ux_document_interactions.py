"""Actual two-editor Office session and phone upload/restore controls, without changing shared grants."""
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree
import json,time,uuid
from playwright.sync_api import expect,sync_playwright
from smoke import ROOT,call
from engine_regression_support import EngineCase

OUT=ROOT/'docs/verification/system-ux-optimization-20261119/document-interactions'

def browser_page(browser,session,width):
    context=browser.new_context(viewport=dict(width=width,height=1000 if width>900 else 844))
    context.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in session.cookies])
    return context.new_page()

def archive(t,did):
    current=t.req('GET','/documents/'+did)
    t.req('POST','/documents/'+did+'/state',dict(version=current['version'],action='archive'))

def coedit(t,browser,category):
    who,employee=t.employee()
    for perm in ['documents:read','documents:write']:t.grant(perm,who)
    doc=t.req('POST','/documents/office/create',dict(categoryId=category,title='TEMP Office 双人回存 '+t.tag,type='docx',requestId=str(uuid.uuid4())))
    did=doc['id'];base='/documents/'+did
    def scope(user):return dict(type='USER',id=user,minLevel=0,maxLevel=100,descendants=False)
    try:
        doc=t.req('POST',base+'/publish',dict(version=doc['version']))
        users=[scope('admin'),scope(who)]
        t.req('PUT',base+'/scope',dict(version=doc['version'],audience=users,editors=users,downloaders=users))
        one=browser_page(browser,t.a,1600);two=browser_page(browser,employee,1600)
        for p in [one,two]:
            p.goto('http://127.0.0.1:5173/documents?editor='+did)
            p.get_by_text('在线编辑已就绪',exact=True).wait_for(timeout=60000)
        for p,token in [(one,'XHC FIRST'),(two,' XHC SECOND')]:
            p.bring_to_front();p.mouse.click(540,490);p.keyboard.press('Control+End');p.keyboard.type(token,delay=90)
            p.get_by_role('button',name='保存到系统',exact=True).click()
            deadline=time.monotonic()+50
            while time.monotonic()<deadline:
                r=call(t.a,'GET','/api'+base+'/content?download=true')
                with ZipFile(BytesIO(r.content)) as z:
                    content=''.join(ElementTree.fromstring(z.read('word/document.xml')).itertext())
                if token.strip() in content:break
                p.wait_for_timeout(600)
            t.check('Office source contains '+token.strip(),token.strip() in content)
        t.check('Both independent browser edits persisted together',all(v in content for v in ['XHC FIRST','XHC SECOND']))
        one.context.close();two.context.close()
    finally:archive(t,did)

def mobile(t,browser):
    p=browser_page(browser,t.a,390);did=None
    original=b'TEMP first revision\n'*16384
    try:
        p.goto('http://127.0.0.1:15175/m/documents')
        p.get_by_role('button',name='新建',exact=True).click()
        p.get_by_label('文档类型').select_option('upload')
        network=p.context.new_cdp_session(p)
        network.send('Network.enable')
        network.send('Network.emulateNetworkConditions',dict(offline=False,latency=60,downloadThroughput=-1,uploadThroughput=16384))
        p.locator('input[type=file]').set_input_files(dict(name='TEMP-手机验收.txt',mimeType='text/plain',buffer=original))
        p.get_by_role('button',name='取消上传').click();expect(p.get_by_text('上传已取消，可重新上传。')).to_be_visible()
        network.send('Network.emulateNetworkConditions',dict(offline=False,latency=0,downloadThroughput=-1,uploadThroughput=-1))
        p.get_by_role('button',name='重新上传').click()
        expect(p.get_by_label('文档标题')).to_have_value('TEMP-手机验收')
        t.check('Mobile upload can cancel, then retry the original file',True)
        p.locator('.mobile-category-pick .doc-tree-label').first.click()
        with p.expect_response(lambda r:r.url.endswith('/api/documents') and r.request.method=='POST') as saved:
            p.get_by_role('button',name='保存草稿').click()
        did=saved.value.json()['id'];base='/documents/'+did
        p.get_by_role('button',name='权限范围',exact=True).click()
        with p.expect_response(lambda r:r.url.endswith('/scope') and r.request.method=='PUT') as result:
            p.get_by_role('button',name='保存范围').click()
        t.check('Mobile authorized scope editor saves on server',result.value.status==200)
        p.get_by_role('button',name='编辑',exact=True).click()
        p.locator('input[type=file]').set_input_files(dict(name='TEMP-第二版.txt',mimeType='text/plain',buffer=b'TEMP second revision'))
        expect(p.locator('.file-select')).to_contain_text('TEMP-第二版')
        with p.expect_response(lambda r:r.url.endswith('/api'+base) and r.request.method=='PUT'):
            p.get_by_role('button',name='保存草稿').click()
        p.get_by_role('button',name='版本',exact=True).click()
        p.get_by_role('button',name='恢复草稿').last.click()
        with p.expect_response(lambda r:r.url.endswith('/restore-version') and r.request.method=='POST') as restored:
            p.locator('.van-dialog__confirm').click()
        t.check('Mobile restore creates a new draft revision',restored.value.status==200 and restored.value.json()['revision']>=3)
        data=call(t.a,'GET','/api'+base+'/content?download=true')
        t.check('Restored mobile document contains original file bytes',data.content==original)
    finally:
        p.context.close()
        if did:archive(t,did)

if __name__=='__main__':
    import sys
    with EngineCase(OUT) as t,sync_playwright() as pw:
        b=pw.chromium.launch();expect.set_options(timeout=20000)
        category=t.req('GET','/documents/categories')['items'][0]['id']
        try:
            coedit(t,b,category)
            mobile(t,b)
        finally:b.close()
