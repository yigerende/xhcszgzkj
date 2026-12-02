"""Actual PC/H5 document lifecycle and integration configuration browser acceptance."""
import json,uuid,time
from playwright.sync_api import sync_playwright
from smoke import ROOT,credentials,login,call
OUT=ROOT/'docs/verification/document-center';OUT.mkdir(parents=True,exist_ok=True)
def main():
 checks=[];errors=[];timings=[];created=[];tag='UI DOC '+uuid.uuid4().hex[:6];page=None
 def check(name,value=True):assert value,name;checks.append(name);print('PASS',name,flush=True)
 def ready():page.locator('[data-list-endpoint="/documents"][aria-busy="false"]').wait_for()
 def close():page.locator('.el-drawer:visible .el-drawer__close-btn').click();page.locator('.el-drawer:visible').wait_for(state='hidden')
 with sync_playwright() as p:
  b=p.chromium.launch();ctx=b.new_context(viewport=dict(width=1366,height=768));page=ctx.new_page();page.set_default_timeout(20000);page.on('pageerror',lambda e:errors.append(str(e)))
  try:
   page.goto('http://127.0.0.1:5173/documents');page.locator('#username').fill('admin');page.locator('#password').fill(credentials['admin']);page.locator('button[type=submit]').click();ready()
   page.screenshot(path=str(OUT/'portal-1366.png'));check('PC list has no page overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
   page.set_viewport_size(dict(width=1920,height=1080));page.screenshot(path=str(OUT/'portal-1920.png'));page.set_viewport_size(dict(width=1366,height=768))
   page.get_by_role('button',name='＋ 新建文档',exact=True).click();d=page.get_by_role('dialog',name='新建文档',exact=True)
   d.get_by_text('上传文件',exact=True).click();d.get_by_label('上传文档原件').set_input_files(dict(name='ui-guide.txt',mimeType='text/plain',buffer='浏览器实测原件\n企业文档版本与权限。'.encode()))
   d.get_by_label('文档标题',exact=True).fill(tag);d.get_by_role('button',name='操作手册',exact=True).click()
   with page.expect_response(lambda r:r.url.endswith('/api/documents') and r.request.method=='POST') as response:d.get_by_role('button',name='保存草稿',exact=True).click()
   created.append(response.value.json()['id']);d.wait_for(state='hidden');page.locator('.document-reader pre').wait_for();check('PC uploads draft and previews saved content','浏览器实测原件' in page.locator('.document-reader').inner_text())
   page.get_by_role('button',name='权限范围',exact=True).click();scope=page.get_by_role('dialog',name='文档权限范围',exact=True)
   check('Scope exposes six subject types',scope.get_by_label('范围对象类型').first.locator('option').count()==6)
   scope.get_by_label('范围对象类型').first.select_option('ALL');scope.get_by_role('button',name='保存范围').click();scope.wait_for(state='hidden')
   page.get_by_role('button',name='发布当前草稿',exact=True).click();page.get_by_text('已发布 V1',exact=True).wait_for()
   page.get_by_role('button',name='编辑 / 上传新版').click();d=page.get_by_role('dialog',name='编辑文档 · 保存为新版本',exact=True);d.get_by_label('文档标题',exact=True).fill(tag+' V2');d.get_by_role('button',name='保存草稿').click();d.wait_for(state='hidden')
   page.get_by_role('tab',name='版本记录',exact=True).click();page.locator('[data-list-endpoint$="/versions"][aria-busy="false"]').wait_for();check('Immutable versions visible',page.locator('[data-list-endpoint$="/versions"] .el-table__body-wrapper tbody tr').count()==2)
   page.get_by_role('button',name='恢复为草稿',exact=True).last.click();page.get_by_role('tab',name='操作记录',exact=True).click();page.locator('[data-list-endpoint$="/history"][aria-busy="false"]').wait_for();check('Restore and operation history usable')
   page.get_by_role('tab',name='内容预览',exact=True).click();page.locator('.document-reader pre').wait_for();page.screenshot(path=str(OUT/'document-detail-1366.png'))
   with page.expect_download() as dl:page.get_by_role('button',name='下载原件',exact=True).click()
   check('Protected original downloads',dl.value.suggested_filename=='ui-guide.txt')
   page.get_by_role('button',name='更多操作⌄',exact=True).click();page.get_by_role('menuitem',name='移入回收站',exact=True).click();page.locator('.el-message-box').get_by_role('button',name='确认',exact=True).click();page.get_by_text('文档在回收站中，恢复后可预览',exact=True).wait_for();check('Archive keeps detail with restore path')
   page.get_by_role('button',name='更多操作⌄',exact=True).click();page.get_by_role('menuitem',name='恢复文档',exact=True).click();page.locator('.el-message-box').get_by_role('button',name='确认',exact=True).click();page.locator('.document-reader pre').wait_for();check('Restored document preview works');close()
   for name in ['我的收藏','全部文档','我创建的','全部文档']:
    t=time.perf_counter();page.get_by_role('button',name=name,exact=True).click();ready();timings.append(dict(tab=name,readyMs=round((time.perf_counter()-t)*1000,1)))
   page.goto('http://127.0.0.1:15174/documents');page.locator('.engine-category-tree').wait_for();ready();page.screenshot(path=str(OUT/'admin-1366.png'));check('Admin dedicated classification tree',page.locator('.ep-admin-brand').count()==1)
   page.goto('http://127.0.0.1:15174/integrations');page.get_by_role('tab',name='数据同步计划',exact=True).click();page.locator('[data-list-endpoint="/admin/sync-plans"][aria-busy="false"]').wait_for();page.screenshot(path=str(OUT/'integration-sync-1366.png'))
   page.get_by_role('button',name='＋ 新建计划',exact=True).click();d=page.get_by_role('dialog',name='新建同步计划',exact=True);d.get_by_role('button',name='选择映射动作',exact=True).click();picker=page.get_by_role('dialog',name='选择已发布连接器映射',exact=True);picker.locator('[aria-busy="false"]').first.wait_for();picker.get_by_role('button',name='选择',exact=True).first.click();picker.wait_for(state='hidden');check('Mapping picker shows field mapping',d.locator('.sync-map-preview').is_visible());page.screenshot(path=str(OUT/'sync-mapping-1366.png'));d.get_by_role('button',name='取消',exact=True).click();d.wait_for(state='hidden')
   page.get_by_role('button',name='运行记录',exact=True).first.click();page.locator('[data-list-endpoint$="/runs"][aria-busy="false"]').wait_for();check('Sync run history loads');close()
   page.set_viewport_size(dict(width=390,height=844));page.goto('http://127.0.0.1:15175/m/documents');page.locator('.mobile-doc-card').first.wait_for();page.screenshot(path=str(OUT/'mobile-390.png'));check('H5 has no horizontal overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
   page.get_by_role('button',name='文档中心使用指南').click();page.locator('.document-reader pre').wait_for();page.screenshot(path=str(OUT/'mobile-detail-390.png'));page.get_by_role('button',name='版本',exact=True).click();page.locator('.mobile-version').first.wait_for();check('H5 full-page preview and version history');page.get_by_role('button',name='返回',exact=True).click()
   page.get_by_role('button',name='新建',exact=True).click();modal=page.get_by_role('dialog',name='新建文档',exact=True);modal.get_by_label('文档类型').select_option('upload');modal.locator('input[type=file]').set_input_files(dict(name='h5.txt',mimeType='text/plain',buffer=b'H5 document upload verification'));modal.get_by_label('文档标题',exact=True).fill(tag+' H5');modal.get_by_role('button',name='操作手册',exact=True).click()
   with page.expect_response(lambda r:r.url.endswith('/api/documents') and r.request.method=='POST') as response:modal.get_by_role('button',name='保存草稿',exact=True).click()
   created.append(response.value.json()['id']);page.locator('.document-reader pre').wait_for();check('H5 creates and reads real saved draft')
   check('No JavaScript errors',not errors)
  except Exception:
   if page:page.screenshot(path=str(OUT/'browser-failure.png'));print(page.locator('body').inner_text()[-2500:],flush=True)
   raise
  finally:
   b.close();a=login('admin')
   for id in created:
    r=call(a,'GET','/api/documents/'+id)
    if r.status_code==200 and not r.json()['archived']:call(a,'POST','/api/documents/'+id+'/state',json=dict(version=r.json()['version'],action='archive'))
   (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,errors=errors,timings=timings,documents=created),ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
