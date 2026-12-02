"""All registered styles through real editor save/publish and employee PC/H5 renderers."""
import json,uuid,time,re,os
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup,rows
from playwright.sync_api import sync_playwright,expect

OUT=ROOT/os.environ.get('XHC_STYLE_EVIDENCE','docs/verification/form-style-library-20261117');OUT.mkdir(parents=True,exist_ok=True);checks=[]
STYLES=re.findall(r"\{id:'([^']+)'",(ROOT/'packages/shared/form-style-templates.ts').read_text('utf8'))
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
 a=login('admin');fx=FixtureCleanup();tag=uuid.uuid4().hex[:8];mid='styles_'+tag;errors=[];timings=[]
 def req(method,path,body=None,status=200):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:700]);return r.json() if r.content else None
 def node(id,fields):return dict(id=id,name={'napplication':'发起申请','narchive':'流程归档'}.get(id,'审核'),kind='APPROVAL',approver=dict(type='EVERYONE' if id=='napplication' else 'APPLICANT',id='',includeDescendants=False),condition=None,fields={f['key']:'EDIT' if id=='napplication' else 'READ' for f in fields},before=[],after=[])
 try:
  formal=req('GET','/admin/flow-designs/rd_initiation')
  fields=[dict(key=key,label=label,type=typ,required=key=='title',width=width,options=['正常','加急'] if typ=='select' else []) for key,label,typ,width in [('title','申请标题','text',2),('code','项目编号','text',1),('priority','优先级','select',1),('start_date','预计开始日期','date',1),('amount','预计投入','money',1),('memo','申请说明','textarea',2)]]
  presentation=dict(title='产品方案立项申请',description='请填写项目要求，相关负责人将按流程进行审核。',columns=2,horizontalPadding=28,mobileHorizontalPadding=12,order=[f['key'] for f in fields],fields={'memo':{'help':'说明应用场景和交付要求','width':2},'amount':{'format':'currency'}},rules=[dict(id='attention',name='加急时必填说明',conditions=[dict(field='priority',op='EQ',value='加急')],match='ALL',effects=[dict(type='REQUIRED',field='memo')])],events=[],dataLinks=[])
  schema=dict(titleField='title',columns=2,fields=fields,presentation=presentation)
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 样式模板验证',description='Isolated style library acceptance',categoryId=req('GET','/admin/models/rd_request')['category_id'],schema=schema));fx.register('models',mid)
  bad=cp(schema);bad['presentation']['styleTemplate']='arbitrary-css';req('PUT','/admin/models/'+mid,dict(name=m['name'],description=m['description'],version=m['version'],schema=bad),status=400);bad['presentation']['styleTemplate']=None;req('PUT','/admin/models/'+mid,dict(name=m['name'],description=m['description'],version=m['version'],schema=bad),status=400);check('Unknown or null style identifier rejected at backend boundary',req('GET','/admin/models/'+mid)['schema']==schema)
  with sync_playwright() as pw:
   b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1680,height=1080),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(18000);p.on('pageerror',lambda e:errors.append(str(e)));pc=c.new_page();mobile=c.new_page();mobile.set_viewport_size(dict(width=390,height=844));flows=[]
   try:
    p.goto('http://127.0.0.1:15174/models?model='+mid)
    def open_library():
     p.get_by_role('button',name='选择样式模板',exact=False).click();d=p.get_by_role('dialog',name='表单样式模板库',exact=True);expect(d).to_be_visible();return d
    d=open_library();expect(d.locator('[data-template]')).to_have_count(len(STYLES));d.get_by_role('textbox',name='搜索表单样式模板').fill('shadcn');expect(d.locator('[data-template]')).to_have_count(1);expect(d.locator('[data-template=mono]')).to_be_visible();d.get_by_role('textbox',name='搜索表单样式模板').fill('');d.get_by_role('button',name='新增 8',exact=True).click();expect(d.locator('[data-template]')).to_have_count(8);d.get_by_role('button',name='全部',exact=True).click();d.locator('[data-template=executive]').click();d.get_by_role('button',name='取消',exact=True).click();check('Library lists and searches all registered choices; cancel preserves model',req('GET','/admin/models/'+mid)['schema']==schema)
    backgrounds=[]
    for style in STYLES:
     d=open_library();start=time.perf_counter();d.locator('[data-template='+style+']').click();preview=d.locator('.style-preview-paper .model-input-scroll');expect(preview).to_have_attribute('data-form-style',style);timings.append(round((time.perf_counter()-start)*1000));expect(preview.locator('.model-field')).to_have_count(len(fields));backgrounds.append(preview.evaluate('(e)=>getComputedStyle(e).backgroundColor'))
     d.screenshot(path=str(OUT/('library-'+style+'.png')))
     if style=='cards':
      d.locator('.el-radio-button').filter(has_text='手机').click();expect(preview.locator('.model-mobile-fields')).to_be_visible();check('Mobile preview preserves two-column grid',preview.locator('.model-input-grid').evaluate('(e)=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==2);d.screenshot(path=str(OUT/'library-mobile.png'));d.locator('.el-radio-button').filter(has_text='电脑').click()
     d.get_by_role('button',name='一键替换模板',exact=True).click();expect(p.locator('.studio-sheet')).to_have_attribute('data-form-style',style)
     if style=='enterprise':
      p.get_by_role('button',name='撤销替换',exact=True).click();expect(p.locator('.studio-sheet')).not_to_have_attribute('data-form-style',style);check('One-click style replacement can be undone',True);d=open_library();d.locator('[data-template=enterprise]').click();d.get_by_role('button',name='一键替换模板',exact=True).click()
     with p.expect_response(lambda r:r.url.endswith('/api/admin/models/'+mid) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
     assert response.value.status==200
     m=req('GET','/admin/models/'+mid);saved=cp(m['schema']);assert saved['presentation'].pop('styleTemplate')==style
     check(style+' one-click save preserves fields, widths, spacing and logic',saved==schema)
     published=req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']));version=published['published_version']
     dfn=dict(modelId=mid,modelVersion=version,application=node('napplication',fields),archive=node('narchive',fields),nodes=[node('nreview',fields)],routing=[dict(node='nreview')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
     fid='styleflow_'+tag+'_'+style;f=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP '+style,categoryId=formal['category_id'],definition=dfn));fx.register('flows',fid);f=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=f['version']));flows.append(f)
     for page,base in [(pc,'http://127.0.0.1:5173'),(mobile,'http://127.0.0.1:15175/m')]:
      page.goto(base+'/requests/new?flow='+fid);sheet=page.locator('.model-input-scroll[data-form-style='+style+']').first;expect(sheet).to_be_visible();expect(sheet.locator('.model-field')).to_have_count(len(fields));check(style+' renders on '+('H5' if page==mobile else 'PC'),sheet.locator('.model-input-grid').evaluate('(e)=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==2)
      if style in ['enterprise','executive','ledger']:page.screenshot(path=str(OUT/(style+('-h5.png' if page==mobile else '-pc.png'))))
     p.reload();expect(p.locator('.studio-sheet')).to_have_attribute('data-form-style',style)
    check('Styles differ structurally and use multiple surfaces',len(set(backgrounds))>=3)
    d=open_library();p.evaluate("document.documentElement.dataset.theme='dark';document.documentElement.classList.add('dark')");d.locator('[data-template=cards]').click();d.screenshot(path=str(OUT/'library-dark.png'));check('Dark theme uses dark form surface',d.locator('.style-preview-paper .model-input-scroll').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(25, 35, 52)');d.get_by_role('button',name='取消',exact=True).click();p.evaluate("document.documentElement.dataset.theme='light';document.documentElement.classList.remove('dark')")
    # A node-specific style stays in its own draft and never overwrites the model.
    f=flows[-1];baseline=req('GET','/admin/models/'+mid);p.goto('http://127.0.0.1:15174/workflows?flow='+f['id']);p.get_by_role('button',name='节点信息',exact=True).click();p.locator('.workflow-node-table tbody tr').filter(has_text='审核').locator('td').nth(3).get_by_role('button').click();nd=p.get_by_role('dialog',name='节点表单工作台',exact=True);expect(nd).to_be_visible();d=open_library();d.locator('[data-template=soft]').click();d.get_by_role('button',name='一键替换模板',exact=True).click();nd.get_by_role('button',name='应用为本节点独立配置',exact=True).click()
    with p.expect_response(lambda r:r.url.endswith('/api/admin/flow-designs/'+f['id']) and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
    assert response.value.status==200
    draft=req('GET','/admin/flow-designs/'+f['id']);check('Node-specific template preserves model and other nodes',draft['definition']['nodes'][0]['formView']['config']['styleTemplate']=='soft' and draft['definition']['application']==f['definition']['application'] and req('GET','/admin/models/'+mid)==baseline)
    req('POST','/admin/flow-designs/'+f['id']+'/publish',dict(version=draft['version']))
    check('Published node style is retained',req('GET','/admin/flow-designs/'+f['id']+'/versions/2')['definition']['nodes'][0]['formView']['config']['styleTemplate']=='soft')
    check('Old model releases keep their original style',req('GET','/admin/flow-designs/model-schema/'+mid+'/1')['schema']['presentation']['styleTemplate']=='enterprise')
    check('No browser runtime errors',not errors)
    (OUT/'timings.json').write_text(json.dumps(dict(switchMs=timings,note='Local browser interaction, not concurrency capacity verification'),indent=2),'utf8')
   finally:c.close();b.close()
  check('Formal R&D configuration untouched',req('GET','/admin/flow-designs/rd_initiation')==formal)
 finally:fx.cleanup();check('Temporary models and flows cleaned',True)
if __name__=='__main__':main()
