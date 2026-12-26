"""Local classroom server with optional local chat-completions adapter."""
import json, os, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MODEL = os.getenv("CLASS_MODEL", "")
PORT = int(os.getenv("CLASS_PORT", "8080"))
API = "http://127.0.0.1:%d/v1/chat/completions" % int(os.getenv("MODEL_PORT","11434"))

CLOUD = os.getenv("CLASS_CLOUD_MODEL", "")
URL = os.getenv("CLASS_CLOUD_URL", "")
KEY = os.getenv("CLASS_CLOUD_KEY", "")

def models():
    options = {}
    if MODEL:
        options["local"] = "本地 · " + MODEL
    if CLOUD and KEY and URL.startswith("https://"):
        options["cloud"] = "云端 · " + CLOUD
    return options

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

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
            self.respond({"models":models()})
        else:
            self.respond({},404)

    def do_POST(self):
        if self.path not in ("/reply", "/test"):
            return self.respond({},404)
        if self.headers.get("Origin") not in [f"http://{h}:{PORT}" for h in ("127.0.0.1","localhost")]:
            return self.respond({},403)
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=32768:
                return self.respond({},413)
            d=json.loads(self.rfile.read(n))
            engine=d.get("engine","local")
            if engine not in models():
                return self.respond({},400)
            if self.path=="/test":
                msgs=d["messages"]
                roles=[m["role"] for m in msgs]
                if roles not in (["system","user"],["system","user","assistant","user"]):
                    return self.respond({},400)
            else:
                msgs=[{"role":"system","content":"扮演学中文的学生，按你的水平自然反应，只说一句话或简短动作，可以不懂，不要讲课。"+d["profile"]}]
                for q,a in d["past"][-6:]:
                    msgs.extend([{"role":"user","content":q},{"role":"assistant","content":a}])
                msgs.append({"role":"user","content":"场景："+d["scene"]+"。老师："+d["q"]})
            headers={"Content-Type":"application/json"}
            if engine=="cloud":
                headers["Authorization"]="Bearer "+KEY
            body=dict(model=CLOUD if engine=="cloud" else MODEL,messages=msgs,stream=False,max_tokens=512)
            req=urllib.request.Request(URL if engine=="cloud" else API,json.dumps(body).encode(),headers)
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as res:
                choice=json.load(res)["choices"][0]
                if choice.get("finish_reason")=="length":
                    raise ValueError()
                text=choice["message"]["content"].strip()
            if not text or '<think>' in text:
                raise ValueError()
            self.respond({"text":text})
        except Exception:
            self.respond({"error":"model unavailable"},502)

if __name__=="__main__":
    print(f"http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1",PORT),Handler).serve_forever()
