"""Two-turn, text-only test collector. No review keys are loaded."""
import argparse,json,os,random,re,time,urllib.request,urllib.parse
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def cases():
    return [json.loads(s) for s in (ROOT/'questions.jsonl').read_text(encoding='utf-8').splitlines()]
def msgs(q):
    return [dict(role='system',content=q['system']),dict(role='user',content=q['role']+'\n'+q['scene']+'\n老师：'+q['first'])]
def second(q,m,a):
    return m+[dict(role='assistant',content=a),dict(role='user',content='老师：'+q['follow'])]
def schedule(stage):
    qs=cases()
    pool={'check':qs[:1],'pilot':qs[:12],'extended':qs[12:]}[stage]
    out=[(q,i+1) for q in pool for i in range(3 if stage=='pilot' else 1)]
    random.Random(2601).shuffle(out)
    return out
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
def request(url,model,history):
    body=dict(model=model,messages=history,stream=False,temperature=0.6,max_tokens=512)
    headers={'Content-Type':'application/json'}
    if os.environ.get('CLASS_EVAL_KEY'):
        headers['Authorization']='Bearer '+os.environ['CLASS_EVAL_KEY']
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers)
    start=time.perf_counter()
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=90) as resp:
        data=json.load(resp)
    text=data['choices'][0]['message']['content']
    if not isinstance(text,str) or not text.strip() or data['choices'][0].get('finish_reason')=='length':
        raise ValueError('invalid response')
    return text,round(1000*(time.perf_counter()-start))
def run(stage,model,call,output,notes):
    with output.open('x',encoding='utf-8') as f:
        for q,i in schedule(stage):
            row=dict(model=model,stage=stage,id=q['id'],repeat=i,answer1='',answer2='',status='ok',
                     settings=notes,utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
            try:
                m=msgs(q)
                row['answer1'],row['ms1']=call(m)
                row['answer2'],row['ms2']=call(second(q,m,row['answer1']))
            except Exception as e:
                row['status']='error'
                row['error']=type(e).__name__
            f.write(json.dumps(row,ensure_ascii=False)+'\n')
            f.flush()
            print(q['id'],i,row['status'],flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k in ['model','url','out','notes']:a.add_argument('--'+k,required=True)
    a.add_argument('--stage',choices=['check','pilot','extended'],default='check')
    opts=a.parse_args()
    u=urllib.parse.urlsplit(opts.url)
    if not u.hostname or u.username or u.password or u.query or u.fragment or not (u.scheme=='https' or
            u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1')):
        a.error('请使用明确的 HTTPS 完整地址或本机回环地址，不要在地址中放密钥')
    run(opts.stage,opts.model,lambda m:request(opts.url,opts.model,m),Path(opts.out),opts.notes)
