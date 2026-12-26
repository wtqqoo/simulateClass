import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME_BIN'))
    page=b.new_page()
    page.set_default_timeout(3000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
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
    # Deterministic recognition, without accessing a real microphone.
    page.evaluate("""window.SpeechRecognition = class {
        start(){ this.onresult({results:[[{transcript:'门开着'}]]}); this.onend() }
    }; void 0""")
    page.on('dialog',lambda d:d.accept())
    page.click('#mic')
    assert page.input_value('#question')=='门开着'
    previous=page.locator('article').count()
    page.click('#send')
    assert page.locator('article').count()==previous+1

    import server, threading, json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    received=[]
    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({'choices':[{'message':{'content':'模拟回包'}}]}).encode())
    import tempfile,uvicorn,socket,time
    temp=tempfile.TemporaryDirectory()
    server.DB=temp.name+'/test.db'
    http=ThreadingHTTPServer(('127.0.0.1',0),Fake)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    server.API=f'http://127.0.0.1:{http.server_port}/v1/chat/completions'
    server.MODEL='test'
    sock=socket.socket();sock.bind(('127.0.0.1',0));server.PORT=sock.getsockname()[1]
    web=uvicorn.Server(uvicorn.Config(server.app,log_level='error'))
    threading.Thread(target=web.run,kwargs={'sockets':[sock]},daemon=True).start()
    while not web.started:time.sleep(.02)
    page.goto(f'http://127.0.0.1:{server.PORT}/')
    page.click('#suggest')
    assert page.locator('.seat.fresh').count()==4
    assert not received
    page.click('#lab')
    page.select_option('#engine','local')
    page.wait_for_selector('#log article',state='detached')
    page.locator('.card').first.click()
    page.locator('#quick button').first.click()
    page.wait_for_selector('article',timeout=3000)
    assert len(received[0]['messages'])==2
    assert '模拟回包' in page.locator('article').inner_text()
    page.click('#undo')
    page.wait_for_selector('#log article',state='detached')
    page.select_option('#engine','rule')
    page.click('#edit')
    page.fill('#known','跑')
    page.fill('#unknown','门')
    page.click('#apply')
    page.locator('#quick button').nth(3).click()
    page.wait_for_selector('#log article')
    assert '“门”' in page.locator('.say').first.inner_text()
    page.click('#all')
    page.select_option('#policy','one')
    page.locator('#quick button').first.click()
    page.wait_for_selector('#log article:nth-child(2)')
    assert page.locator('article').last.locator('b').count()==1
    page.select_option('#engine','local')
    page.click('#quiz')
    case=dict(id='Q001',role='Jack',system='测试',scene='首听',first='首问',follow='第二轮专用')
    page.set_input_files('#bank',dict(name='questions.jsonl',mimeType='text/plain',
        buffer=json.dumps(case).encode()))
    page.click('#run')
    page.wait_for_function("document.getElementById('paper').textContent.includes('模拟回包')",timeout=4000)
    assert '第二轮专用' not in str(received[-2])
    assert '第二轮专用' in str(received[-1])
    assert len(received[-1]['messages'])==4
    page.wait_for_selector('#log article',state='detached')
    page.click('#exam button:last-child')
    page.reload()
    page.click('#lessons')
    page.locator('#saved article').filter(has_text='2 轮').get_by_text('继续').click()
    page.wait_for_selector('#log article:nth-child(2)')
    assert page.locator('#log article').count()==2
    page.click('#review')
    assert '学生记忆' in page.inner_text('#summary')
    assert not errors,errors
    b.close()
