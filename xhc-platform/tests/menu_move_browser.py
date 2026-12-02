"""Real mouse dragging plus accessible move dialog; restores fixture layout after verification."""
import asyncio,json,uuid
from playwright.async_api import async_playwright,expect
from smoke import ROOT,credentials,login,call

OUT=ROOT/'docs/verification/menu-drag';OUT.mkdir(parents=True,exist_ok=True)
checks=[];errors=[];performance={}
async def main():
    admin_api=login('admin');ids=[];suffix=uuid.uuid4().hex[:5]
    def menus():
        r=call(admin_api,'GET','/api/admin/menus');assert r.status_code==200;return r.json()
    original={m['id']:m for m in menus()}
    def get(id):return next(m for m in menus() if m['id']==id)
    def create(name,parent=None,order=0):
        name=name+'-'+suffix
        r=call(admin_api,'POST','/api/admin/menus',json={'name':name,'kind':'SIDE_MENU' if parent else 'TOP_MENU','parentId':parent,'pageKey':'workspace' if parent else None,'icon':'grid','sortOrder':order,'enabled':True,'minLevel':0,'description':'浏览器拖动验收临时栏目'})
        assert r.status_code==200;id=r.json()['id'];ids.append(id)
        p=call(admin_api,'GET','/api/admin/access/resources/'+id).json()
        assert call(admin_api,'PUT','/api/admin/access/resources/'+id,json={**p['resource'],'rules':[{'subjectType':'ALL','subjectId':'*','includeDescendants':False,'minLevel':0,'maxLevel':100}]}).status_code==200
        return id
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True,args=['--disable-gpu'])
        async def sign_in(port,user):
            context=await browser.new_context(viewport={'width':1512,'height':1000})
            page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(f'http://127.0.0.1:{port}')
            await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user])
            await page.locator('button[type="submit"]').click();await page.locator('.topbar').wait_for()
            return page
        try:
            a=create('拖动模块A');b=create('拖动模块B',order=1)
            one=create('拖动页面一',a,0);two=create('拖动页面二',a,1)
            admin=await sign_in(15174,'admin');employee=await sign_in(5173,'employee')
            cancelled_drags=[]
            def activity(response):
                if response.url.endswith('/api/activity/events') and response.request.method=='POST':
                    data=response.request.post_data_json
                    if data.get('control')=='layout' and data.get('action')=='cancel':cancelled_drags.append(response.status)
            admin.on('response',activity)
            await admin.goto('http://127.0.0.1:15174/navigation',wait_until='networkidle')
            def row(id):return admin.locator('[data-menu-id="'+id+'"]').locator('xpath=ancestor::tr')
            async def settle():
                await admin.locator('.menu-management .el-loading-mask').wait_for(state='detached')
                await admin.wait_for_load_state('networkidle')
                if not await admin.get_by_placeholder('搜索菜单名称或说明').input_value():await expect(admin.locator('.menu-drag-handle').first).to_be_enabled()
            async def drag(id,target,position='inside'):
                await settle()
                await expect(row(id).locator('.menu-drag-handle')).to_be_enabled()
                target_row=row(target);await target_row.evaluate("e=>e.scrollIntoView({block:'center'})")
                await row(id).locator('.menu-drag-handle').scroll_into_view_if_needed()
                box=await target_row.bounding_box()
                y=3 if position=='before' else box['height']-3 if position=='after' else box['height']/2
                async with admin.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/admin/menus/move')) as moved:
                    source_box=await row(id).locator('.menu-drag-handle').bounding_box()
                    await admin.mouse.move(source_box['x']+10,source_box['y']+10);await admin.mouse.down()
                    await admin.mouse.move(box['x']+150,box['y']+y,steps=16)
                    await admin.mouse.up()
                assert (await moved.value).status==200
                await settle()
            # Profile an actual active pointer drag after the real controls are ready.
            await admin.bring_to_front();await settle()
            handle=row(one).locator('.menu-drag-handle');await expect(handle).to_be_enabled();await handle.scroll_into_view_if_needed()
            sb=await handle.bounding_box();tb=await row(b).bounding_box()
            await admin.mouse.move(sb['x']+10,sb['y']+10);await admin.mouse.down()
            await admin.mouse.move(tb['x']+150,tb['y']+tb['height']/2,steps=12)
            await admin.locator('.menu-drag-preview').wait_for()
            await admin.evaluate('''()=>{
              const p=window.menuDragPerformance={updates:0,frames:[],longTasks:[]};
              const instances=new Set([document.querySelector('.menu-tree-table').__vueParentComponent,document.querySelector('.menu-tree-table .el-table__body').__vueParentComponent]);
              for(const instance of instances)instance.u=[...(instance.u||[]),()=>p.updates++];
              p.observer=new PerformanceObserver(list=>p.longTasks.push(...list.getEntries().map(e=>e.duration)));
              p.observer.observe({type:'longtask',buffered:false});
              let last=performance.now();function tick(now){p.frames.push(now-last);last=now;p.frame=requestAnimationFrame(tick)}p.frame=requestAnimationFrame(tick);
            }''')
            for i in range(60):
                await admin.mouse.move(tb['x']+150+i%20,tb['y']+tb['height']/2)
                await admin.wait_for_timeout(8)
            performance.update(await admin.evaluate('''()=>{
              const p=window.menuDragPerformance;cancelAnimationFrame(p.frame);p.observer.disconnect();
              const frames=p.frames.sort((a,b)=>a-b),ghost=document.querySelector('.menu-drag-preview').getBoundingClientRect();
              return {tableUpdatesDuringDrag:p.updates,frameP95:frames[Math.floor(frames.length*.95)],longTasks:p.longTasks,ghostX:ghost.x,ghostY:ghost.y};
            }'''))
            assert performance['tableUpdatesDuringDrag']==0,performance
            assert abs(performance['ghostX']-(tb['x']+150+19+16))<2,performance
            checks.append('Pointer preview follows cursor without re-rendering the menu table')
            await admin.screenshot(path=str(OUT/'smooth-drag.png'),animations='disabled')
            await admin.keyboard.press('Escape');await admin.mouse.up();await settle()
            assert await admin.locator('.menu-drag-preview').count()==0 and get(one)['parentId']==a
            assert await admin.get_by_role('dialog',name='移动菜单',exact=True).count()==0
            checks.append('Escape cancels pointer drag and cleans up without opening move dialog')
            # Auto-scroll must keep the drag alive while the pointer stays near the viewport edge.
            sb=await handle.bounding_box()
            await admin.mouse.move(sb['x']+10,sb['y']+10);await admin.mouse.down()
            await admin.mouse.move(sb['x']+60,990,steps=16)
            await admin.wait_for_function('document.scrollingElement.scrollTop>50')
            assert await admin.locator('.menu-drag-preview').is_visible()
            await admin.keyboard.press('Escape');await admin.mouse.up()
            await admin.evaluate('window.scrollTo(0,0)');await settle()
            assert get(one)['parentId']==a
            checks.append('Edge scrolling remains smooth and cancellation leaves menus unchanged')
            await drag(one,b)
            assert get(one)['parentId']==b
            checks.append('Real mouse drag reparents page across modules')
            async def delayed_move(route):
                await asyncio.sleep(.8);await route.continue_()
            await admin.route('**/api/admin/menus/move',delayed_move)
            target=row(b);box=await target.bounding_box()
            async with admin.expect_response(lambda r:r.url.endswith('/api/admin/menus/move')) as delayed:
                await row(two).locator('.menu-drag-handle').drag_to(target,target_position={'x':150,'y':box['height']/2})
                await admin.get_by_text('正在保存菜单位置…',exact=True).wait_for()
                sequence=await admin.locator('[data-menu-id]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.menuId)')
                assert sequence.index(two)>sequence.index(b),sequence
                assert not await admin.locator('.menu-management .el-loading-mask').is_visible()
                assert await row(two).locator('.menu-drag-handle').is_disabled()
            assert (await delayed.value).status==200
            await admin.unroute('**/api/admin/menus/move',delayed_move);await settle()
            checks.append('Slow save shows immediate placement without a table overlay')
            await drag(two,one,'before')
            assert get(two)['sortOrder']<get(one)['sortOrder']
            checks.append('Real mouse drag sorts siblings')
            path=get(one)['path'];await drag(one,b,'before')
            assert get(one)['kind']=='TOP_MENU' and get(one)['path']==path
            await employee.reload(wait_until='networkidle')
            name=get(one)['name']
            await employee.get_by_role('navigation',name='顶部模块').get_by_role('link',name=name,exact=True).click()
            await employee.get_by_role('heading',name=name,exact=True).wait_for()
            assert 'active' in (await employee.get_by_role('navigation',name='顶部模块').get_by_role('link',name=name,exact=True).get_attribute('class'))
            checks.append('Promoted page is clickable and active in employee top navigation')
            await employee.get_by_role('button',name='搜索工作入口',exact=False).click()
            await employee.get_by_placeholder('输入应用或功能名称').fill(name)
            assert await employee.get_by_role('dialog').get_by_role('button',name=name,exact=True).count()==1
            checks.append('Promoted page remains in entry search')
            await drag(one,a)
            assert get(one)['kind']=='SIDE_MENU' and get(one)['path']==path
            checks.append('Real mouse drag demotes page without changing URL')
            await admin.reload(wait_until='networkidle')
            assert await row(one).get_by_text('左侧菜单',exact=True).count()==1
            checks.append('Move persists after browser refresh')
            # A parent cannot be dragged into its own descendant; arbitrary non-cyclic depth is allowed.
            source=row(a).locator('.menu-drag-handle');target=row(one)
            await source.scroll_into_view_if_needed();await target.scroll_into_view_if_needed()
            sb=await source.bounding_box();tb=await target.bounding_box()
            await admin.mouse.move(sb['x']+sb['width']/2,sb['y']+sb['height']/2)
            await admin.mouse.down();await admin.mouse.move(sb['x']+30,sb['y']+10,steps=6)
            await admin.mouse.move(tb['x']+150,tb['y']+tb['height']/2,steps=12)
            await admin.locator('.menu-drag-hint.is-invalid').wait_for()
            await admin.screenshot(path=str(OUT/'invalid-cycle.png'),animations='disabled')
            await admin.mouse.up();await settle()
            assert get(a)['parentId'] is None and get(one)['parentId']==a
            assert 200 in cancelled_drags,cancelled_drags
            checks.append('Rejected drag leaves client-reported cancel audit')
            checks.append('Cycle drag rejected visually and leaves hierarchy unchanged')
            await drag(a,b)
            assert get(a)['parentId']==b and get(one)['parentId']==a
            await row(a).locator('.menu-expand').click();await row(one).wait_for()
            checks.append('Whole subtree can move into a deeper nested level')
            await drag(a,b,'before')
            assert get(a)['parentId'] is None
            # Collapse target; its middle still accepts a move.
            await row(b).locator('.menu-expand').click()
            await drag(one,b)
            assert get(one)['parentId']==b
            checks.append('Collapsed top menu accepts dropped child')
            await admin.get_by_placeholder('搜索菜单名称或说明').fill('拖动页面')
            await admin.get_by_role('button',name='查询',exact=True).click();await settle()
            assert await row(one).locator('.menu-drag-handle').is_disabled()
            checks.append('Filtered tree cannot accidentally reorder omitted siblings')
            await admin.get_by_role('button',name='重置',exact=True).click();await settle()
            # Keyboard activates the exact same operation via destination controls.
            handle=row(one).locator('.menu-drag-handle');await handle.focus();await admin.keyboard.press('Enter')
            dialog=admin.get_by_role('dialog',name='移动菜单',exact=True);await dialog.wait_for()
            await dialog.get_by_role('combobox',name='目标层级',exact=True).focus()
            await admin.keyboard.press('ArrowDown')
            await admin.get_by_role('option',name=get(a)['name']+' 下级',exact=True).click()
            assert await dialog.get_by_text('放在最后',exact=True).is_visible()
            async with admin.expect_response(lambda r:r.url.endswith('/api/admin/menus/move')) as moved:
                await dialog.get_by_role('button',name='保存位置',exact=True).click()
            assert (await moved.value).status==200;await dialog.wait_for(state='hidden');await settle()
            assert get(one)['parentId']==a
            checks.append('Keyboard and touch alternative saves chosen parent')
            await row(one).locator('.menu-drag-handle').click();await dialog.wait_for()
            await dialog.get_by_role('combobox',name='目标层级',exact=True).focus();await admin.keyboard.press('ArrowDown')
            await admin.get_by_role('option',name=get(b)['name']+' 下级',exact=True).click()
            # A simultaneous edit makes the open UI snapshot stale.
            existing=get(b)
            assert call(admin_api,'PUT','/api/admin/menus/'+b,json={**existing,'description':'并发修改校验'}).status_code==200
            async with admin.expect_response(lambda r:r.url.endswith('/api/admin/menus/move')) as moved:
                await dialog.get_by_role('button',name='保存位置',exact=True).click()
            assert (await moved.value).status==409
            await admin.get_by_text('菜单或授权已被其他管理员修改，请刷新后重新移动',exact=True).wait_for()
            assert get(one)['parentId']==a
            sequence=await admin.locator('[data-menu-id]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.menuId)')
            assert sequence.index(a)<sequence.index(one)<sequence.index(b),sequence
            await dialog.get_by_role('button',name='取消',exact=True).click();await settle()
            checks.append('Rejected cross-parent move rolls back the preview and reloads server state')
            await admin.wait_for_function('document.querySelectorAll(".el-message").length===0')
            await admin.screenshot(path=str(OUT/'menu-drag-desktop.png'),full_page=True,animations='disabled')
            await admin.set_viewport_size({'width':390,'height':844})
            await row(one).locator('.menu-drag-handle').click();await dialog.wait_for()
            await dialog.get_by_role('combobox',name='目标层级',exact=True).focus();await admin.keyboard.press('ArrowDown')
            await admin.get_by_role('option',name='顶部菜单（第一级）',exact=True).click()
            assert await dialog.get_by_text('顶部菜单（第一级）',exact=True).is_visible()
            assert await dialog.get_by_text('放在最后',exact=True).is_visible()
            assert not await admin.evaluate('document.documentElement.scrollWidth>innerWidth')
            await admin.screenshot(path=str(OUT/'move-mobile.png'),animations='disabled')
            checks.append('Move dialog fits mobile viewport')
            assert not errors,errors
        finally:
            for kind in ['SIDE_MENU','TOP_MENU']:
                for id in reversed(ids):
                    found=next((m for m in menus() if m['id']==id),None)
                    if found and found['kind']==kind:
                        assert call(admin_api,'DELETE','/api/admin/menus/'+id,params={'version':found['version']}).status_code==200
            for id,before in original.items():
                now=get(id)
                if now['sortOrder']!=before['sortOrder']:
                    assert call(admin_api,'PUT','/api/admin/menus/'+id,json={**before,'version':now['version']}).status_code==200
            if 'admin' in locals():
                await admin.set_viewport_size({'width':1512,'height':1000})
                await admin.reload(wait_until='networkidle')
                await admin.screenshot(path=str(OUT/'menu-management.png'),full_page=True,animations='disabled')
            await browser.close()
    print(json.dumps(checks,ensure_ascii=False),flush=True)

if __name__=='__main__':
    try:asyncio.run(main())
    finally:(OUT/'result.json').write_text(json.dumps({'checks':checks,'errors':errors,'performance':performance},ensure_ascii=False,indent=2),encoding='utf-8')
