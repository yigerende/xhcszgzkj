"""Current admin UI: tree CRUD, field drag/resize, scan, permissions, ledger metrics and preview."""
import json
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/engines-full-regression-20261117/admin-ui'


def main():
 with EngineCase(OUT) as t:
  schema=dict(titleField='title',columns=2,fields=[field('title'),field('amount','money'),field('memo')],view=dict(columns=[dict(field='title',width=220),dict(field='amount',width=140)],filters=[],sort='number',direction='DESC',detailLinks=['title']),workspace=dict(views=[dict(id='main',name='TEMP 管理台账',type='LIST',columns=['title','amount'])],relations=[],metrics=[]))
  m=t.model('adminui',schema);mid=m['id'];t.menu(mid);original=t.req('GET','/admin/models/'+mid+'/versions/1');cats=[]
  with sync_playwright() as pw:
   b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1536,height=1000),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in t.a.cookies]);p=c.new_page();p.set_default_timeout(18000);expect.set_options(timeout=12000);errors=[];p.on('pageerror',lambda err:errors.append(str(err)))
   try:
    for route,kind in [('models','models'),('workflows','flows')]:
     p.goto('http://127.0.0.1:15174/'+route);p.get_by_role('button',name='新增根分类',exact=True).click();d=p.get_by_role('dialog',name='新建分类',exact=True);d.get_by_role('button',name='保存分类',exact=True).click();expect(d).to_contain_text('请填写分类名称');t.check(kind+' category rejects blank name',True)
     name='TEMP '+t.tag+' '+kind;d.get_by_label('分类名称',exact=True).fill(name);d.get_by_label('分类说明',exact=True).fill('临时分类验证')
     with p.expect_response(lambda r:'/api/admin/engine-categories/'+kind in r.url and r.request.method=='POST') as response:d.get_by_role('button',name='保存分类',exact=True).click()
     cat=response.value.json();assert response.value.status==200,cat;cats.append((kind,cat['id']));expect(d).not_to_be_visible();p.get_by_label('搜索分类',exact=True).fill(t.tag)
     row=p.locator('[data-category-id="'+cat['id']+'"]');expect(row).to_be_visible();row.get_by_role('button',name=name+'分类操作',exact=True).click();p.get_by_role('menuitem',name='编辑 / 调整上级',exact=True).click();d=p.get_by_role('dialog',name='编辑分类',exact=True);d.get_by_label('分类说明',exact=True).fill('TEMP 已修改');d.get_by_role('button',name='保存分类',exact=True).click();expect(d).not_to_be_visible();t.check(kind+' category create search and edit persist',t.req('GET','/admin/engine-categories/'+kind+'/'+cat['id'])['description']=='TEMP 已修改')
     row.get_by_role('button',name=name+'分类操作',exact=True).click();p.get_by_role('menuitem',name='新增下级分类',exact=True).click();d=p.get_by_role('dialog',name='新建分类',exact=True);d.get_by_label('分类名称',exact=True).fill(name+' child')
     with p.expect_response(lambda r:'/api/admin/engine-categories/'+kind in r.url and r.request.method=='POST') as response:d.get_by_role('button',name='保存分类',exact=True).click()
     child=response.value.json();assert response.value.status==200,child;cats.append((kind,child['id']));expect(d).not_to_be_visible();t.check(kind+' creates actual parent-child tree',child['parent_id']==cat['id'])
     fresh=t.req('GET','/admin/engine-categories/'+kind+'/'+cat['id']);t.req('DELETE','/admin/engine-categories/'+kind+'/'+cat['id']+'?version='+str(fresh['version']),status=400);t.check(kind+' nonempty parent cannot be deleted',True)
     p.get_by_label('搜索分类',exact=True).fill(name+' child');crow=p.locator('[data-category-id="'+child['id']+'"]');crow.get_by_role('button',name=name+' child分类操作',exact=True).click();p.get_by_role('menuitem',name='删除空分类',exact=True).click();p.locator('.el-message-box').get_by_role('button',name='删除',exact=True).click();expect(crow).not_to_be_visible();cats.remove((kind,child['id']));t.check(kind+' empty child deletes from UI',True)
    p.goto('http://127.0.0.1:15174/models?model='+mid);expect(p.locator('.studio-cell')).to_have_count(3)
    p.locator('[data-field-type=text]').drag_to(p.locator('.studio-cell').first,target_position=dict(x=4,y=30));expect(p.locator('.studio-cell')).to_have_count(4);p.get_by_label('字段标题',exact=True).fill('扫码编码');p.get_by_label('字段标识',exact=True).fill('code')
    t.check('Palette drag inserts at requested position, not at end',p.locator('.studio-field-select').first.get_attribute('aria-label')=='选择字段：扫码编码')
    p.get_by_label('每行显示列数',exact=True).fill('4');p.get_by_label('每行显示列数',exact=True).press('Tab');slider=p.get_by_role('slider',name='调整扫码编码宽度',exact=True);slider.press('End');expect(slider).to_have_attribute('aria-valuenow','4');slider.press('ArrowLeft');expect(slider).to_have_attribute('aria-valuenow','3')
    box=slider.bounding_box();grid=p.locator('.studio-field-grid').bounding_box();p.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);p.mouse.down();p.mouse.move(box['x']+box['width']/2-(grid['width']+8)/4,box['y']+box['height']/2,steps=10);p.mouse.up();expect(slider).to_have_attribute('aria-valuenow','2');t.check('Four-column layout resizes using keyboard and real pointer',True)
    for label,value in [('电脑左右留白像素','36'),('手机左右留白像素','12')]:p.get_by_label(label,exact=True).fill(value);p.get_by_label(label,exact=True).press('Tab')
    p.locator('.scan-settings .el-switch').click();p.locator('.scan-settings .el-form-item').filter(has_text='标签解析方式').locator('.el-select__wrapper').click();p.get_by_role('option',name='JSON 中的指定字段',exact=True).click();p.get_by_label('JSON 字段名',exact=True).fill('code');p.get_by_label('试一试标签解析',exact=True).fill('{"code":"00123"}');expect(p.locator('.scan-settings')).to_contain_text('填入值：00123');t.check('Admin scanner config previews structured code and leading zeros',True)
    with p.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
    saved=response.value.json();assert response.value.status==200,saved
    t.check('Draft stores field order width device padding and scanner configuration',saved['schema']['fields'][0]['key']=='code' and saved['schema']['fields'][0]['width']==2 and saved['schema']['fields'][0]['scan']['key']=='code' and saved['schema']['presentation']['horizontalPadding']==36 and saved['schema']['presentation']['mobileHorizontalPadding']==12)
    p.get_by_role('button',name='表单联动',exact=True).click();p.locator('[data-view-field=memo]').click(button='right');p.get_by_role('menuitem',name='查看 · 只读',exact=True).click();expect(p.get_by_label('节点字段展示模式',exact=True)).to_have_value('READ');t.check('Right-click field sets read-only presentation',True)
    p.evaluate("window.dragTrace=[];for(const type of ['dragstart','dragover','drop','dragend'])document.addEventListener(type,e=>window.dragTrace.push({type,target:e.target.closest('[data-palette-field],[data-view-field]')?.outerHTML.slice(0,180),prevented:e.defaultPrevented}),true)")
    palette=p.locator('[data-palette-field=memo]');target=p.locator('[data-view-field=code]');palette.scroll_into_view_if_needed();target.scroll_into_view_if_needed();a=palette.bounding_box();z=target.bounding_box();p.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2);p.mouse.down();p.mouse.move(z['x']+25,z['y']+35,steps=12);p.mouse.move(z['x']+26,z['y']+36);p.mouse.up();(OUT/'drag-events.json').write_text(json.dumps(p.evaluate('window.dragTrace'),ensure_ascii=False,indent=2),'utf8');expect(p.locator('[data-view-field]').first).to_have_attribute('data-view-field','memo');t.check('Layout editor can move existing field to desired location',True)
    p.get_by_role('button',name='保存草稿',exact=True).click();expect(p.locator('.studio-tools')).to_contain_text('草稿已保存');p.get_by_role('button',name='发布',exact=True).click()
    with p.expect_response(lambda r:r.url.endswith('/publish') and r.request.method=='POST') as response:p.locator('.el-message-box').get_by_role('button',name='确认发布',exact=True).click()
    assert response.value.status==200,response.value.text();t.check('UI publishes V2 without rewriting V1',response.value.json()['published_version']==2 and t.req('GET','/admin/models/'+mid+'/versions/1')==original)
    p.screenshot(path=str(OUT/'model-layout.png'),full_page=True)
    p.goto('http://127.0.0.1:15174/ledgers?model='+mid);p.get_by_role('button',name='视图与统计',exact=True).click();p.get_by_role('button',name='＋ 添加卡片',exact=True).click();p.get_by_role('button',name='1. 新统计卡片',exact=True).click();p.get_by_label('卡片名称',exact=True).fill('回归单据数');p.get_by_role('button',name='＋ 添加卡片',exact=True).click()
    p.get_by_label('电脑显示行数',exact=True).fill('2');p.get_by_label('电脑显示行数',exact=True).press('Tab');expect(p.locator('.metric-preview-row')).to_have_count(2)
    with p.expect_response(lambda r:r.url.endswith('/api/admin/ledgers/'+mid) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存并发布台账',exact=True).click()
    ledger=response.value.json();assert response.value.status==200,ledger;t.check('Ledger cards independently publish row count and labels',ledger['configuration']['workspace']['metrics'][0]['label']=='回归单据数' and ledger['configuration']['workspace']['appearance']['metricRows']==2)
    t.check('Ledger publication preserves model draft and published schema',t.req('GET','/admin/models/'+mid)['published_version']==2)
    p.get_by_role('button',name='查询列表',exact=True).click();p.get_by_role('button',name='预览列表数据',exact=True).click();expect(p.locator('.ledger-preview')).to_be_visible();expect(p.locator('.ledger-preview .el-table__empty-block')).to_be_visible();t.check('Empty ledger preview renders actual zero total',p.locator('.ledger-preview .el-table__body tr').count()==0)
    p.goto('http://127.0.0.1:15174/browsers');p.get_by_placeholder('搜索名称或浏览框 ID',exact=True).fill('sys_person');r=p.get_by_role('row').filter(has_text='sys_person');expect(r).to_have_count(1);r.get_by_role('button',name='预览',exact=True).click();expect(p.get_by_label('浏览框搜索',exact=True)).to_be_visible();p.locator('.picker-body tbody tr').first.click();p.get_by_role('button',name='确认选择',exact=True).click();expect(p.get_by_label('浏览框搜索',exact=True)).not_to_be_visible();t.check('Built-in personnel browser preview can query and select full row',True)
    p.screenshot(path=str(OUT/'browser-preview.png'),full_page=True);t.check('Admin actions have no uncaught JavaScript errors',not errors)
   except Exception:
    p.screenshot(path=str(OUT/'failure.png'),full_page=True);(OUT/'failure.txt').write_text(p.locator('body').inner_text()+'\n'+json.dumps(errors),'utf8');raise
   finally:
    c.close();b.close()
    for kind,cid in reversed(cats):
     cur=t.req('GET','/admin/engine-categories/'+kind+'/'+cid);t.req('DELETE','/admin/engine-categories/'+kind+'/'+cid+'?version='+str(cur['version']))


if __name__=='__main__':main()
