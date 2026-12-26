"""Randomize collected transcripts. Keep the key locally until review is complete."""
import argparse,csv,json,secrets
from pathlib import Path
from collect import cases,schedule
def blind(files,out,stage):
    bank={q['id']:q for q in cases()}
    expected={(q['id'],i) for q,i in schedule(stage)}
    rows=[]
    for f in files:
        got=set()
        records=[json.loads(l) for l in f.read_text(encoding='utf-8-sig').splitlines() if l.strip()]
        if len({(r['model'],r.get('settings','')) for r in records})!=1:
            raise ValueError('每份答卷只能有一个版本和配置')
        for r in records:
            k=(r['id'],r['repeat'])
            if r['stage']!=stage or k not in expected or k in got or r['status'] not in ('ok','error'):
                raise ValueError('检查阶段、题号、重复次数或状态')
            if r['status']=='ok' and not all(r[key].strip() for key in ('answer1','answer2')):
                raise ValueError('不能用空白表示沉默或成功')
            got.add(k)
            rows.append((f,r))
        if got!=expected:
            raise ValueError('答卷不完整。未运行题请保留为 error，不要删行。')
    secrets.SystemRandom().shuffle(rows)
    out.mkdir(parents=True,exist_ok=False)
    with (out/'盲卷.jsonl').open('w',encoding='utf-8') as b,(out/'组织者保留.jsonl').open('w',encoding='utf-8') as k,(out/'空白审阅表.csv').open('w',encoding='utf-8-sig',newline='') as c:
        w=csv.writer(c)
        w.writerow(['盲号','题号','状态','角色0-2','依据0-2','连贯0-2','自然0-2','严重问题','等级','原话证据','审核意见'])
        for n,(f,r) in enumerate(rows,1):
            ref='B%04d'%n
            q=bank[r['id']]
            anon=dict(blind=ref,id=q['id'],role=q['role'],scene=q['scene'],first=q['first'],answer1=r['answer1'],
                      follow=q['follow'],answer2=r['answer2'],status=r['status'])
            b.write(json.dumps(anon,ensure_ascii=False)+'\n')
            k.write(json.dumps(dict(blind=ref,source=f.name,model=r['model'],id=q['id'],repeat=r['repeat']),ensure_ascii=False)+'\n')
            w.writerow([ref,r['id'],r['status']]+['']*8)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--stage',required=True,choices=['check','pilot','extended'])
    a.add_argument('--out',type=Path,required=True)
    a.add_argument('files',nargs='+',type=Path)
    args=a.parse_args()
    if len({p.resolve() for p in args.files})!=len(args.files):a.error('答卷文件重复')
    blind(args.files,args.out,args.stage)
