"""Local admin navigation regression. Uses an existing admin and never submits business forms."""
import argparse
import json
import math
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'page-latency-20261125'))
from measure import READY, context, instrument, login


def settled(page, path, start):
    page.wait_for_function("""path => {
      const content = document.querySelector('#content');
      return location.pathname === path && content && !content.inert && content.innerText.trim().length > 1;
    }""", arg=path)
    sample = page.evaluate(READY.replace('.cw-loading', '.cw-loading,.el-loading-mask'), start)
    assert sample['route'] == path and sample['visible'] and not sample['timedOut'], (path, sample)
    assert not page.locator('#content .el-loading-mask:visible').count(), path
    return sample['ready']


def routes(page, base):
    page.goto(base + '/settings')
    menu = page.locator('#navigation a')
    menu.first.wait_for()
    paths = menu.evaluate_all('links => links.map(link => link.pathname)')
    assert len(paths) >= 21
    samples = {}
    for phase in ['first', 'warm', 'rapid']:
        samples[phase] = {}
        for index, path in enumerate(paths):
            start = page.evaluate("""async ([path, interrupt]) => {
              const go = p => document.querySelector('#navigation a[href="' + p + '"]').click();
              if (interrupt) { go(interrupt); await new Promise(r => setTimeout(r, 13)); }
              const start = performance.now(); go(path); return start;
            }""", [path, paths[(index + 5) % len(paths)] if phase == 'rapid' else None])
            samples[phase][path] = settled(page, path, start)
            assert page.locator('#navigation a.active').get_attribute('href') == path
        print(phase, 'routes', len(samples[phase]), flush=True)
    return samples


def bursts(page, base):
    page.goto(base + '/models')
    page.locator('#content .engine-workspace').wait_for()
    top = ['/models','/ledgers','/permissions','/settings']
    for path in top:
        page.locator(f'#navigation a[href="{path}"]').click()
        page.wait_for_url(base + path)
    paths = page.locator('#navigation a').evaluate_all('links => links.map(x => x.pathname)')
    result = []
    for source, candidates in [('sidebar', paths), ('tabs', top)]:
        for step in [8, 35, 80]:
            order = [candidates[(i * 5 + step) % len(candidates)] for i in range(30)]
            start = page.evaluate("""async ([order, source, delay]) => {
              let start;
              for (const [index,path] of order.entries()) {
                const el = source === 'sidebar' ? document.querySelector('#navigation a[href="'+path+'"]')
                  : document.querySelector('.workspace-tab:not(.parked) [data-page="'+path+'"]');
                start = performance.now(); el.click();
                if (index < order.length - 1) await new Promise(r => setTimeout(r, delay));
              }
              return start;
            }""", [order, source, step])
            ms = settled(page, order[-1], start)
            assert page.locator('#navigation a.active').get_attribute('href') == order[-1]
            assert page.locator('.workspace-tabs [aria-selected=true]').get_attribute('data-page') == order[-1]
            result.append(dict(source=source, intervalMs=step, clicks=len(order), finalMs=ms))
    return result


def slow_return(page, base):
    page.goto(base + '/models')
    page.locator('#content .engine-workspace').wait_for()
    for path in ['/ledgers', '/models']:
        page.locator(f'#navigation a[href="{path}"]').click()
        page.wait_for_url(base + path)
    result = {}
    for source in ['sidebar', 'tabs']:
        trial = page.evaluate("""async source => {
          const original = window.fetch;
          let begin, aborted = false;
          const started = new Promise(resolve => { begin = resolve; });
          window.fetch = async (url, options) => {
            if (String(url).includes('/auth/navigation?') && String(url).includes('ledgers')) {
              begin();
              await new Promise((resolve, reject) => {
                const timer = setTimeout(resolve, 2400);
                options.signal.addEventListener('abort', () => {
                  clearTimeout(timer); aborted = true; reject(new DOMException('Aborted', 'AbortError'));
                }, {once: true});
              });
            }
            return original(url, options);
          };
          const go = path => (source === 'sidebar'
            ? document.querySelector('#navigation a[href="'+path+'"]')
            : document.querySelector('.workspace-tab:not(.parked) [data-page="'+path+'"]')).click();
          try {
            go('/ledgers');
            await Promise.race([started, new Promise((_, reject) => setTimeout(() => reject(Error('navigation never started')), 2000))]);
            const start = performance.now(); go('/models');
            const main = document.querySelector('#content');
            do { await new Promise(requestAnimationFrame); }
            while (main.inert && performance.now() - start < 500);
            return {ms: Math.round(performance.now()-start), aborted, unlocked: !main.inert,
              path: location.pathname, active: document.querySelector('#navigation a.active').pathname};
          } finally { window.fetch = original; }
        }""", source)
        assert trial['unlocked'] and trial['aborted'] and trial['ms'] <= 200, trial
        assert trial['path'] == trial['active'] == '/models', trial
        # Real browser input in the returned page must work immediately.
        box = page.get_by_role('textbox', name='搜索模型')
        box.fill('工资')
        assert box.input_value() == '工资'
        box.fill('')
        result[source] = trial['ms']
    page.locator('#navigation a[href="/permissions"]').click()
    page.wait_for_url(base + '/permissions')
    page.wait_for_timeout(2450)
    assert page.url == base + '/permissions' and not page.locator('#content').evaluate('e => e.inert')
    return result


def ledgers(page, base):
    expected = ['台账列表配置', '应用视图与主从关系', '台账业务按钮', '数据与字段权限']
    samples = []
    for model in ['pay_person_check', 'rd_task_dependency', 'crm_approval', 'hr_training_request']:
        page.goto(base + '/ledgers?model=' + model)
        page.locator('.ledger-body').wait_for()
        times = page.evaluate("""async ([expected, rounds]) => {
          const buttons = document.querySelectorAll('.ledger-tabs button');
          const frame = () => new Promise(requestAnimationFrame);
          const body = document.querySelector('.ledger-body');
          const times = [];
          for (const delay of rounds) {
            for (const index of [1,2,3,0,2,1,3,0,2,3,0,1]) {
              const start = performance.now(); buttons[index].click(); await frame(); await frame();
              if (!buttons[index].classList.contains('active') || !body.innerText.includes(expected[index])) {
                throw Error('Ledger panel did not render: '+expected[index]);
              }
              times.push(Math.round(performance.now()-start));
              await new Promise(resolve => setTimeout(resolve, delay));
            }
          }
          return times;
        }""", [expected, [18, 70, 260] if model == 'pay_person_check' else [18]])
        assert '有未保存调整' not in page.locator('.ledger-tabs').inner_text()
        if model == 'pay_person_check':
            view = page.locator('.model-view-navigation .el-collapse-item__header').first
            view.click()
            assert page.locator('.model-view-navigation .el-collapse-item__content input:visible').count()
            view.click()
            page.get_by_role('button', name='＋ 添加卡片', exact=True).click()
            card = page.get_by_role('button', name='新统计卡片')
            card.click()
            assert page.locator('.metric-grid input:visible').count()
            page.locator('.ledger-tabs button').nth(0).click()
            page.locator('.ledger-tabs button').nth(1).click()
            assert card.count() == 1 and '有未保存调整' in page.locator('.ledger-tabs').inner_text()
            page.locator('#navigation a[href="/models"]').click()
            page.get_by_role('button', name='继续编辑').click()
            assert card.count() == 1
            page.locator('#navigation a[href="/models"]').click()
            page.get_by_role('button', name='放弃调整').click()
            page.wait_for_url(base + '/models')
        elif model == 'crm_approval':
            assert page.get_by_role('button', name='启用配置应用').is_visible()
        samples.extend(times)
        print('ledger panels', model, len(times), flush=True)
    return samples


def inner_panels(page, base):
    page.goto(base + '/')
    page.locator('#navigation a').first.wait_for()
    selectors = '#content [role=tab]:visible, #content nav[class*=tabs] button:visible, #content [class$="-tabs"]>button:visible'
    panels = {}
    for path in ['/navigation','/organization','/permissions','/crm','/documents','/flow-operations','/messages','/integrations','/feishu','/agent','/audit']:
        page.locator(f'#navigation a[href="{path}"]').click()
        page.wait_for_url(base + path)
        settled(page, path, page.evaluate('performance.now()'))
        tabs = page.locator(selectors)
        names = [s.strip() for s in tabs.all_text_contents() if s.strip()]
        assert names, path
        for name in names[1:] + names[:1]:
            button = tabs.filter(has_text=name).first
            if not button.count():
                tabs.filter(has_text=names[0]).first.click()
                button.wait_for()
            button.dispatch_event('click')
            page.wait_for_timeout(25)
        settled(page, path, page.evaluate('performance.now()'))
        panels[path] = names
    return panels


def designers(page, base):
    durations = {}
    for path, link, panel in [('/models', '进入设计', '.studio-tabs'),
                              ('/workflows', '设计流程 →', '.wfd-editor')]:
        page.goto(base + path)
        button = page.get_by_role('button', name=link, exact=True).first
        button.wait_for()
        start = page.evaluate('performance.now()')
        button.click()
        page.locator(panel).wait_for()
        durations[path] = settled(page, path, start)
        if path == '/models':
            controls = page.locator('.studio-tabs button')
            for index in list(range(1,controls.count())) + [0]:
                controls.nth(index).dispatch_event('click')
                page.wait_for_timeout(40)
        else:
            for name in ['节点信息', '出口信息', '高级设置', '流程编排']:
                page.get_by_role('button', name=name, exact=True).first.click()
        settled(page, path, page.evaluate('performance.now()'))
    return durations


def percentiles(samples):
    ordered = sorted(samples)
    return {f'p{q}': ordered[math.ceil(len(ordered) * q / 100) - 1] for q in [50,95,99]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', default='http://127.0.0.1:15177')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = {}
    session = login('admin')
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        errors = []
        for stage in [inner_panels, ledgers, slow_return, designers, bursts, routes]:
            ctx = context(browser, session)
            page = ctx.new_page()
            page.set_default_timeout(7000)
            instrument(page)
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            result[stage.__name__] = stage(page, args.base.rstrip('/'))
            ctx.close()
            assert not errors, errors
            print(stage.__name__, 'passed', flush=True)
        browser.close()
    result['pageErrors'] = errors
    result['summaryMs'] = {k: percentiles(list(v.values())) for k,v in result['routes'].items()}
    result['summaryMs']['ledgerPanels'] = percentiles(result['ledgers'])
    if args.out:
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(result['summaryMs'], flush=True)
