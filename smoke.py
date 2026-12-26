from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
    print(errors)
    assert page.locator('.card').count()==4
    page.locator('.card').first.click()
    for n in [1,3,4,5]:
        page.locator('#quick button').nth(n).click()
    assert '跑不掉' in page.locator('.say').first.inner_text()
    page.click('#undo')
    page.fill('input','箱子太重了，他搬得动吗？')
    page.press('input','Enter')
    assert '搬' in page.locator('.say').first.inner_text()
    page.click('#review')
    with page.expect_download() as dl:
        page.click('#save')
    assert dl.value.suggested_filename=='classroom.json'
    page.keyboard.press('Escape')
    page.set_viewport_size({'width':375,'height':820})
    assert page.evaluate('document.documentElement.scrollWidth<=375')
    assert not errors,errors
    b.close()
