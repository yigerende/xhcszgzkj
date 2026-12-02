"""Checks desktop admin controls after interrupted navigation, using a local logged-in browser."""
import argparse
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright
from check import context, instrument, login, settled

# Additional routes include admin pages linked from the content rather than the side bar.
searches = {
    '/portals':'搜索门户名称', '/navigation':'搜索菜单名称或说明', '/organization':'搜索姓名、账号或组织',
    '/permissions':'搜索权限资源', '/documents':'搜索标题、说明或标签', '/workflows':'搜索流程名称或标识',
    '/models':'搜索模型名称、标识或说明', '/ledgers':'搜索台账名称、模型标识或说明',
    '/browsers':'搜索名称或浏览框 ID', '/mobile-applications':'搜索应用名称或说明',
    '/agent':'搜索专家', '/audit':'操作、对象、姓名或请求编号', '/feishu':'搜索部门',
    '/settings':'筛选搜索来源', '/notices':'搜索公告标题', '/flow-operations':'流程名称 / 单据编号 / 流程 ID',
}
dialogs = {'/browsers':'配置','/messages':'＋ 发送工作通知','/mobile-applications':'设置',
           '/notices':'分类管理','/workflows':'流程发起绑定','/feishu':'同步方式设置',
           '/documents':'编辑服务配置','/organization':'目录回收站','/models':'新建业务模型',
           '/audit':'查看','/agent':'新增专家','/ledgers':'预览数据'}
pressed = {'/system-themes':('深色','浅色'), '/mobile-preview':('竖屏 · 旋转','横屏 · 旋转')}


def named_button(page, name):
    return page.get_by_role('button', name=name, exact=True).first


def inspect_page(page, path):
    result = []
    if path in searches:
        field = page.get_by_placeholder(searches[path], exact=True).first
        previous = field.input_value()
        field.fill('回归筛选')
        assert field.input_value() == '回归筛选'
        field.fill(previous)
        # Table filtering may debounce the request.
        page.wait_for_timeout(265)
        result.append('输入与清除筛选')
    main = page.locator('#content')
    pager = main.locator('select[aria-label="每页条数"]:visible').first
    if pager.count():
        initial = pager.input_value()
        alternative = '50' if initial == '10' else '10'
        pager.select_option(alternative)
        assert pager.input_value() == alternative
        pager.select_option(initial)
        result.append('分页容量往返')
    next_page = main.get_by_role('button',name='下一页',exact=True).first
    if next_page.count() and next_page.is_enabled():
        next_page.click()
        prev = main.get_by_role('button',name='上一页',exact=True).first
        prev.click()
        result.append('前后翻页')
    tabs = main.locator('[role=tab]:visible, nav[class*=tabs] > button:visible, [class$="-tabs"] > button:visible')
    names = list(dict.fromkeys(n.strip() for n in tabs.all_text_contents() if n.strip()))
    for name in names[1:] + names[:1]:
        target = tabs.filter(has_text=re.compile('^'+re.escape(name)+'$')).first
        if not target.count():
            tabs.filter(has_text=names[0]).first.click()
        target.click()
        # Verify that pointer input actually selects the tab.
        assert target.evaluate("""e=>e.getAttribute('aria-selected')==='true' ||
            e.getAttribute('aria-pressed')==='true'|| /active|selected|current/.test(e.className)"""), (path,name)
    if names:
        result.append('页签 '+str(len(names)))
    if path in dialogs:
        button = named_button(page,dialogs[path])
        button.click()
        box = page.locator('[role=dialog]:visible').last
        box.wait_for()
        assert box.inner_text().strip(), path
        close = box.locator('.el-dialog__headerbtn, .el-drawer__close-btn').first
        if close.count():
            close.click()
        else:
            page.keyboard.press('Escape')
        box.wait_for(state='hidden')
        result.append('打开与关闭'+dialogs[path])
    if path in pressed:
        first, second = pressed[path]
        named_button(page,first).click()
        if path=='/system-themes':
            assert named_button(page,first).get_attribute('aria-pressed')=='true'
        else:
            assert named_button(page,second).get_attribute('aria-pressed')=='true'
        named_button(page,second).click()
        result.append('切换预览状态')
    if path=='/forms':
        name = page.get_by_placeholder('表单名称')
        original = name.input_value()
        name.fill('只读检查');name.fill(original)
        named_button(page,'重新加载').click()
        result.append('表单输入与重新加载')
    if path=='/':
        link = page.get_by_role('link',name='系统建设方案（新窗口打开）')
        with page.expect_popup() as pop:
            link.click()
        child=pop.value
        child.frame_locator('main iframe').get_by_text('芯华超 · 新系统建设方案 V1.0 FINAL',exact=False).first.wait_for(timeout=7000)
        child.close()
        result.append('打开独立系统建设方案')
    if path=='/no-access':
        named_button(page,'刷新权限').click()
        result.append('刷新权限')
    assert result, path
    return result


def stale_search(p, base, path, placeholder, endpoint):
    p.goto(base+path)
    box=p.get_by_placeholder(placeholder, exact=True)
    box.wait_for()
    counter=p.locator('.page-bar .page-total').first
    p.wait_for_function("()=>/共 [1-9]/.test(document.querySelector('.page-total')?.textContent||'')")
    before=counter.inner_text()
    p.evaluate("""ep=>{const original=window.fetch;window.delayedSearch={};
      window.fetch=async(url,opt)=>{
        const addr=new URL(url,location.origin);
        if(addr.pathname===ep && addr.searchParams.get('q')==='zz_delay_check'){
          const state=window.delayedSearch;state.started=true;
          await new Promise((ok,bad)=>{const t=setTimeout(ok,1000);opt.signal.addEventListener('abort',()=>{clearTimeout(t);state.aborted=true;bad(new DOMException('abort','AbortError'));},{once:true})});
        }
        return original(url,opt);
      }}""",endpoint)
    box.fill('zz_delay_check')
    box.press('Enter')
    p.wait_for_function('window.delayedSearch.started')
    box.fill('')
    box.press('Enter')
    p.wait_for_timeout(1300)
    return before,counter.inner_text(),p.evaluate('!!window.delayedSearch.aborted')


def check_guards(page, base):
    page.goto(base+'/settings')
    marks = page.locator('.brand-settings button')
    page.locator('.brand-version').wait_for()
    for name in ['曜石银','芯海蓝']:
        marks.filter(has_text=name).first.click()
        if named_button(page,'保存品牌设置').is_enabled():break
    assert named_button(page,'保存品牌设置').is_enabled()
    async_nav = """async()=>{for (const path of ['/crm','/models','/ledgers','/messages']){
        document.querySelector('#navigation a[href="'+path+'"]').click();
        await new Promise(resolve=>setTimeout(resolve,20));
    }}"""
    for choice in ['继续编辑','离开']:
        page.evaluate(async_nav)
        assert page.locator('.el-message-box:visible').count()==1
        named_button(page,choice).click()
        page.locator('.el-message-box:visible').wait_for(state='hidden')
        if choice=='继续编辑':
            assert page.url==base+'/settings' and named_button(page,'保存品牌设置').is_enabled()
    page.wait_for_url(base+'/messages')
    page.goto(base+'/workflows')
    page.evaluate("""()=>{const fetch=window.fetch;window.holdVersion={};
      window.fetch=async function(url,opts){
        if(String(url).includes('/admin/flow-designs/') && String(url).includes('/versions/')){
          const hold=window.holdVersion;hold.started=true;
          await new Promise((resolve,reject)=>{
            const id=setTimeout(resolve,2500);
            opts.signal.addEventListener('abort',()=>{clearTimeout(id);hold.aborted=true;
              reject(new DOMException('Aborted','AbortError'))},{once:true});
          });
        }
        return fetch(url,opts);
      }
    }""")
    named_button(page,'设计流程 →').click()
    page.wait_for_function('window.holdVersion.started')
    start=page.evaluate('performance.now()')
    page.locator('#navigation a[href="/settings"]').click()
    page.wait_for_url(base+'/settings',timeout=1800)
    assert page.evaluate('window.holdVersion.aborted')
    assert not page.locator('.el-message-box:visible').count()
    return {'unsavedDialogs':1, 'slowWorkflowExitMs':round(page.evaluate('performance.now()')-start)}


def run(base):
    session = login('admin')
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = context(browser,session)
        p=ctx.new_page();p.set_default_timeout(5500);instrument(p)
        errors=[];p.on('pageerror', lambda e:errors.append(str(e)))
        p.goto(base+'/')
        links=p.locator('#navigation a');links.first.wait_for()
        paths=links.evaluate_all('a=>a.map(e=>e.pathname)')+['/notices','/forms','/no-access']
        result={'pages':{},'issues':{}}
        for i,path in enumerate(paths):
            try:
                start=p.evaluate("""async ([path,via])=>{
                  const r=document.querySelector('#app').__vue_app__.config.globalProperties.$router;
                  document.querySelector('#navigation a[href="'+via+'"]').click();
                  await new Promise(resolve=>setTimeout(resolve,25));
                  const t=performance.now(),link=document.querySelector('#navigation a[href="'+path+'"]');
                  if(link)link.click();else await r.push(path);
                  return t;
                }""", [path,paths[(i+5)%21]])
                settled(p,path,start)
                result['pages'][path]=inspect_page(p,path)
                print(path,result['pages'][path],flush=True)
            except Exception as exc:
                result['issues'][path]=str(exc)[:550]
                print('ISSUE',path,str(exc)[:200],flush=True)
                p.goto(base+'/')
                p.locator('#navigation a').first.wait_for()
        result['guards']=check_guards(p,base)
        result['latestSearch']={}
        for path,field,endpoint in [
                ('/mobile-applications','搜索应用名称或说明','/api/admin/mobile-applications'),
                ('/notices','搜索公告标题','/api/admin/notices')]:
            before,after,aborted=stale_search(p,base,path,field,endpoint)
            assert before==after and aborted, (path,before,after,aborted)
            result['latestSearch'][path]={'before':before,'after':after,'aborted':aborted}
        flow=session.get('http://127.0.0.1:18080/api/admin/lists/flows',params={'status':'ACTIVE','page':1,'pageSize':10}).json()['items'][0]['id']
        result['extra']={}
        for path in ['/portal-themes','/agent?view=plan','/agent?view=outcomes',
                '/workflows?view=flow-preview&source=active&flow='+flow,
                '/workflows?view=flow-test&source=active&flow='+flow]:
            p.goto(base+path)
            if path=='/portal-themes':
                p.wait_for_url(base+'/system-themes')
            main=p.locator('main').first
            if path.startswith('/agent?view='):
                inner=p.frame_locator('main iframe').locator('body')
                inner.get_by_role('heading').first.wait_for()
                result['extra'][path]=inner.inner_text().splitlines()[0]
                continue
            p.wait_for_function("""()=>{const el=document.querySelector('main');return el &&
                !el.inert && el.innerText.trim().length>60 && !el.innerText.includes('正在连接管理中心')}""")
            result['extra'][path.split('&flow=')[0]]=main.inner_text().strip().splitlines()[0]
        result['pageErrors']=errors
        browser.close()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',default='http://127.0.0.1:15174')
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    result=run(a.base)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
    assert not result['issues'] and not result['pageErrors'], (result['issues'],result['pageErrors'])
