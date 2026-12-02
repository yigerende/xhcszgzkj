"""Editor history and cross-device personal views; only disposable portal and registered fixture."""
import json
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,call
from engine_regression_support import EngineCase
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/editor-preferences'
def main():
 pid=None
 with EngineCase(OUT) as t:
  mid=json.loads((ROOT/'.local/ux-optimization-ui.json').read_text('utf8'))['model'];key='list:'+mid+':only_new';previous=t.req('GET','/preferences?key='+key)
  try:
   category=t.req('GET','/admin/engine-categories/portals')['items'][0]['id'];portal=t.req('POST','/admin/portals',dict(categoryId=category,name='TEMP 编辑历史 '+t.tag,theme='blue',isDefault=False,autoAssign=False,audience=[],widgets=[dict(id="apps",type="apps",title="TEMP 办理入口",span=12,menuIds=[])]));pid=portal['id']
   with sync_playwright() as pw:
    b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1440,height=1000));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in t.a.cookies]);p=c.new_page();expect.set_options(timeout=15000)
    p.goto('http://127.0.0.1:15174/portals?edit='+pid);name=p.get_by_role('textbox',name='门户名称',exact=True);expect(name).to_have_value(portal['configuration']['name']);name.fill('TEMP 调整后的门户');p.get_by_role('button',name='上一步',exact=True).click();expect(name).to_have_value(portal['configuration']['name']);p.get_by_role('button',name='下一步',exact=True).click();expect(name).to_have_value('TEMP 调整后的门户');t.check('Portal session undo and redo restore name changes',True)
    p.get_by_role('button',name='返回列表',exact=True).click();p.get_by_role('button',name='继续编辑',exact=True).click();expect(name).to_have_value('TEMP 调整后的门户');t.check('Portal unsaved leave cancellation retains changes',True)
    p.get_by_role('button',name='保存草稿',exact=True).click();expect(p.get_by_text('门户草稿已保存',exact=True)).to_be_visible();saved=t.req('GET','/admin/portals/'+pid);t.check('Portal save updates draft without publishing',saved['configuration']['name']=='TEMP 调整后的门户' and saved['publishedVersion']==0)
    p.get_by_role('button',name='上一步',exact=True).click();expect(name).to_have_value(portal['configuration']['name']);t.check('Saving does not erase editor session undo',True)
    p.get_by_role('button',name='返回列表',exact=True).click();p.get_by_role('button',name='放弃修改',exact=True).click()
    p.goto('http://127.0.0.1:5173/model-view/'+mid+'/only_new');p.get_by_role('textbox',name='搜索记录',exact=True).fill('Alpha');p.get_by_role('button',name='查询',exact=True).click();p.get_by_role('button',name='视图与显示设置',exact=True).click();p.get_by_role('textbox',name='新查询视图名称').fill('TEMP 本人筛选');p.get_by_role('button',name='保存当前筛选',exact=True).click();expect(p.get_by_role('combobox',name='我的查询视图')).not_to_have_value('')
    value=t.req('GET','/preferences?key='+key);v=next(v for v in value['value']['views'] if v['name']=='TEMP 本人筛选');t.check('Personal view is saved as current user preference',v['q']=='Alpha')
    p.set_viewport_size(dict(width=390,height=844));p.goto('http://127.0.0.1:15175/m/model-view/'+mid+'/only_new');p.get_by_role('combobox',name='我的查询视图').select_option(v['id']);expect(p.locator('.mw-list-heading')).to_contain_text('共 12 条');t.check('H5 restores PC personal query with fixed view filter intact',True);p.screenshot(path=str(OUT/'mobile-personal-view.png'));c.close();b.close()
  finally:
   current=t.req('GET','/preferences?key='+key);t.req('PUT','/preferences',dict(key=key,version=current['version'],value=previous['value']))
   if pid:
    p=t.req('GET','/admin/portals/'+pid);t.req('DELETE','/admin/portals/'+pid+'?version='+str(p['version']))
if __name__=='__main__':main()
