import tempfile,unittest
from pathlib import Path
from foundry_bridge import Bridge,records,profile_text,evidence_parts
import core
from test_core import Fake
class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name);self.p=core.create_campaign(self.root,'Test','Player','Cosmere');self.s=core.new_session(self.p);self.b=Bridge(port=0);self.token=self.b.start(self.s)
    def tearDown(self):self.b.close();self.tmp.cleanup()
    def put(self,kind,text,key='row',**kw):
        return self.b.accept('Bearer '+self.token,{'snapshots':[dict(kind=kind,text=text,fragments=[{'key':key,'text':text}],**kw)]})
    def test_merge_scroll_update_and_actor_isolation(self):
        self.put('actions','First talent','first',actor='Hero',section='actions');self.put('actions','Second talent','second',actor='Hero',section='actions');self.put('actions','First talent','first',actor='Hero',section='actions')
        self.assertEqual(len(records(self.s)),2);self.put('actions','Changed talent','first',actor='Hero',section='actions');self.put('actions','Other actor','first',actor='Other',section='actions')
        t=profile_text(self.s,{'actions'});self.assertIn('Changed talent',t);self.assertIn('Second talent',t);self.assertIn('Other actor',t);self.assertNotIn('First talent',t)
    def test_history_only_same_campaign_and_not_future(self):
        self.put('inventory','My spear',actor='Hero',section='inventory');s2=self.s.parent/'zz-later';s2.mkdir();other=core.create_campaign(self.root,'Other','GM','Other');s3=core.new_session(other)
        self.assertIn('My spear',profile_text(s2,history=True));self.assertNotIn('My spear',profile_text(s3,history=True));self.assertNotIn('My spear',profile_text(s2,history=False))
    def test_message_identity_and_delta(self):
        self.put('chat','Roll 20','result',message_id='a');self.put('chat','Roll 20','result',message_id='b');self.put('chat','Roll 20','result',message_id='a');self.put('chat','Spirit damage','damage',message_id='a')
        self.assertEqual(len(records(self.s)),3);parts=evidence_parts(self.s);self.assertEqual(len(parts),2);self.assertIn('Spirit damage',parts[0]);self.assertIn('Roll 20',parts[0]);self.assertIn('Roll 20',parts[1])
    def test_recap_only_approved_chat_combat(self):
        core.write(self.s/'0000000s-mic.transcript.txt','Players discuss travel.');self.put('chat','Public roll','x',message_id='a',event_time=self.b.started_wall.isoformat());self.put('biography','PRIVATE character detail',actor='Hero');self.put('combat','Round 2')
        f=Fake();core.player_recap(f,'text',self.s,False);self.assertNotIn('Public roll',f.calls[-1][1]['input']);core.player_recap(f,'text',self.s,True);q=f.calls[-1][1]['input'];self.assertIn('Public roll',q);self.assertIn('Round 2',q);self.assertNotIn('PRIVATE character',q)
    def test_long_report_all_batches(self):
        for i in range(7):core.write(self.s/f'{i:07d}s.notes.md',f'MARKER{i} '+('x'*50000))
        self.put('combat','END-FOUNDRY');f=Fake();core.finalize(f,'text',self.p,self.s);inputs='\n'.join(x[1]['input'] for x in f.calls if x[0]=='text');self.assertTrue(all(f'MARKER{i}' in inputs for i in range(7)));self.assertIn('END-FOUNDRY',inputs);self.assertTrue((self.s/'summary.md').exists())
    def test_bad_fragment_rejected_and_token_rotates(self):
        self.assertEqual(self.b.accept('Bearer '+self.token,{'snapshots':[{'kind':'chat','text':'x','fragments':[{'key':None,'text':'x'}]}]}),400);self.assertFalse(records(self.s));self.b.pause(True);self.assertEqual(self.put('combat','paused'),409);self.b.pause(False);self.assertEqual(self.put('combat','valid'),200);self.b.stop();self.assertEqual(self.put('combat','ended'),401)
if __name__=='__main__':unittest.main()
