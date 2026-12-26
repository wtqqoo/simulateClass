"""Local classroom server with optional local chat-completions adapter."""
import json, os, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MODEL = os.getenv("CLASS_MODEL", "")
PORT = int(os.getenv("CLASS_PORT", "8080"))
API = "http://127.0.0.1:%d/v1/chat/completions" % int(os.getenv("MODEL_PORT","11434"))

class Handler(BaseHTTPRequestHandler):
    def respond(self, obj, status=200):
        page = isinstance(obj, bytes)
        data = obj if page else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if page else "application/json")+"; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/","/index.html"):
            self.respond(Path(__file__).with_name("index.html").read_bytes())
        elif self.path == "/config":
            self.respond({"model":MODEL})
        else:
            self.respond({},404)

    def do_POST(self):
        if self.path != "/reply" or not MODEL:
            return self.respond({},404)
        if self.headers.get("Origin") not in [f"http://{h}:{PORT}" for h in ("127.0.0.1","localhost")]:
            return self.respond({},403)
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=32768:
                return self.respond({},413)
            d=json.loads(self.rfile.read(n))
            msgs=[{"role":"system","content":"扮演学中文的学生，按你的水平自然反应，只说一句话或简短动作，可以不懂，不要讲课。"+d["profile"]}]
            for q,a in d["past"][-6:]:
                msgs.extend([{"role":"user","content":q},{"role":"assistant","content":a}])
            msgs.append({"role":"user","content":"场景："+d["scene"]+"。老师："+d["q"]})
            body=dict(model=MODEL,messages=msgs,stream=False,max_tokens=256)
            req=urllib.request.Request(API,json.dumps(body).encode(),{"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=30) as res:
                text=json.load(res)["choices"][0]["message"]["content"].strip()
            if not text or '<think>' in text:
                raise ValueError()
            self.respond({"text":text})
        except Exception:
            self.respond({"error":"local model unavailable"},502)

if __name__=="__main__":
    print(f"http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1",PORT),Handler).serve_forever()
