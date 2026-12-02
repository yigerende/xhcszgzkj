import json,uuid
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-editor-shortcuts-20261116';OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,value):
    checks.append(dict(name=name,passed=bool(value)));(OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if value else 'FAIL ')+name,flush=True);assert value,name

def main():
 a=login('admin');f=FixtureCleanup();mid='shortcut_'+uuid.uuid4().hex[:8];fid=mid+'_flow'
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(r.status_code,r.text[:400]);return r.json()
 try:
  formal=req('GET','/admin/flow-designs/rd_initiation');mc=req('GET','/admin/models/rd_request')['category_id'];fc=formal['category_id']
  schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 圆点与操作人验收',description='Temporary',categoryId=mc,schema=schema));f.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  def node(id):return dict(id=id,name=id,approver=dict(type='APPLICANT' if id in ['napplication','narchive'] else 'USER',id='' if id in ['napplication','narchive'] else 'admin',includeDescendants=False),condition=None,fields=dict(title='READ' if id=='narchive' else 'EDIT'),before=[],after=[])
  d=dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=[node('nfirst')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],connections=[{'id':'eentry','name':'提交','from':'napplication','to':'nfirst','condition':None},{'id':'eend','name':'完成','from':'nfirst','to':'narchive','condition':None}])
  req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 圆点配置',categoryId=fc,definition=d));f.register('flows',fid)
  serial=cp(d);del serial['connections'];serial['routing']=[dict(node='nfirst')];sid=mid+'_serial';req('POST','/admin/flow-designs',dict(id=sid,name='TEMP 串行圆点',categoryId=fc,definition=serial));f.register('flows',sid)
  with sync_playwright() as pw:
   b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1680,height=1100),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(12000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
   def save(id=fid):
    with p.expect_response(lambda r:'/api/admin/flow-designs/'+id in r.url and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
    assert response.value.status==200,response.value.text()[:500]
    return req('GET','/admin/flow-designs/'+id)['definition']
   try:
    p.goto('http://127.0.0.1:15174/workflows?flow='+fid);expect(p.locator('[data-graph-node]')).to_have_count(3)
    p.locator('[data-port="nfirst-right"]').click();expect(p.get_by_role('menu',name='新增并连接节点')).to_be_visible();p.screenshot(path=str(OUT/'node-port-menu.png'));p.keyboard.press('Escape');expect(p.get_by_role('menu',name='新增并连接节点')).to_have_count(0);check('Port menu cancellation leaves draft unchanged',save()==d)
    for kind,label in [('APPROVAL','审批节点'),('HANDLE','办理节点'),('COPY','抄送节点')]:
     p.locator('[data-port="nfirst-right"]').click();p.get_by_role('menuitem',name=label,exact=False).click();expect(p.locator('[data-graph-node]')).to_have_count(4);expect(p.locator('.connection-label')).to_have_count(3);check(kind+' creates node and outgoing edge',True)
     p.get_by_role('button',name='撤销上一步',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(3);check('One undo removes both '+kind+' node and edge',save().get('connections')==d['connections'])
    p.get_by_role('button',name='重做下一步',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(4);nid=p.locator('.connection-node.copy').get_attribute('data-graph-node')
    for _ in range(3):p.get_by_role('button',name='缩小画布',exact=True).click()
    port=p.locator('[data-port="'+nid+'-out"]');target=p.locator('[data-port="narchive-right"]');port.scroll_into_view_if_needed();target.scroll_into_view_if_needed();a1=port.bounding_box();a2=target.bounding_box();p.mouse.move(a1['x']+8,a1['y']+8);p.mouse.down();p.mouse.move(a2['x']+8,a2['y']+8,steps=15);p.mouse.up();expect(p.get_by_role('menu',name='新增并连接节点')).to_have_count(0);p.screenshot(path=str(OUT/'drag-connected.png'));expect(p.locator('.connection-label')).to_have_count(4);saved=save();check('New branch preserves original exits',saved['connections'][:2]==d['connections']);check('Drag still connects existing nodes without opening menu',any(e['from']==nid and e['to']=='narchive' for e in saved['connections']))
    p.reload();expect(p.locator('[data-graph-node]')).to_have_count(4);check('New connections persist after reload',req('GET','/admin/flow-designs/'+fid)['definition']==saved)
    p.locator('[data-port="narchive-left"]').click();expect(p.get_by_role('menu',name='新增并连接节点')).to_have_count(0);check('Archive cannot create outgoing nodes',True)
    p.get_by_role('button',name='节点信息',exact=True).click();p.locator('.workflow-node-table tbody tr').filter(has_text='nfirst').locator('td').nth(2).get_by_role('button').click();dialog=p.get_by_role('dialog',name='操作人设置 · nfirst',exact=True)
    expect(dialog.locator('.sources-table tbody tr')).to_have_count(1);expect(dialog.locator('.policy-advanced')).not_to_have_attribute('open','');dialog.screenshot(path=str(OUT/'compact-operators.png'))
    dialog.locator('.source-types').get_by_role('radio',name='发起人',exact=True).check();dialog.get_by_role('button',name='添加操作人设置',exact=True).click();expect(dialog.locator('.sources-table tbody tr')).to_have_count(2);dialog.get_by_role('button',name='＋ 操作组',exact=True).click();dialog.get_by_label('操作组名称',exact=True).fill('上级审批');dialog.get_by_role('radio',name='发起人上级',exact=True).check();dialog.get_by_role('button',name='添加操作人设置',exact=True).click();dialog.get_by_role('button',name='应用设置',exact=True).click();cfg=save();groups=cfg['nodes'][0]['approverPolicy']['groups'];check('Compact editor preserves legacy sources when adding groups',len(groups)==2 and [s['type'] for s in groups[0]['sources']]==['USER','APPLICANT'] and groups[1]['sources'][0]['type']=='MANAGER')
    p.locator('.workflow-node-table tbody tr').filter(has_text='nfirst').locator('td').nth(2).get_by_role('button').click();dialog.get_by_role('tab',name='上级审批').click();dialog.locator('.row-tools').get_by_role('button',name='编辑',exact=True).click();dialog.get_by_label('向上级数').fill('2');dialog.get_by_role('button',name='应用设置',exact=True).click();check('Apply includes pending source edit',save()['nodes'][0]['approverPolicy']['groups'][1]['sources'][0]['level']==2)
    p.goto('http://127.0.0.1:15174/workflows?flow='+sid);p.locator('[data-port="nfirst-right"]').click();p.get_by_role('menuitem',name='审批节点',exact=False).click();expect(p.get_by_role('button',name='转换',exact=True)).to_be_visible();p.get_by_role('button',name='取消',exact=True).click();check('Serial conversion cancellation preserves configuration',save(sid)==serial)
    p.locator('[data-port="nfirst-right"]').click();p.get_by_role('menuitem',name='审批节点',exact=False).click();p.get_by_role('button',name='转换',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(4);expect(p.locator('.connection-label')).to_have_count(3);p.get_by_role('button',name='撤销上一步',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(3);check('Serial conversion and branch creation undo atomically',save(sid)==serial)
    check('No browser errors',not errors);check('Formal design was not changed',req('GET','/admin/flow-designs/rd_initiation')==formal)
   finally:c.close();b.close()
 finally:f.cleanup();check('Temporary fixtures cleaned',True)
if __name__=='__main__':main()
