"""Regression for the mobile admin landing and shared sales/executive KPI layout."""
import os
import re
from playwright.sync_api import expect, sync_playwright
from smoke import credentials

base = os.environ.get('XHC_MOBILE_URL', 'http://127.0.0.1:15175/m/').rstrip('/')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(args=['--no-proxy-server'])
    page = browser.new_page(viewport={'width': 390, 'height': 844})
    page.goto(base + '/')
    page.get_by_label('企业账号').fill('admin')
    page.get_by_label('登录密码').fill(credentials['admin'])
    page.get_by_role('button', name='登录工作空间').click()
    expect(page).to_have_url(base + '/applications')
    expect(page.locator('.m-page-title')).to_contain_text('应用目录')
    apps = page.locator('.mobile-applications')
    expect(apps.get_by_role('link', name='营销业务工作台', exact=True)).to_have_count(0)
    expect(apps.get_by_role('link', name='仓库管理', exact=True)).to_have_count(0)
    expect(apps.get_by_role('link', name='采购库存管理', exact=True)).to_have_count(1)
    apps.get_by_role('link', name='客户管理', exact=True).click()
    expect(page.locator('.phone-overview-title')).to_contain_text('我的经营概览')
    metrics = page.locator('.desk-headlines .pb-metric')
    expect(metrics).to_have_count(5)
    expect(page.locator('[data-briefing]')).to_have_count(0)
    for width in (320, 390, 430):
        page.set_viewport_size({'width': width, 'height': 844})
        lead, ar, payments = [metrics.nth(i).bounding_box() for i in range(3)]
        assert lead['width'] > 0 and lead['height'] > 1.8 * ar['height']
        assert lead['x'] < ar['x'] and payments['y'] > ar['y']
    expect(page.locator('.phone-service-card')).to_have_count(2)
    page.goto(base + '/')
    apps.get_by_role('link', name='CEO驾驶舱工作台', exact=True).click()
    expect(page.locator('.phone-overview-title h2')).to_have_text('经营概览')
    expect(metrics).to_have_count(5)
    for width in (320,390,430):
        page.set_viewport_size({'width':width,'height':844})
        lead, ar, payments = [metrics.nth(i).bounding_box() for i in range(3)]
        assert lead['height']>1.8*ar['height'] and lead['x']<ar['x'] and payments['y']>ar['y']
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    expect(metrics.first).to_contain_text('已复核营业收入')
    metrics.first.locator('summary').click()
    expect(page.locator('dialog[open]')).to_contain_text('已复核营业收入')
    page.get_by_label('关闭预览').click()
    for title,model in [('库龄明细','sc_aging'),('损益明细','fin_profit')]:
        page.get_by_role('button',name=title,exact=False).click()
        dialog=page.locator('dialog[open]')
        expect(dialog).to_contain_text(title)
        dialog.locator('footer button').click()
        expect(page).to_have_url(re.compile('/(?:ledger|model-view)/'+model))
        page.go_back()
    expect(page.locator('.desk-stage-metrics').get_by_role('button',name=re.compile('呆滞库存金额'))).to_be_visible()
    browser.close()
print('Admin login, application links, approved sales layout and CEO drill-down passed.')

