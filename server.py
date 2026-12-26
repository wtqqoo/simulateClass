"""Local classroom server with optional local chat-completions adapter."""
import json, os, urllib.request
from pathlib import Path
import sqlite3
from contextlib import closing
from threading import Lock
from uuid import uuid4
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
import uvicorn
from agents import advance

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

DB = os.getenv("CLASS_DB", "classroom.sqlite3")
app = FastAPI(title="知语教室", version="0.5")
writer = Lock()


class Profile(BaseModel):
    name: str
    language: str
    level: int = Field(ge=1,le=6)
    trait: str
    known: str
    unknown: str
    w: int = Field(ge=0,le=2)


class Lesson(BaseModel):
    engine: Literal["local","cloud","rule"]
    profiles: list[Profile] = Field(min_length=4,max_length=4)


class Turn(BaseModel):
    version: int
    q: str = Field(min_length=1,max_length=300)
    target: int = Field(ge=-1,le=3)
    policy: Literal["all","one"]


@app.middleware("http")
async def guard(request: Request, call_next):
    hosts = {f"{h}:{PORT}" for h in ("localhost","127.0.0.1")}
    if request.headers.get("host") not in hosts:
        return Response(status_code=403)
    if request.method not in ("GET","HEAD") and request.headers.get("origin") not in {
            "http://"+h for h in hosts}:
        return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"]="no-store"
    return response


def connect():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS lessons
                    (id TEXT PRIMARY KEY, version INTEGER, data TEXT, updated TEXT)""")
    return conn


def read(key):
    with closing(connect()) as db:
        row=db.execute("SELECT version,data FROM lessons WHERE id=?",(key,)).fetchone()
    if not row:
        raise HTTPException(404,"课堂不存在")
    return dict(id=key,version=row[0],**json.loads(row[1]))


def save(room):
    key,version=room["id"],room["version"]
    data=json.dumps({k:v for k,v in room.items() if k not in ("id","version")},ensure_ascii=False)
    with closing(connect()) as db, db:
        if version==0:
            db.execute("INSERT INTO lessons VALUES(?,1,?,datetime('now'))",(key,data))
        elif not db.execute("UPDATE lessons SET data=?,version=version+1,updated=datetime('now') WHERE id=? AND version=?",
                            (data,key,version)).rowcount:
            raise HTTPException(409,"版本已变")
    room["version"]+=1
    return room


def generate(engine,msgs):
    if engine not in models():
        raise HTTPException(400,"未配置模型")
    cloud=engine=="cloud"
    headers={"Content-Type":"application/json"}
    if cloud:
        headers["Authorization"]="Bearer "+KEY
    body=dict(model=CLOUD if cloud else MODEL,messages=msgs,stream=False,max_tokens=512)
    req=urllib.request.Request(URL if cloud else API,json.dumps(body).encode(),headers)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=45) as res:
            choice=json.load(res)["choices"][0]
            text=choice["message"]["content"].strip()
            if choice.get("finish_reason")=="length" or not text or '<think>' in text:
                raise ValueError()
            return text
    except Exception as e:
        raise HTTPException(502,"模型调用失败") from e


@app.get("/")
@app.get("/demo.html")
def demo():
    return FileResponse(Path(__file__).with_name("demo.html"))


@app.get("/index.html")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/config")
def config():
    return {"models":models(),"persistent":True}


@app.post("/test")
def test(d:dict):
    msgs=d.get("messages",[])
    if [m.get("role") for m in msgs] not in (["system","user"],["system","user","assistant","user"]):
        raise HTTPException(400)
    return {"text":generate(d.get("engine"),msgs)}


@app.post("/rooms")
def create(data:Lesson):
    label={"rule":"后端规则",**models()}.get(data.engine)
    if not label:
        raise HTTPException(400)
    return save(dict(id=uuid4().hex,version=0,history=[],label=label,**data.model_dump()))


@app.get("/rooms")
def rooms():
    with closing(connect()) as db:
        return [dict(id=k,updated=t,label=l,count=n,engine=e) for k,t,l,n,e in db.execute(
            """SELECT id,updated,json_extract(data,'$.label'),json_array_length(data,'$.history'),
            json_extract(data,'$.engine') FROM lessons ORDER BY updated DESC,rowid DESC""")]


@app.get("/rooms/{key}")
def get(key:str):
    return read(key)


def current(key,version):
    room=read(key)
    if room["version"]!=version:
        raise HTTPException(409,"请重新载入课堂")
    return room


@app.post("/rooms/{key}/turn")
def respond(key:str,turn:Turn):
    with writer:
        room=current(key,turn.version)
        if room["engine"]!="rule" and models().get(room["engine"])!=room["label"]:
            raise HTTPException(409,"模型已变化")
        room["history"].append(advance(room,turn,generate))
        return save(room)


@app.post("/rooms/{key}/undo")
def undo(key:str,version:int):
    with writer:
        room=current(key,version)
        if not room["history"]:
            raise HTTPException(409)
        room["history"].pop()
        return save(room)


@app.delete("/rooms/{key}")
def delete(key:str):
    with writer, closing(connect()) as db, db:
        if not db.execute("DELETE FROM lessons WHERE id=?",(key,)).rowcount:
            raise HTTPException(404)
    return {"deleted":True}


if __name__=="__main__":
    uvicorn.run(app,host="127.0.0.1",port=PORT)
