import tempfile, unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
import structured_data as sd
import foundry_bridge as fb
import core
from test_core import Fake
class StructuredTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.p=core.create_campaign(Path(self.tmp.name),'Cosmere','Player','Cosmere');self.s=core.new_session(self.p);self.b=fb.Bridge(port=0);self.token=self.b.start(self.s)
    def tearDown(self):self.b.close();self.tmp.cleanup()
    def put(self,kind,rows=(),**fields):
        return self.b.accept('Bearer '+self.token,{'snapshots':[dict(kind=kind,text='visible row',structured=list(rows),**fields)]})
    def row(self,group,label,value,key='x'):
        return dict(group=group,label=label,value=value,key=key,extra='')
    def test_structure_merges_and_preserves_zero(self):
        self.put('inventory',[self.row('Inventory','Sword','1')],actor='Hero');self.put('inventory',[self.row('Inventory','Sword','0')],actor='Hero');self.put('inventory',[self.row('Inventory','Hammer','1','y')],actor='Hero');self.put('inventory',[self.row('Inventory','Sword','2')],actor='Other')
        rows,_,_=sd.collect(fb.records(self.s));self.assertEqual(len(rows),3);self.assertIn(('Hero','Sword','0'),[(x['actor'],x['label'],x['value']) for x in rows]);self.assertIn('Hammer',fb.structured_context(self.s))
    def test_chat_chronology(self):
        old=(self.b.started_wall-timedelta(days=7)).isoformat();now=datetime.now(timezone.utc).isoformat()
        for key,fields in [('a',dict(event_time=old)),('b',dict(event_time=now)),('c',dict(event_age='7d 21h ago')),('d',{})]:self.put('chat',[self.row('Chat','Visible chat card','Roll 20')],message_id=key,**fields)
        self.put('chat',[self.row('Chat','Visible chat card','Roll 20')],message_id='a',event_time=old)
        _,chat,_=sd.collect(fb.records(self.s));self.assertEqual([r['event_class'] for r in chat],['historical','session','historical','unknown']);self.assertEqual(len(chat),4);self.assertIn('historical event time',fb.evidence(self.s))
    def test_legacy_no_false_stats(self):
        self.put('attributes',actor='Hero');self.assertEqual(sd.collect(fb.records(self.s))[0],[])
    def test_validation_no_partial_write(self):
        self.assertEqual(self.put('inventory',[self.row('bogus','x','1')]),400);self.assertFalse(fb.records(self.s))
    def test_report_structured_context_and_privacy(self):
        self.put('inventory',[self.row('Inventory','Hammer','1')],actor='Hero');self.put('chat',[self.row('Chat','Visible chat card','roll')],message_id='a',event_age='7d ago');f=Fake();core.finalize(f,'test',self.p,self.s);self.assertIn('Hammer: 1',f.calls[-1][1]['input']);self.assertNotIn('historical event time',f.calls[-1][1]['input']);self.put('chat',[self.row('Chat','Visible chat card','new roll')],message_id='b',event_time=datetime.now(timezone.utc).isoformat());core.player_recap(f,'test',self.s,True);self.assertNotIn('Hammer',f.calls[-1][1]['input']);self.assertNotIn('historical event time',f.calls[-1][1]['input'])
    def test_history_campaign_boundary(self):
        self.put('attributes',[self.row('Resources','Health','46/46')],actor='Hero');later=self.s.parent/'zz';later.mkdir();other=core.new_session(core.create_campaign(Path(self.tmp.name),'Other','GM','DCC'));self.assertIn('46/46',fb.structured_context(later));self.assertNotIn('46/46',fb.structured_context(other))
if __name__=='__main__':unittest.main()
