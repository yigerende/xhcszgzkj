"""Metadata-only preview under two independent permission chains, with exact fixture cleanup."""
from smoke import ROOT,call
from engine_regression_support import EngineCase,field
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/permission-diagnostics'

def main():
 pid=None
 with EngineCase(OUT) as t:
  who,u=t.employee();other,v=t.employee()
  m=t.model('diagnostic',dict(titleField='title',fields=[field('title'),field('amount','money')],workspace=dict(views=[dict(id='main',name='TEMP 诊断',type='LIST',columns=['title','amount'])])));mid=m['id'];t.menu(mid)
  for grant in ['records:read','portals:read','model:'+mid+':read']:t.grant(grant,who)
  policy=t.req('POST','/admin/model-security/'+mid+'/fields',dict(field='amount'))
  # Default field rule grants everyone; remove only this disposable model's field grants.
  for key in ['read_resource','write_resource']:
   old=t.req('GET','/admin/access/resources/'+policy[key]);t.req('PUT','/admin/access/resources/'+policy[key],{**old['resource'],'rules':[]})
  try:
   category=t.req('GET','/admin/engine-categories/portals')['items'][0]['id']
   widgets=[dict(id='visible',type='records',title='TEMP 授权记录',span=8,sourceId=mid,recordView='main'),dict(id='denied',type='records',title='TEMP 限定组件',span=4,sourceId=mid,recordView='main',audience=[dict(type='USER',id=other,descendants=False,minLevel=0,maxLevel=100)])]
   p=t.req('POST','/admin/portals',dict(categoryId=category,name='TEMP 权限诊断 '+t.tag,theme='blue',isDefault=False,autoAssign=False,audience=[dict(type='USER',id=who,descendants=False,minLevel=0,maxLevel=100)],widgets=widgets));pid=p['id'];t.req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']))
   base='/admin/access/preview/'+who
   data=t.req('GET',base+'/model/'+mid);t.check('Model field diagnostic respects current field read grant',data['read'] and next(f for f in data['fields'] if f['key']=='amount')['mode']=='HIDDEN')
   data=t.req('GET',base+'/portal/'+pid);t.check('Portal preview distinguishes audience denial from granted component',data['allowed'] and data['widgets'][0]['allowed'] and not data['widgets'][1]['allowed'] and '组件适用范围' in data['widgets'][1]['reason'])
   t.check('Preview never returns source schema or actual business data',all('sourceId' not in w and 'data' not in w for w in data['widgets']))
   t.grant('model:'+mid+':read',who,False);data=t.req('GET',base+'/portal/'+pid);t.check('Source revocation immediately explains hidden component',not data['widgets'][0]['allowed'] and '来源业务' in data['widgets'][0]['reason'])
   denied=t.req('GET','/admin/access/preview/'+other+'/portal/'+pid);t.check('Portal audience is independent of component grants',not denied['allowed'])
   t.check('Ordinary employee cannot invoke administrator diagnostics',call(u,'GET','/api'+base+'/portal/'+pid).status_code==403 and call(u,'GET','/api'+base+'/model/'+mid).status_code==403)
   with sync_playwright() as pw:
    b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1440,height=1000));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in t.a.cookies]);p=c.new_page();p.goto('http://127.0.0.1:15174/permissions');p.get_by_role('button',name='人员等级与岗位',exact=True).click();p.get_by_role('button',name='权限预览',exact=True).first.click();expect(p.get_by_role('heading',name='门户组件与模型字段诊断',exact=True)).to_be_visible();p.get_by_role('combobox',name='权限诊断对象',exact=True).fill('TEMP 权限诊断 '+t.tag);p.get_by_role('option',name='TEMP 权限诊断 '+t.tag,exact=True).click();expect(p.get_by_role('cell',name='TEMP 限定组件',exact=True)).to_be_visible();p.screenshot(path=str(OUT/'permission-diagnostics.png'));t.check('Admin employee preview exposes configuration-only component layout and reason table',True)
    p.get_by_text('模型权限',exact=True).click()
    picker=p.get_by_role('combobox',name='权限诊断对象',exact=True)
    picker.fill(mid)
    p.get_by_role('option',name='TEMP 全面回归 diagnostic',exact=True).click()
    expect(p.get_by_role('columnheader',name='有效模式')).to_be_visible()
    expect(p.get_by_role('cell',name='amount',exact=True)).to_be_visible()
    t.check('Admin can search for a model and inspect its field table',True)
    c.close();b.close()
  finally:
   if pid:
    p=t.req('GET','/admin/portals/'+pid);t.req('DELETE','/admin/portals/'+pid+'?version='+str(p['version']))
if __name__=='__main__':main()
