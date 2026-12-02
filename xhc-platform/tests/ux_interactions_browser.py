"""Task-based PC/H5 checks against registered disposable UX data. Never saves real CRM data."""
import json,re
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,login,call

OUT=ROOT/'docs/verification/system-ux-optimization-20261119/interactions'
OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)))
 (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

def main():
 a=login('admin');fixture=json.loads((ROOT/'.local/ux-optimization-ui.json').read_text('utf8'));mid=fixture['model']
 def req(path):
  r=call(a,'GET','/api'+path);assert r.ok,(path,r.status_code);return r.json()
 usage=req('/admin/models/'+mid+'/usage?pageSize=100')['items']
 check('Model relationship panel links ledger and bound workflow',any(x['kind']=='台账' and x['path']=='/ledgers?model='+mid for x in usage) and any(x['kind']=='流程' for x in usage))
 baseline=req('/crm/records/customers')['total'];recordCount=req('/models/'+mid+'/records')['total']
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for mobile in [False,True]:
   label='H5' if mobile else 'PC';base='http://127.0.0.1:'+('15175/m' if mobile else '5173')
   c=b.new_context(viewport=dict(width=390 if mobile else 1440,height=844 if mobile else 1000),is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
   c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(15000);expect.set_options(timeout=15000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   try:
    p.goto(base+'/crm/customers');p.get_by_role('button',name='＋ 新建' if mobile else '新建客户',exact=True).click();name=p.get_by_role('textbox',name='CRM 记录名称',exact=True);name.fill('TEMP 未保存输入验证')
    p.get_by_role('button',name='‹ 返回客户管理' if mobile else '关闭',exact=True).click();p.get_by_role('button',name='取消',exact=True).click();expect(name).to_have_value('TEMP 未保存输入验证');check(label+' CRM close cancellation retains input',True)
    # Use the public search navigator to attempt a real SPA route change.
    if mobile:p.get_by_role('button',name='打开工作应用',exact=True).click()
    p.keyboard.press('Control+k');p.get_by_role('textbox',name='全局业务搜索').fill('发起申请');p.get_by_role('button',name=re.compile('发起申请.*进入')).first.click()
    p.get_by_role('button',name='取消',exact=True).click();expect(name).to_have_value('TEMP 未保存输入验证');check(label+' CRM module navigation cancellation retains input',True)
    if mobile:p.get_by_role('button',name='关闭工作应用',exact=True).click()
    # Dispatch the actual cancelable browser event; do not reload and abandon the form.
    check(label+' CRM refresh guard cancels beforeunload',p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});return !window.dispatchEvent(e)}"))
    p.get_by_role('button',name='‹ 返回客户管理' if mobile else '关闭',exact=True).click();p.get_by_role('button',name='确认' if mobile else '确定',exact=True).click();expect(name).to_have_count(0)
    check(label+' clean form has no refresh warning',p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});return window.dispatchEvent(e)}"))
    p.goto(base+'/records?model='+mid);p.get_by_role('button',name='新增记录',exact=True).click();p.get_by_role('textbox',name='title',exact=True).fill('TEMP 明细不落库')
    p.get_by_role('button',name='从表格粘贴',exact=True).click();p.get_by_role('textbox',name='粘贴明细表格').fill('CODE-A\t2\nCODE-B\t3');p.get_by_role('button',name='检查并追加明细',exact=True).click()
    expect(p.get_by_role('textbox',name='code',exact=True)).to_have_count(2);check(label+' spreadsheet paste yields two rows and exact quantities',[x.input_value() for x in p.get_by_role('spinbutton',name='qty',exact=True).all()]==['2','3'])
    p.get_by_role('button',name='复制',exact=True).first.click();expect(p.get_by_role('textbox',name='code',exact=True)).to_have_count(3)
    p.get_by_role('checkbox',name='选择第 3 行',exact=True).check();p.get_by_role('button',name='删除所选 1 行',exact=True).click();expect(p.get_by_role('textbox',name='code',exact=True)).to_have_count(2);check(label+' detail copy and selected deletion preserve original rows',True)
    p.get_by_role('button',name='连续扫码',exact=True).click()
    for code in ['SCAN-C','SCAN-C']:
     p.get_by_role('textbox',name='手工输入标签或扫码枪录入',exact=True).fill(code);p.get_by_role('button',name='录入',exact=True).click();expect(p.get_by_role('textbox',name='手工输入标签或扫码枪录入',exact=True)).to_have_value('')
    p.get_by_role('button',name='完成录入',exact=True).click();expect(p.get_by_role('textbox',name='code',exact=True)).to_have_count(3);expect(p.get_by_role('spinbutton',name='qty',exact=True).last).to_have_value('2')
    p.get_by_role('button',name='撤销最近扫码',exact=True).click();expect(p.get_by_role('spinbutton',name='qty',exact=True).last).to_have_value('1');check(label+' continuous manual scanner accumulates duplicate and supports undo',True)
    check(label+' detail form has no page horizontal overflow',p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'));p.screenshot(path=str(OUT/(label+'-detail-edit.png')))
    p.get_by_role('button',name='‹ 返回工作台' if mobile else '关闭',exact=True).click();p.get_by_role('button',name='确认' if mobile else '确定',exact=True).click()
    # Search command and focus cycling across all keyboard-reachable controls.
    if mobile:p.get_by_role('button',name='打开工作应用',exact=True).click()
    p.get_by_role('button',name='搜索业务与工作入口',exact=True).focus();p.keyboard.press('Control+k');dialog=p.get_by_role('dialog',name='搜索业务与工作入口',exact=True);expect(dialog).to_be_visible();expect(p.get_by_role('textbox',name='全局业务搜索')).to_be_focused()
    p.get_by_role('button',name='关闭搜索',exact=True).focus();p.keyboard.press('Shift+Tab');p.wait_for_function("document.querySelector('.global-search')?.contains(document.activeElement)");check(label+' search focus stays inside dialog',dialog.evaluate('(e)=>e.contains(document.activeElement)'))
    p.keyboard.press('Escape');expect(dialog).to_have_count(0);expect(p.get_by_role('button',name='搜索业务与工作入口',exact=True)).to_be_focused();check(label+' search Escape restores trigger focus',True)
    check(label+' no unhandled JavaScript error',not errors)
   except Exception:
    private=ROOT/'.local'/'ux-interaction-debug';private.mkdir(exist_ok=True)
    p.screenshot(path=str(private/(label+'-failure.png')));(private/(label+'-failure.txt')).write_text(p.locator('body').aria_snapshot(),'utf8');raise
   finally:c.close()
  b.close()
 check('CRM and model business record totals unchanged',req('/crm/records/customers')['total']==baseline and req('/models/'+mid+'/records')['total']==recordCount)

if __name__=='__main__':main()
