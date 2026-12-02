"""Real admin permission editor plus PC/H5 customer collaboration UI."""
import json,uuid
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,call
from engine_regression_support import EngineCase
from cleanup_test_data import tx,values,event,sql
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/crm-permissions-ui'

def main():
 ids=[]
 with EngineCase(OUT) as t:
  who,u=t.employee();t.grants.add(('crm:share',who))
  try:
   row=t.req('POST','/crm/records/customers',dict(requestId=str(uuid.uuid4()),name='TEMP CRM 界面 '+t.tag,securityLevel=0,data={'level':'B 重点客户'}));ids.append(row['id']);(OUT/'fixtures.json').write_text(json.dumps(ids),'utf8')
   with sync_playwright() as pw:
    b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1440,height=1000));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in t.a.cookies]);p=c.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)));expect.set_options(timeout=20000)
    p.goto('http://127.0.0.1:15174/crm');p.get_by_role('button',name='权限管理',exact=True).click();p.get_by_role('treeitem',name='客户管理：查看',exact=True).click();expect(p.get_by_role('heading',name='客户管理：查看',exact=True)).to_be_visible();t.check('CRM permissions exposes scoped business operation editor',True)
    p.get_by_role('textbox',name='显示名称',exact=True).fill('TEMP 未保存权限名称');p.get_by_role('button',name='数据范围',exact=True).click();expect(p.get_by_text('未保存的授权',exact=True)).to_be_visible();p.get_by_role('button',name='继续编辑',exact=True).click();expect(p.get_by_role('textbox',name='显示名称',exact=True)).to_have_value('TEMP 未保存权限名称');t.check('Unsaved permission edit is protected when changing category',True)
    p.get_by_role('button',name='交接与协作',exact=True).click();p.get_by_role('button',name='放弃修改',exact=True).click();expect(p.get_by_role('heading',name='CRM 客户协作权限维护',exact=True)).to_be_visible()
    p.get_by_role('button',name='＋ 添加授权',exact=True).click();p.locator('.access-rule').last.locator('.el-select').first.click();p.get_by_role('option',name='人力资源',exact=True).click();p.get_by_role('combobox',name='授权对象',exact=True).last.fill(who);p.get_by_role('option').filter(has_text=who).click();p.get_by_role('button',name='保存授权',exact=True).click();expect(p.get_by_text('授权已保存，下次请求按新规则校验',exact=True)).to_be_visible();t.check('Admin UI saves named employee into unified access rules',any(r['subjectType']=='USER' and r['subjectId']==who for r in t.req('GET','/admin/access/resources/crm:share')['rules']))
    p.screenshot(path=str(OUT/'crm-permissions.png'));p.get_by_role('button',name='员工权限预览',exact=True).click();p.get_by_role('combobox',name='预览 CRM 员工',exact=True).fill('RD-VERIFY');p.get_by_role('option').filter(has_text='RD-VERIFY').first.click();expect(p.get_by_text('具体限制原因',exact=True)).to_be_visible();t.check('Employee CRM preview shows effective scope and operation matrix',p.get_by_text('可查看数据',exact=True).count()==1)
    for mobile in [False,True]:
     p.set_viewport_size(dict(width=390 if mobile else 1440,height=844 if mobile else 1000));base='http://127.0.0.1:'+('15175/m' if mobile else '5173');p.goto(base+'/crm/customers?record='+row['id']);p.get_by_role('button',name='协作权限',exact=True).click();d=p.get_by_role('dialog',name='客户协作权限',exact=True);expect(d).to_be_visible();p.screenshot(path=str(OUT/('crm-members-mobile.png' if mobile else 'crm-members-pc.png')));t.check(('H5' if mobile else 'PC')+' collaboration panel fits screen and preserves owner',d.evaluate('(e)=>{const b=e.getBoundingClientRect();return b.left>=0&&b.right<=innerWidth&&b.height<=innerHeight&&e.scrollWidth<=e.clientWidth+1}') and '负责人保持不变' in d.inner_text());p.get_by_role('button',name='关闭协作权限',exact=True).click();expect(d).to_have_count(0)
    t.check('No CRM permission UI runtime error',not errors);c.close();b.close()
  finally:
   if ids:
    tx('UPDATE crm_record SET archived=true,version=version+1,updated_at=now() WHERE id IN ('+values(ids)+') AND NOT archived;'+event({'id':t.fx.id},'crm-record',ids));assert sql('SELECT count(*) FROM crm_record WHERE id IN ('+values(ids)+') AND NOT archived')=='0'
if __name__=='__main__':main()
