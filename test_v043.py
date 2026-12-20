import tempfile,unittest,tkinter as tk,sys,types
from pathlib import Path
from unittest.mock import patch
from foundry_bridge import Bridge,records
import core

class PairingTests(unittest.TestCase):
    def test_prepared_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            s=Path(d); b=Bridge(port=0)
            try:
                code=b.prepare(); self.assertEqual(len(code),32); self.assertEqual(code,b.prepare())
                auth='Bearer '+code; data={'snapshots':[{'kind':'character','text':'Health 46/46'}]}
                self.assertEqual(b.accept(auth,data),425); self.assertEqual(b.accept(auth,{'snapshots':[]}),425); self.assertFalse((s/'foundry.jsonl').exists())
                self.assertEqual(b.accept('Bearer wrong',data),401)
                self.assertEqual(b.start(s,prepared_token=code),code)
                self.assertEqual(b.accept(auth,{'snapshots':[]}),200); self.assertFalse((s/'foundry.jsonl').exists())
                self.assertEqual(b.accept(auth,data),200); self.assertEqual(len(records(s)),1)
                b.pause(True); self.assertEqual(b.accept(auth,{'snapshots':[]}),409); b.pause(False)
                b.stop(); self.assertEqual(b.accept(auth,data),401)
                new=b.prepare(); self.assertNotEqual(code,new); self.assertEqual(b.accept(auth,data),401)
                with self.assertRaises(ValueError): b.start(s,prepared_token=code)
            finally: b.close()
    def test_desktop_permissions_and_pairing(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules,{'pyaudiowpatch':types.SimpleNamespace(),'openai':types.SimpleNamespace(OpenAI=object)}):
            import app
            with patch.object(app,'ROOT',Path(d)),patch.object(app.App,'refresh_devices',lambda self:None),patch.object(app.foundry_bridge,'Bridge',lambda notify:Bridge(notify,port=0)):
                root=tk.Tk()
                try:
                    ui=app.App(root)
                    self.assertFalse(ui.consent.get());self.assertFalse(ui.upload.get());self.assertFalse(ui.live.get()); self.assertEqual(ui.pair_code.get(),'')
                    dlg=ui.startup_permissions(); root.update_idletasks()
                    def widgets(w): return [w]+[x for c in w.winfo_children() for x in widgets(c)]
                    buttons=[w for w in widgets(dlg) if isinstance(w,tk.ttk.Button)]
                    next(w for w in buttons if w.cget('text')=='Skip for now').invoke();self.assertFalse(ui.foundry_enabled.get())
                    dlg=ui.startup_permissions();root.update_idletasks()
                    checks=[w for w in widgets(dlg) if isinstance(w,tk.ttk.Checkbutton)]; self.assertEqual(len(checks),4)
                    checks[0].invoke();checks[2].invoke();checks[3].invoke()
                    next(w for w in widgets(dlg) if isinstance(w,tk.ttk.Button) and w.cget('text')=='Continue with selected permissions').invoke()
                    self.assertTrue(ui.consent.get());self.assertFalse(ui.upload.get());self.assertFalse(ui.live.get());self.assertTrue(ui.foundry_enabled.get());code=ui.pair_code.get();self.assertEqual(len(code),32);self.assertIsNone(ui.bridge.session)
                    p=ui.campaign();self.assertFalse(list((p/'sessions').iterdir()))
                    ui.camp.set(next(k for k,v in ui.campaigns.items() if v!=p));ui.select_campaign();self.assertNotEqual(ui.pair_code.get(),code);self.assertFalse(ui.consent.get());self.assertFalse(ui.foundry_enabled.get());self.assertIsNone(ui.bridge.server)
                    ui.foundry_enabled.set(False);self.assertEqual(ui.pair_code.get(),'');ui.bridge.close()
                finally:root.destroy()
if __name__=='__main__': unittest.main()
