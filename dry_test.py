"""Test ONLY collection logic, using dummy strings in a temporary directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
import io,json
from collect import run,cases,schedule
from blind import blind
def fake(m):
    assert [x['role'] for x in m] in (['system','user'],['system','user','assistant','user'])
    if len(m)==4:assert m[2]['content']=='占位一'
    assert all('警惕' not in x['content'] for x in m)
    return ('占位一' if len(m)==2 else '占位二',0)
def test():
    qs=cases()
    assert len(qs)==100 and len({q['id'] for q in qs})==100
    for stage,N in [('check',1),('pilot',36),('extended',88)]:
        with TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            t=Path(tmp)
            files=[t/'fixture_A',t/'fixture_B']
            for f in files:run(stage,f.name,fake,f,'mock')
            blind(files,t/'out',stage)
            out=(t/'out'/'盲卷.jsonl').read_text(encoding='utf8')
            assert 'fixture_' not in out and 'mock' not in out
            rows=[json.loads(l) for l in out.splitlines()]
            assert len(rows)==N*2 and all(r['status']=='ok' and r['answer2']=='占位二' for r in rows)
            assert len({r['blind'] for r in rows})==N*2
            assert len((t/'out'/'组织者保留.jsonl').read_text(encoding='utf8').splitlines())==N*2
    print('通过。100 道题，双轮历史，首筛和复测规模，匿名分卷，映射完整性。未联网，未测模型。')
if __name__=='__main__':test()
