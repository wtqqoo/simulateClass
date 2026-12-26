import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import server


def client():
    url=f"http://127.0.0.1:{server.PORT}"
    return TestClient(server.app,base_url=url,headers={"origin":url})


class Classroom(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env=patch.multiple(server,DB=os.path.join(self.temp.name,'test.sqlite3'),MODEL="test")
        env.start()
        self.addCleanup(env.stop)
        self.c=client()
        self.roles=[dict(name=name,language='英语',level=2,trait='爱提问',known='跑',unknown='搬',w=2)
                    for name in ['Jack','Somchai','Yuki','Maria']]
        self.start()

    def start(self,engine='rule'):
        self.room=self.c.post('/rooms',json=dict(engine=engine,profiles=self.roles)).json()
        self.url='/rooms/'+self.room['id']

    def ask(self,q,target=0,status=200):
        r=self.c.post(self.url+'/turn',json=dict(q=q,target=target,policy='one',version=self.room['version']))
        self.assertEqual(r.status_code,status)
        if status==200:
            self.room=r.json()
            return self.room['history'][-1]

    def test_reload_undo_delete(self):
        a=self.ask('门开着')
        self.ask('门锁了')
        m=self.ask('换个说法')['state']['memory']
        self.assertEqual([p['attempts'] for p in m],[1,0,0,0])
        self.assertEqual(client().get(self.url).json(),self.room)
        self.assertEqual(self.c.post(self.url+'/undo?version=1').status_code,409)
        r=self.c.post(self.url+'/undo?version=4').json()
        self.assertEqual(r['history'][-1]['state']['memory'][0]['attempts'],0)
        self.assertEqual(r['history'][0],a)
        self.c.delete(self.url)
        self.assertEqual(self.c.get(self.url).status_code,404)

    def test_private_context(self):
        self.start("local")
        with patch.object(server,'generate',return_value='老师？') as fake:
            self.ask('甲私有',0)
            self.ask('乙私有',1)
            self.assertNotIn('甲私有',str(fake.call_args))
            self.ask('下一问',0)
            self.assertNotIn('乙私有',str(fake.call_args))
            self.assertIn('甲私有',str(fake.call_args))
            self.assertEqual(len(fake.call_args.args[1]),4)
            fake.side_effect=server.HTTPException(502)
            self.ask('失败',status=502)
            self.assertEqual(self.room,self.c.get(self.url).json())

    def test_schedule(self):
        self.assertEqual([self.ask('门开着',-1)['ids'] for _ in range(4)],[[0],[1],[2],[3]])
        for p in self.roles:
            p['w']=0
        self.start()
        self.assertEqual(self.ask('门锁了',-1)['ids'],[])
        self.assertEqual(self.ask('请你说',2)['ids'],[2])

    def test_guards(self):
        self.assertEqual(self.c.post('/rooms',headers={'origin':'https://example.org'}).status_code,403)
        self.assertEqual(self.c.post('/rooms',json={'engine':'rule','profiles':[]}).status_code,422)
        self.ask('无效',target=7,status=422)
        self.assertNotIn('KEY',self.c.get('/config').text)

    def test_prompted(self):
        self.ask('跟我说，跑不掉')
        self.ask('门开着')
        self.ask('门锁了')
        self.assertEqual(self.ask('换个说法')['state']['memory'][0]['attempts'],0)
