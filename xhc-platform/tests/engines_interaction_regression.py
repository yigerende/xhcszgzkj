"""Current PC/H5 business pages, real scripts, scan/photo, attachments and approvals."""
import json,uuid,time
import qrcode
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,call
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/engines-full-regression-20261117/interactions'


def main():
 with EngineCase(OUT) as t:
  script=t.script('''if(sdk.event==='LOAD')sdk.notify('回归脚本已加载');
if(sdk.event==='CHANGE'&&sdk.field==='title')sdk.setValue('memo','联动:'+sdk.getValue('title'));
if(sdk.event==='ROW_ADD')sdk.setRowValue('lines',sdk.context.rowIndex,'note','新增明细');
if(sdk.event==='CHANGE'&&sdk.field==='lines.qty')sdk.setRowValue('lines',sdk.context.rowIndex,'note','数量:'+sdk.getRowValue('lines',sdk.context.rowIndex,'qty'));
if(sdk.event==='BEFORE_SAVE'&&!sdk.getValue('title'))sdk.setError('title','请填写标题');
if(sdk.event==='BEFORE_APPROVE')sdk.setValue('memo','审批脚本完成');''')
  fs=[field('title'),field('memo'),field('quantity','number'),field('price','money'),field('total','money',calculation=dict(op='MULTIPLY',left='quantity',right='price',scale=2)),field('choice','select'),field('person','person'),field('code',scan=dict(formats=['QR_CODE'],mode='JSON',key='code')),field('files','attachment'),field('lines','subtable',config=dict(fields=[field('item'),field('qty','number'),field('note'),field('due','date'),field('unit_price','money'),field('extra')]))]
  schema=dict(titleField='title',columns=2,fields=fs,presentation=dict(columns=2,horizontalPadding=24,mobileHorizontalPadding=10,styleTemplate='enterprise',events=[dict(event=e,scriptId=script['id'],version=1) for e in ['LOAD','CHANGE','ROW_ADD','ROW_REMOVE','BEFORE_SAVE','BEFORE_APPROVE']],rules=[dict(id='restrict',name='数量大于五只允许A',match='ALL',conditions=[dict(field='quantity',op='GT',value=5)],effects=[dict(type='OPTIONS',field='choice',options=['A'])])]),workspace=dict(views=[dict(id='main',name='TEMP 全面交互台账',type='LIST',columns=['title','quantity','total','choice'])],relations=[],metrics=[dict(id='count',label='总单据',source='SELF',op='COUNT')],appearance=dict(metricRows=1,mobileMetricRows=1)),view=dict(columns=[dict(field=k,width=150) for k in ['title','quantity','total','choice']],filters=['choice'],sort='number',direction='DESC',detailLinks=['title']))
  m=t.model('interaction',schema);mid=m['id'];t.menu(mid)
  for i in range(12):t.record(mid,dict(title='TEMP 列表 '+str(i),quantity=i+1,price=2,choice='A'))
  def node(id):return dict(id=id,name=id,kind='APPROVAL',approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields={f['key']:'READ' if id=='narchive' else 'EDIT' for f in fs},before=[],after=[])
  f=t.flow('ui_flow',dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=[node('nreview')],routing=[dict(node='nreview')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS']))
  errors=[];measures=[]
  with sync_playwright() as pw:
   b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1536,height=960),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in t.a.cookies]);p=c.new_page();p.set_default_timeout(20000);expect.set_options(timeout=15000);p.on('pageerror',lambda e:errors.append(str(e)))
   try:
    for mobile,base in [(False,'http://127.0.0.1:5173'),(True,'http://127.0.0.1:15175/m')]:
     label='H5' if mobile else 'PC';p.set_viewport_size(dict(width=390 if mobile else 1536,height=844 if mobile else 960));url=base+'/ledger/'+mid
     started=time.perf_counter();p.goto(url);expect(p.locator('.mw-rows')).to_have_attribute('aria-busy','false');expect(p.locator('.page-bar')).to_contain_text('1 / 2');measures.append(dict(surface=label,operation='open-list',ms=round((time.perf_counter()-started)*1000)))
     p.get_by_label('下一页',exact=True).click();expect(p.locator('.page-bar')).to_contain_text('2 / 2');t.check(label+' actual list changes backend page',True)
     p.get_by_label('每页条数',exact=True).select_option('50');expect(p.locator('.page-bar')).to_contain_text('1 / 1');t.check(label+' page size change resets to page one',True)
     p.get_by_label('搜索记录',exact=True).fill('definitely-missing');p.locator('.mw-search button').click();expect(p.locator('.mw-empty b')).to_have_text('暂无业务记录');t.check(label+' empty search state renders cleanly',True)
     p.get_by_label('搜索记录',exact=True).fill('');p.locator('.mw-search button').click();editable=p.locator('[data-detail-field=title]').filter(has_text='TEMP 列表 11');expect(editable).to_be_visible();editable.click();expect(p.get_by_role('button',name='编辑记录',exact=True)).to_be_visible();t.check(label+' title click opens complete detail',p.get_by_role('button',name='编辑记录',exact=True).is_visible())
     p.get_by_role('button',name='操作记录',exact=True).click();expect(p.locator('.mw-history')).not_to_have_count(0);t.check(label+' record history is real paginated history',True)
     p.goto(url+'?record=new');expect(p.get_by_label('title',exact=True)).to_be_visible();expect(p.get_by_text('回归脚本已加载',exact=True).first).to_be_visible()
     p.get_by_label('title',exact=True).fill('TEMP '+label+' events');expect(p.get_by_label('memo',exact=True)).to_have_value('联动:TEMP '+label+' events');t.check(label+' LOAD and CHANGE execute actual isolated script',True)
     p.get_by_label('quantity',exact=True).fill('6');p.get_by_label('price',exact=True).fill('12.35');expect(p.get_by_label('choice',exact=True).locator('option[value=B]')).to_have_count(0)
     p.get_by_label('quantity',exact=True).fill('2');expect(p.get_by_label('choice',exact=True).locator('option[value=B]')).to_have_count(1);p.get_by_label('choice',exact=True).select_option('B');t.check(label+' conditional options shrink and restore',True)
     p.get_by_label('选择person',exact=True).click();expect(p.get_by_label('浏览框搜索',exact=True)).to_be_visible();p.locator('.picker-cards button' if mobile else '.picker-body tbody tr').first.click()
     if p.get_by_role('button',name='确认选择',exact=True).count():p.get_by_role('button',name='确认选择',exact=True).click()
     expect(p.get_by_label('浏览框搜索',exact=True)).not_to_be_visible();t.check(label+' personnel picker accepts whole-row/card click',True)
     p.get_by_role('button',name='＋ 添加明细',exact=True).click();expect(p.get_by_label('note',exact=True)).to_have_value('新增明细');p.get_by_label('qty',exact=True).fill('3');expect(p.get_by_label('note',exact=True)).to_have_value('数量:3');p.get_by_label('item',exact=True).fill('USB PD')
     p.get_by_role('button',name='＋ 添加明细',exact=True).click();expect(p.locator('.detail-table article')).to_have_count(2);p.get_by_role('button',name='移除此行',exact=True).last.click();expect(p.locator('.detail-table article')).to_have_count(1);t.check(label+' detail add/change/remove lifecycle preserves correct row',True)
     p.locator('input[type=file]').first.set_input_files(dict(name='regression.txt',mimeType='text/plain',buffer=b'temporary regression attachment'))
     expect(p.get_by_role('button',name='regression.txt',exact=True)).to_be_visible();t.check(label+' real attachment upload resolves before save',True)
     p.get_by_label('扫码录入code',exact=True).click();expect(p.locator('dialog.scan-dialog')).to_be_visible();qr=OUT/(label+'-qr.png');qrcode.make('{"code":"00123"}').save(qr);p.get_by_label('选择二维码或条码照片',exact=True).set_input_files(str(qr));expect(p.locator('.scan-result strong')).to_have_text('00123');p.get_by_role('button',name='确认填入',exact=True).click();expect(p.get_by_label('code',exact=True)).to_have_value('00123');t.check(label+' QR image scan preserves leading zeros',True)
     if mobile:
      for width in [320,375,390,430]:
       p.set_viewport_size(dict(width=width,height=844));t.check('H5 main form fits '+str(width),p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
      p.set_viewport_size(dict(width=390,height=844));expect(p.get_by_role('scrollbar')).to_be_visible();t.check('H5 wide details scroll inside their own row',p.locator('.detail-rows-scroll').count()>0)
     p.screenshot(path=str(OUT/(label+'-form.png')),full_page=True)
     # Save immediately following a change must flush pending script work.
     p.get_by_label('title',exact=True).fill('TEMP '+label+' saved')
     with p.expect_response(lambda r:r.url.endswith('/api/models/'+mid+'/records') and r.request.method=='POST') as response:p.get_by_role('button',name='保存记录',exact=True).click()
     payload=response.value.json();assert response.value.status==200,payload;t.fx.register('records',payload['id']);expect(p.get_by_role('button',name='编辑记录',exact=True)).to_be_visible()
     t.check(label+' immediate save flushes events and computes exact values',payload['data']['memo']=='联动:TEMP '+label+' saved' and payload['data']['total']==24.7 and payload['data']['code']=='00123' and len(payload['data']['lines'])==1)
     p.get_by_role('button',name='编辑记录',exact=True).click();p.get_by_label('title',exact=True).fill('TEMP unsaved');p.locator('.mw-back').click()
     dialog=p.locator('.van-dialog' if mobile else '.el-message-box');expect(dialog).to_be_visible();dialog.get_by_role('button',name='取消',exact=True).click();expect(p.get_by_label('title',exact=True)).to_have_value('TEMP unsaved');t.check(label+' unsaved leave cancellation preserves input',True)
     p.get_by_role('button',name='取消编辑',exact=True).click();dialog.get_by_role('button',name='确认' if mobile else '确定',exact=True).click();expect(p.get_by_role('button',name='编辑记录',exact=True)).to_be_visible()
     # Full application and approval document, including route/status/history, use same runtime.
     p.goto(base+'/requests/new?flow='+f['id']);expect(p.locator('.workflow-document')).to_be_visible();p.get_by_label('title',exact=True).fill('TEMP '+label+' approval');p.get_by_label('quantity',exact=True).fill('2');p.get_by_label('price',exact=True).fill('3');p.get_by_role('tab',name='流程图',exact=True).click();expect(p.locator('.route-preview')).to_be_visible();p.get_by_role('tab',name='流程表单',exact=True).click()
     p.get_by_role('button',name='提交审批',exact=True).click();dialog=p.locator('.van-dialog' if mobile else '.el-message-box')
     with p.expect_response(lambda r:r.url.endswith('/api/flows/runs') and r.request.method=='POST') as response:dialog.get_by_role('button',name='确认' if mobile else '确定',exact=True).click()
     run=response.value.json();assert response.value.status==200,run;t.fx.register('runs',run['id']);expect(p.get_by_role('button',name='通过审批',exact=True)).to_be_visible();t.check(label+' application submits to a real full-page workflow',p.locator('.app-shell').count()==0)
     p.get_by_role('button',name='通过审批',exact=True).click()
     with p.expect_response(lambda r:r.url.endswith('/decision') and r.request.method=='POST') as response:dialog.get_by_role('button',name='确认' if mobile else '确定',exact=True).click()
     assert response.value.status==200,response.value.text();done=t.req('GET','/flows/runs/'+run['id']);t.check(label+' approval executes BEFORE_APPROVE and archives real workflow',done['status']=='APPROVED' and done['data']['memo']=='审批脚本完成')
     p.goto(p.url.split('?')[0]+'?run='+run['id']);expect(p.locator('.workflow-document')).to_be_visible()
     for name in ['审批记录','流程状态']:
      p.get_by_role('tab',name=name,exact=True).click();t.check(label+' '+name+' tab responds',p.get_by_role('tab',name=name,exact=True).get_attribute('aria-selected')=='true')
     p.screenshot(path=str(OUT/(label+'-workflow-status.png')),full_page=True)
    t.check('No uncaught errors across real PC and H5 operations',not errors)
   except Exception:
    p.screenshot(path=str(OUT/'failure.png'),full_page=True);(OUT/'failure.txt').write_text(p.locator('body').inner_text()+'\nERRORS '+str(errors),'utf8');raise
   finally:c.close();b.close();(OUT/'measurements.json').write_text(json.dumps(measures,indent=2),'utf8')
if __name__=='__main__':main()
