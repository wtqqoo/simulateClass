"""No model or API calls. Run with Playwright and Chromium installed."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
    page = browser.new_page(viewport={'width':1366,'height':900})
    page.set_default_timeout(2600)
    errors=[]
    requests=[]
    page.on('request',lambda req:requests.append(req.url))
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept())
    page.goto(Path('demo.html').resolve().as_uri())
    def click(name):
        page.click('#'+name)
    def action(n):
        page.locator('#options button').nth(n).click()
    def select(n):
        page.locator('.seat').nth(n).click()
    def swap(n):
        click('switch')
        page.locator('[data-course]').nth(n).click()
    for lesson in (0,1):
        if lesson:swap(1)
        assert page.inner_text('#count')=='0 / 5'
        for _ in range(15):
            if page.inner_text('#count')=='5 / 5':break
            click('suggest')
        assert page.inner_text('#count')=='5 / 5'
        assert ('看不清' if lesson else '搬不动') in page.inner_text('#seats')
        click('finish')
        assert page.inner_text('#reviewText').count('✓')==5
        page.fill('#reflect','下次再查一次')
        with page.expect_download() as download:
            click('download')
        content=download.value.path().read_text()
        assert '下次再查一次' in content and content.count('### 第')>=10
        page.locator('#report [data-close]').click()
    swap(0)
    click('records')
    page.locator('#full button').nth(1).click()
    assert page.inner_text('#turn')=='共 1 轮'
    action(7)
    click('finish')
    assert '当前讲法：这是可能补语' in page.inner_text('#reviewText')
    click('again')
    click('rotate')
    action(0)
    assert page.locator('.seat.fresh').count()==1
    select(0)
    action(2)
    action(3)
    action(9)
    action(4)
    assert '撤掉提示再问' in str(page.locator('#steps li:not(.done)').all_text_contents())
    click('undo')
    click('pause')
    page.keyboard.press('Escape')
    page.reload()
    assert page.inner_text('#turn')=='共 4 轮'
    click('project')
    assert not page.locator('aside').is_visible()
    click('project')
    page.fill('#question','无关内容')
    page.press('#question','Enter')
    assert page.inner_text('#turn')=='共 4 轮'
    assert '无法识别' in page.inner_text('#notice')
    click('new')
    for width in (320,375,412,768,920,1230):
        page.set_viewport_size({'width':width,'height':890})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
    page.clock.install()
    click('play')
    for _ in range(15):
        page.clock.fast_forward(3500)
    assert page.inner_text('#count')=='5 / 5'
    assert not [url for url in requests if url.startswith('http')],requests
    assert not errors,errors
    browser.close()
    print('Demo OK')
