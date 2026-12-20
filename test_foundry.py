import tempfile, unittest, json, urllib.request, urllib.error
from pathlib import Path
from foundry_bridge import Bridge, records, evidence
import core
from test_core import Fake
class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.p=Path(self.tmp.name); self.a=self.p/'a'; self.b=self.p/'b'; self.a.mkdir(); self.b.mkdir(); self.bridge=Bridge(port=0); self.token=self.bridge.start(self.a)
    def tearDown(self): self.bridge.close(); self.tmp.cleanup()
    def send(self,token=None,origin='chrome-extension://test',text='Health 46/46'):
        req=urllib.request.Request(f'http://127.0.0.1:{self.bridge.server.server_port}/capture',data=json.dumps({'snapshots':[{'kind':'attributes','text':text}]}).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+(self.token if token is None else token),'Origin':origin})
        try:
            with urllib.request.urlopen(req) as r: return r.status
        except urllib.error.HTTPError as e: return e.code
    def test_security(self):
        self.assertEqual(self.send('wrong'),401); self.assertEqual(self.send(origin='http://example.org'),403); self.assertFalse(records(self.a)); self.assertEqual(self.send(),200)
    def test_lifecycle(self):
        self.assertEqual(self.send(),200); self.assertEqual(self.send(),200); self.assertEqual(len(records(self.a)),1)
        self.bridge.pause(True); self.assertEqual(self.send(text='Health 40'),409); self.bridge.pause(False); self.assertEqual(self.send(text='Health 40'),200); self.assertIn('Health 40',evidence(self.a,latest=True)); self.assertNotIn('46/46',evidence(self.a,latest=True))
        new=self.bridge.start(self.b); self.assertEqual(self.send(),401); self.assertEqual(self.send(new),200); self.assertEqual(len(records(self.a)),2); self.assertEqual(len(records(self.b)),1); self.bridge.stop(); self.assertEqual(self.send(new),401)
    def test_report(self):
        self.send(); p=core.create_campaign(self.p,'Test','Player','Cosmere'); f=Fake(); core.finalize(f,'model',p,self.a); self.assertIn('Health 46/46',f.calls[-1][1]['input']); self.assertTrue((self.a/'summary.md').exists())
if __name__=='__main__': unittest.main()
