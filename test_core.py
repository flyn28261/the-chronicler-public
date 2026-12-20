import tempfile, unittest, wave, struct
from pathlib import Path
from types import SimpleNamespace
import core
class Fake:
    def __init__(self):
        self.calls=[]; self.audio=SimpleNamespace(transcriptions=SimpleNamespace(create=self.transcribe)); self.responses=SimpleNamespace(create=self.respond)
    def transcribe(self,**kw): self.calls.append(('audio',kw['model'])); return SimpleNamespace(text='The party found a gemstone.')
    def respond(self,**kw): self.calls.append(('text',kw)); return SimpleNamespace(output_text='Confirmed: gemstone found.')
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.gm=core.create_campaign(self.root,'DCC','GM','DCC'); self.player=core.create_campaign(self.root,'Cosmere','Player','Cosmere'); self.fake=Fake()
    def tearDown(self): self.temp.cleanup()
    def test_isolation(self):
        f=self.root/'secret.md'; f.write_text('gemstone secret dragon ambush'); core.import_reference(self.gm,f)
        self.assertIn('dragon ambush',core.context(self.gm,'gemstone')); self.assertNotIn('dragon',core.context(self.player,'gemstone'))
        core.ask(self.fake,'model',self.player,'gemstone'); self.assertNotIn('dragon',self.fake.calls[-1][1]['input']); self.assertIn('PLAYER MODE',self.fake.calls[-1][1]['instructions']); self.assertFalse(self.fake.calls[-1][1]['store'])
    def audio(self,s,name,level):
        with wave.open(str(s/name),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(struct.pack('<h',level)*1600)
    def test_process_and_retry(self):
        s=core.new_session(self.gm); self.audio(s,'0000000s-output.wav',500); self.audio(s,'0000000s-mic.wav',0)
        core.process_block(self.fake,'audio','text',self.gm,s,'0000000s'); self.assertEqual(len(self.fake.calls),2)
        self.assertIn('gemstone',core.transcript(s)); self.assertIn('Silence skipped',core.transcript(s))
        core.process_block(self.fake,'audio','text',self.gm,s,'0000000s'); self.assertEqual(len(self.fake.calls),2)
        core.finalize(self.fake,'text',self.gm,s); self.assertTrue((s/'summary.md').exists())
    def test_silent_block(self):
        s=core.new_session(self.player); self.audio(s,'0000000s-output.wav',0); core.process_block(self.fake,'audio','text',self.player,s,'0000000s'); self.assertEqual(self.fake.calls,[])
if __name__=='__main__': unittest.main()
