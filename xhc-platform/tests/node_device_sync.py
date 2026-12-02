"""Device-specific node layout editing, scoped multi-copy, history and real PC/H5 documents."""
import json
from copy import deepcopy as cp
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/engines-full-regression-20261117/node_device_sync'
def main():
 with EngineCase(OUT) as t:
  fs=[field('title'),field('amount','money'),field('secret')];schema=dict(titleField='title',columns=2,fields=fs)
  m=t.model('devices',schema);mid=m['id'];t.menu(mid)
  def layout(title,columns,style='enterprise'):return dict(title=title,columns=columns,styleTemplate=style,horizontalPadding=24,mobileHorizontalPadding=8,order=['amount','title','secret'],fields={f['key']:dict(width=1,label=f['label']) for f in fs})
  def node(id,name,config):return dict(id=id,name=name,approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields={f['key']:'HIDDEN' if f['key']=='secret' else 'READ' if id=='narchive' else 'EDIT' for f in fs},before=[],after=[],formView=dict(mode='CUSTOM',config=config))
  source=layout('SOURCE PC',3);source['mobileLayout']=layout('SOURCE MOBILE',2,'compact')
  # Strip shared-only properties from the mobile display override, as the UI does.
  other=layout('TARGET PC',2,'minimal');other['mobileLayout']=layout('TARGET MOBILE',4,'cards')
  nodes=[node('nsource','源审批节点',source),node('ntarget','目标审批节点',other)]
  d=dict(modelId=mid,modelVersion=1,nodes=nodes,application=node('napplication','申请节点',layout('APPLY PC',2)),archive=node('narchive','归档节点',layout('ARCHIVE PC',2)),beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],formLogic=dict(rules=[],dataLinks=[]))
  f=t.flow('devices',d);fid=f['id'];v1=t.req('GET','/admin/flow-designs/'+fid+'/versions/1');original=cp(f['definition'])
  invalid=cp(d);invalid['nodes'][0]['formView']['config']['mobileLayout']['fields']['title']['mode']='EDIT'
  t.req('PUT','/admin/flow-designs/'+fid,dict(version=f['version'],name=f['name'],definition=invalid),status=400);t.check('Backend rejects device-specific permission injection',True)
  with sync_playwright() as pw:
   b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1440,height=900));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in t.a.cookies]);p=c.new_page();p.set_default_timeout(16000);expect.set_options(timeout=16000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   try:
    p.goto('http://127.0.0.1:15174/workflows?flow='+fid);p.get_by_role('button',name='表单模板',exact=True).click()
    def save():
     with p.expect_response(lambda r:'/api/admin/flow-designs/'+fid in r.url and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
     assert response.value.status==200,response.value.text();return response.value.json()
    def sync(scope,names,cancel=False):
     p.get_by_role('button',name='同步到其他节点',exact=True).click();dialog=p.get_by_role('dialog',name='同步节点表单',exact=True);expect(dialog.get_by_role('button',name='同步到所选节点',exact=True)).to_be_disabled();dialog.locator('.el-radio-button').filter(has_text=scope).click()
     for name in names:dialog.locator('.el-checkbox').filter(has_text=name).click()
     if cancel:dialog.get_by_role('button',name='取消',exact=True).click()
     else:dialog.get_by_role('button',name='同步到所选节点',exact=True).click()
     expect(dialog).not_to_be_visible()
    p.get_by_role('button',name='移动端表单',exact=True).click();p.get_by_role('button',name='设计节点表单',exact=True).click();dialog=p.get_by_role('dialog',name='节点表单工作台');expect(dialog.locator('.node-editor-lock')).to_have_attribute('aria-busy','false');expect(dialog.locator('.view-sheet.phone')).to_be_visible();dialog.get_by_label('表单标题',exact=True).fill('SOURCE MOBILE EDITED');dialog.get_by_role('button',name='应用为本节点独立配置',exact=True).click();saved=save()
    source_saved=saved['definition']['nodes'][0]['formView']['config'];t.check('Editing mobile node changes only its independent display',source_saved['title']=='SOURCE PC' and source_saved['mobileLayout']['title']=='SOURCE MOBILE EDITED' and source_saved['columns']==3)
    sync('仅移动端',['目标审批节点','归档节点'],True);t.check('Cancel multi-copy leaves server draft untouched',t.req('GET','/admin/flow-designs/'+fid)['definition']==saved['definition'])
    sync('仅移动端',['目标审批节点','归档节点']);saved=save();target=saved['definition']['nodes'][1];archive=saved['definition']['archive']
    t.check('Mobile-only multi-copy keeps each target PC and node authorization',target['formView']['config']['title']=='TARGET PC' and archive['formView']['config']['title']=='ARCHIVE PC' and target['formView']['config']['mobileLayout']['title']=='SOURCE MOBILE EDITED' and archive['fields']==original['archive']['fields'])
    p.get_by_role('button',name='撤销上一步',exact=True).click();undone=save();t.check('One undo restores all copied targets together',undone['definition']['nodes'][1]['formView']==original['nodes'][1]['formView'] and undone['definition']['archive']['formView']==original['archive']['formView'])
    p.get_by_role('button',name='重做下一步',exact=True).click();save()
    sync('仅 PC',['目标审批节点']);saved=save();target=saved['definition']['nodes'][1]['formView']['config'];t.check('PC-only sync keeps the previous target mobile snapshot',target['title']=='SOURCE PC' and target['mobileLayout']['title']=='SOURCE MOBILE EDITED')
    sync('PC 和移动端',['申请节点']);saved=save();application=saved['definition']['application'];t.check('Both-device sync includes application without copying approvers or permissions',application['formView']['config']['title']=='SOURCE PC' and application['formView']['config']['mobileLayout']['title']=='SOURCE MOBILE EDITED' and application['approver']==original['application']['approver'] and application['fields']==original['application']['fields'])
    p.get_by_role('button',name='同步到其他节点',exact=True).click();dialog=p.get_by_role('dialog',name='同步节点表单');dialog.get_by_role('button',name='全选',exact=True).click();expect(dialog.locator('.el-checkbox.is-checked')).to_have_count(3);p.screenshot(path=str(OUT/'node-sync-dialog.png'));dialog.get_by_role('button',name='取消',exact=True).click();t.check('All-select excludes the source and includes terminal nodes',True)
    p.reload();p.get_by_role('button',name='表单模板',exact=True).click();p.get_by_role('button',name='移动端表单',exact=True).click();p.get_by_role('button',name='设计节点表单',exact=True).click();dialog=p.get_by_role('dialog',name='节点表单工作台');expect(dialog.get_by_label('表单标题',exact=True)).to_have_value('SOURCE MOBILE EDITED');p.screenshot(path=str(OUT/'mobile-node-designer.png'));dialog.get_by_role('button',name='取消',exact=True).click();t.check('Device layouts survive save and reload',True)
    saved=t.req('GET','/admin/flow-designs/'+fid);published=t.req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=saved['version']));version=published['published_version']
    start=t.req('GET','/flows/'+fid+'/start-schema?version='+str(version));t.check('Hidden field metadata filtered from both delivered presentations','secret' not in start['presentation']['fields'] and 'secret' not in start['presentation']['mobileLayout']['fields'] and 'secret' not in start['presentation']['mobileLayout']['order'])
    for mobile,base,title,cols in [(False,'http://127.0.0.1:5173','SOURCE PC',3),(True,'http://127.0.0.1:15175/m','SOURCE MOBILE EDITED',2)]:
     p.set_viewport_size(dict(width=390 if mobile else 1440,height=844 if mobile else 900));p.goto(base+'/requests/new?flow='+fid);expect(p.locator('.workflow-document')).to_be_visible();expect(p.locator('.form-view-heading h3')).to_have_text(title);grid=p.locator('.model-input-grid').first;expect(grid).to_be_visible();t.check(('H5' if mobile else 'PC')+' real application uses its own node layout',grid.evaluate('(e)=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==cols and p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
     p.get_by_label('title',exact=True).fill('TEMP device fill');p.get_by_label('amount',exact=True).fill('20');p.screenshot(path=str(OUT/('mobile-real-form.png' if mobile else 'pc-real-form.png')))
    t.check('Independent node UI has no browser exceptions',not errors)
   except Exception:
    p.screenshot(path=str(OUT/'failure.png'));(OUT/'failure.txt').write_text(p.locator('body').inner_text()[:16000],'utf8');raise
   finally:c.close();b.close()
  t.check('Previous published workflow remains unchanged',t.req('GET','/admin/flow-designs/'+fid+'/versions/1')==v1)
if __name__=='__main__':main()
