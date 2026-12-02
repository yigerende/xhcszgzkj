"""Preview isolation, continuous forms and detail-only horizontal scrolling."""
import json, uuid, os, re
from copy import deepcopy
from smoke import ROOT, login, call
from fixture_cleanup import FixtureCleanup, rows
from playwright.sync_api import sync_playwright, expect

OUT=ROOT/os.environ.get('XHC_DETAIL_EVIDENCE','docs/verification/form-preview-details-20261117')
OUT.mkdir(parents=True,exist_ok=True)
STYLES=re.findall(r"\{id:'([^']+)'",(ROOT/'packages/shared/form-style-templates.ts').read_text('utf8'))
NEW_STYLES=['mono','aurora','filled','contract','outline','mint','ruled','studio']
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)))
 (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 print(('PASS ' if ok else 'FAIL ')+name,flush=True)
 assert ok,name

def main():
 a=login('admin');fx=FixtureCleanup();tag=uuid.uuid4().hex[:8];mid='preview_'+tag;fid='previewflow_'+tag
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
  assert r.status_code==200,(r.status_code,r.text[:500]);return r.json() if r.content else None
 def field(key,label,typ='text',width=1,**extra):return dict(key=key,label=label,type=typ,width=width,required=False,options=['正常','加急'] if typ=='select' else [],**extra)
 detail=[field('item','项目名称',width=2),field('qty','数量','number'),field('price','单价','money'),field('priority','优先级','select'),field('due','预计完成','date'),field('file','附件','attachment')]
 fields=[field('title','申请标题',group='基本信息'),field('memo','业务说明',group='业务信息'),field('other','补充信息',group='相关信息'),field('confidential','节点隐藏字段',group='基本信息'),field('items','明细表','subtable',width=2,config={'fields':detail},group='业务信息')]
 schema=dict(titleField='title',columns=2,fields=fields,presentation=dict(title='表单预览验证',columns=2,horizontalPadding=24,mobileHorizontalPadding=12,groupDisplay='tabs',order=['title','memo','other','confidential','items'],styleTemplate='enterprise',fields={},events=[],dataLinks=[],rules=[dict(id='hide_price',name='首行隐藏单价',conditions=[dict(field='items.qty',op='EQ',value=10)],match='ALL',effects=[dict(type='HIDDEN',field='items.price')])]))
 fields[0]['required']=True
 schema['presentation']['fields']={f['key']:{'group':f.pop('group')} for f in fields}
 def node(id):return dict(id=id,name='申请' if id=='napplication' else '归档' if id=='narchive' else '审核',kind='APPROVAL',approver=dict(type='EVERYONE' if id=='napplication' else 'APPLICANT',id='',includeDescendants=False),fields={f['key']:'EDIT' for f in fields},condition=None,before=[],after=[])
 try:
  formal=req('GET','/admin/flow-designs/rd_initiation')
  schema['presentation']['styleTemplate']='studio'
  model=req('POST','/admin/models',dict(id=mid,name='TEMP 预览与明细布局',description='Isolated visual regression',categoryId=req('GET','/admin/models/rd_request')['category_id'],schema=schema));fx.register('models',mid)
  published=req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
  definition=dict(modelId=mid,modelVersion=published['published_version'],application=node('napplication'),archive=node('narchive'),nodes=[node('nreview')],routing=[dict(node='nreview')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  definition['nodes'][0]['fields'].update(confidential='HIDDEN',title='READ')
  flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 预览流程',categoryId=formal['category_id'],definition=definition));fx.register('flows',fid)
  req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
  baseline=req('GET','/admin/models/'+mid);errors=[];writes=[]
  with sync_playwright() as pw:
   b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1660,height=1050),reduced_motion='reduce')
   c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies])
   p=c.new_page();p.set_default_timeout(15000);p.on('pageerror',lambda e:errors.append(str(e)))
   p.on('request',lambda r:writes.append(r.url) if r.method in ['PUT','DELETE'] or r.method=='POST' and any(x in r.url for x in ['/model-records','/workflow','/files','/form-links','/form-events']) else None)
   def library():
    p.get_by_role('button',name='选择样式模板',exact=False).click();d=p.get_by_role('dialog',name='表单样式模板库',exact=True);expect(d).to_be_visible();return d
   def continuous(scope):
    expect(scope.locator('.form-group-tabs,.form-group-heading')).to_have_count(0)
    for label in ['申请标题','业务说明','补充信息']:expect(scope.get_by_label(label,exact=True)).to_be_visible()
   def row_layout(scope):
    result=scope.locator('.detail-rows>article').evaluate_all('els=>els.map(row=>{const cells=[...row.querySelectorAll(".model-field")];return {tops:cells.map(c=>Math.round(c.getBoundingClientRect().top)),count:cells.length}})')
    assert result and all(len(set(x['tops']))==1 for x in result),result
   try:
    p.goto('http://127.0.0.1:15174/models?model='+mid)
    d=library();continuous(d);expect(d.locator('.detail-rows>article')).to_have_count(2)
    expect(d.get_by_label('数量',exact=True).nth(0)).to_have_value('10');expect(d.get_by_label('数量',exact=True).nth(1)).to_have_value('20')
    expect(d.get_by_label('单价',exact=True)).to_have_count(1)
    check('Two typed preview details; per-row hidden value remains absent',True)
    for style in STYLES:
     d.locator('[data-template='+style+']').click()
     for device in ['电脑','手机']:
      d.locator('.el-radio-button').filter(has_text=device).click();continuous(d);expect(d.locator('.detail-rows>article')).to_have_count(2);row_layout(d)
      root=d.locator('.style-preview-paper>.model-input-scroll')
      assert root.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
      overflowing=d.locator('.detail-rows-scroll').evaluate('(e)=>e.scrollWidth>e.clientWidth+1')
      expect(d.get_by_role('scrollbar',name='明细表横向滚动')).to_be_visible() if overflowing else expect(d.locator('.horizontal-scrollbar')).to_be_hidden()
      assert d.locator('.style-preview-paper input').evaluate_all('els=>els.every(e=>e.inert)')
      if style in NEW_STYLES:d.screenshot(path=str(OUT/(style+('-h5.png' if device=='手机' else '-pc.png'))))
     check(style+' PC/H5 keep two rows, single-line details and contained scrolling',True)
    p.evaluate("document.documentElement.dataset.theme='dark';document.documentElement.classList.add('dark')")
    for style in NEW_STYLES:
     d.locator('[data-template='+style+']').click()
     assert d.locator('.style-preview-paper>.model-input-scroll').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(25, 35, 52)'
     row_layout(d);d.screenshot(path=str(OUT/(style+'-dark.png')))
     check(style+' dark preview retains readable surfaces and detail row layout',True)
    p.evaluate("document.documentElement.dataset.theme='light';document.documentElement.classList.remove('dark')")
    d.locator('[data-template=enterprise]').click();d.locator('.detail-rows-scroll').scroll_into_view_if_needed();d.screenshot(path=str(OUT/'library-mobile.png'))
    bar=d.get_by_role('scrollbar',name='明细表横向滚动');expect(bar).to_be_visible();bar.focus();bar.press('End');assert d.locator('.detail-rows-scroll').evaluate('(e)=>Math.abs(e.scrollLeft-(e.scrollWidth-e.clientWidth))<2');bar.press('Home');assert d.locator('.detail-rows-scroll').evaluate('(e)=>e.scrollLeft===0')
    thumb=bar.locator('.horizontal-scroll-thumb').bounding_box();track=bar.bounding_box();p.mouse.move(thumb['x']+thumb['width']/2,thumb['y']+thumb['height']/2);p.mouse.down();p.mouse.move(track['x']+track['width']-2,track['y']+track['height']/2,steps=12);p.mouse.up();assert d.locator('.detail-rows-scroll').evaluate('(e)=>e.scrollLeft>0')
    check('Persistent detail scrollbar supports drag and keyboard in readonly preview',True)
    bar.focus();bar.press('Home')
    d.locator('.detail-rows-scroll').hover();p.mouse.wheel(500,0);p.wait_for_timeout(150)
    check('Preview detail scroll remains interactive despite inert inputs',d.locator('.detail-rows-scroll').evaluate('(e)=>e.scrollLeft>0'))
    d.locator('.el-radio-button').filter(has_text='电脑').click();d.locator('.detail-rows-scroll').scroll_into_view_if_needed();d.screenshot(path=str(OUT/'library-pc.png'))
    widths=d.get_by_label('数量',exact=True).evaluate_all('els=>els.map(e=>e.getBoundingClientRect().width)');check('Detail quantity inputs are compact without changing field values',all(90<=w<160 for w in widths))
    d.get_by_role('button',name='取消',exact=True).click()
    p.get_by_role('button',name='预览',exact=True).click();ep=p.get_by_role('dialog',name='员工表单预览',exact=True)
    for device in ['电脑','手机']:ep.locator('.el-radio-button').filter(has_text=device).click();continuous(ep)
    check('Employee form preview displays every group continuously on both devices',True)
    ep.locator('.el-dialog__headerbtn').click()
    p.get_by_role('button',name='表单联动',exact=True).click();p.get_by_role('tab',name='交互预览',exact=True).click();continuous(p.locator('.view-preview'))
    check('Form workbench preview is continuous',True)
    check('Preview and cancel do not save draft or call business mutations',req('GET','/admin/models/'+mid)==baseline and not writes)
    p.goto('http://127.0.0.1:15174/workflows?flow='+fid);p.get_by_role('button',name='节点信息',exact=True).click();p.locator('.workflow-node-table tbody tr').filter(has_text='审核').locator('td').nth(3).get_by_role('button').click()
    nd=p.get_by_role('dialog',name='节点表单工作台',exact=True);d=library();continuous(d);expect(d.get_by_label('节点隐藏字段',exact=True)).to_have_count(0);expect(d.get_by_label('申请标题',exact=True)).to_be_disabled();expect(d.locator('.detail-rows>article')).to_have_count(2)
    check('Node library respects hidden and readonly permissions',True);d.get_by_role('button',name='取消',exact=True).click();nd.get_by_role('tab',name='交互预览',exact=True).click();continuous(nd.locator('.view-preview'));expect(nd.get_by_label('节点隐藏字段',exact=True)).to_have_count(0)
    check('Node interactive preview preserves restrictions and continuous display',True)
    mobile=c.new_page();mobile.on('pageerror',lambda e:errors.append(str(e)));mobile.set_viewport_size(dict(width=390,height=844));mobile.goto('http://127.0.0.1:15175/m/requests/new?flow='+fid)
    expect(mobile.get_by_label('申请标题',exact=True)).to_be_visible();continuous(mobile)
    expect(mobile.locator('.detail-rows>article')).to_have_count(0)
    check('Real new request starts with no synthetic detail records',True)
    mobile.get_by_role('button',name='＋ 添加明细',exact=True).click();mobile.get_by_role('button',name='＋ 添加明细',exact=True).click()
    expect(mobile.locator('.detail-rows>article')).to_have_count(2)
    mobile.get_by_label('项目名称',exact=True).nth(0).fill('本地填写，不提交');mobile.get_by_label('数量',exact=True).nth(0).fill('10')
    for width in [320,375,390,430]:
     mobile.set_viewport_size(dict(width=width,height=844));row_layout(mobile)
     assert mobile.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
     assert mobile.locator('.model-input-scroll').first.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
     check(str(width)+'px phone page has no horizontal overflow; details stay one row',True)
    mobile.set_viewport_size(dict(width=390,height=844));mobile.locator('.detail-rows-scroll').scroll_into_view_if_needed();mobile.screenshot(path=str(OUT/'actual-mobile.png'))
    mobile.get_by_role('button',name='移除此行',exact=True).nth(0).click();expect(mobile.locator('.detail-rows>article')).to_have_count(1)
    check('Actual form still adds, edits and removes detail rows',True)
    # A style selection updates the PC/mobile style together without replacing a saved mobile layout.
    custom=deepcopy(schema);custom['presentation']['mobileLayout']=dict(styleTemplate='mint',columns=2,mobileHorizontalPadding=8,horizontalPadding=36,title='独立手机标题',order=['memo','title','other','confidential','items'],fields={'title':{'width':2,'help':'手机说明'}})
    req('PUT','/admin/models/'+mid,dict(name=baseline['name'],description=baseline['description'],version=baseline['version'],schema=custom))
    p.goto('http://127.0.0.1:15174/models?model='+mid)
    d=library();d.locator('[data-template=mono]').click();d.locator('.el-radio-button').filter(has_text='手机').click();expect(d.locator('.style-preview-paper>.model-input-scroll')).to_have_attribute('data-form-style','mono');d.get_by_role('button',name='一键替换模板',exact=True).click()
    p.get_by_role('button',name='撤销替换',exact=True).click()
    with p.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
    assert response.value.status==200
    check('Undo restores separate PC/mobile styles and the complete mobile layout',req('GET','/admin/models/'+mid)['schema']==custom)
    d=library();d.locator('[data-template=mono]').click();d.get_by_role('button',name='一键替换模板',exact=True).click()
    with p.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
    assert response.value.status==200
    expected=deepcopy(custom);expected['presentation']['styleTemplate']='mono';expected['presentation']['mobileLayout']['styleTemplate']='mono'
    check('Replacement changes only both style identifiers; mobile title, layout, spacing and rules preserved',req('GET','/admin/models/'+mid)['schema']==expected)
    check('No business record created by previews or unsubmitted input',not rows("SELECT id FROM model_record WHERE model_id='"+mid+"'"))
    check('Formal R&D draft and versions unchanged',req('GET','/admin/flow-designs/rd_initiation')==formal)
    check('No browser runtime errors',not errors)
   finally:c.close();b.close()
 finally:fx.cleanup()
 check('Temporary configurations cleaned by exact ID',True)

if __name__=='__main__':main()
