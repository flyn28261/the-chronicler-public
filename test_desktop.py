"""Tk interface smoke test with simulated Windows audio/API imports."""
import sys,tempfile,types,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch
class Desktop(unittest.TestCase):
    def test_dashboard_and_campaign_selection(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules,{'pyaudiowpatch':types.SimpleNamespace(),'openai':types.SimpleNamespace(OpenAI=object)}):
            import app,core
            with patch.object(app,'ROOT',Path(d)),patch.object(app.App,'refresh_devices',lambda self:None):
                root=tk.Tk()
                try:
                    ui=app.App(root);root.update_idletasks()
                    with patch.object(app.model_storage, "preference", return_value=Path(d)/"prefs.json"):
                        with patch.object(app.filedialog, "askdirectory", return_value=d):
                            ui.storage_picker.invoke()
                        self.assertIn("GiB free", ui.storage_status.get())
                        with patch.object(app.filedialog, "askdirectory", return_value=""):
                            ui.storage_picker.invoke()
                        self.assertEqual(app.model_storage.current(), Path(d)/"Chronicler Models")
                    self.assertEqual(ui.mode.get(), "Local")
                    ui.mode.set("Hybrid")
                    ui.upload.set(True)
                    ui.live.set(True)
                    ui.mode.set("Cloud")
                    self.assertFalse(ui.upload.get())
                    self.assertFalse(ui.live.get())
                    ui.key.set("")
                    self.assertIn("No API key", ui.api_status.get())
                    ui.key.set("test-placeholder")
                    self.assertIn("untested", ui.api_status.get())
                    self.assertNotIn("test-placeholder", ui.api_status.get())
                    ui.upload.set(False)
                    with patch.object(app.messagebox, "showwarning") as warning:
                        self.assertIsNone(ui.credentials())
                        self.assertIn("consent", warning.call_args.args[1])
                    self.assertEqual(ui.tabs.index("current"), 4)
                    ui.pair_foundry_btn.invoke()
                    self.assertEqual(ui.tabs.tab("current", "text"), "Foundry")
                    self.assertFalse(ui.foundry_enabled.get())
                    self.assertEqual(ui.pair_code.get(), "")
                    self.assertFalse(ui.upload.get())
                    self.assertFalse(ui.capture)
                    ui.key.set("")
                    self.assertEqual([ui.dashboard_tabs.tab(x,'text') for x in ui.dashboard_tabs.tabs()],['Character','Inventory','Combat','Quests & NPCs'])
                    p=ui.campaign();s=core.new_session(p);ui.changed();token=ui.bridge.start(s)
                    ui.bridge.accept('Bearer '+token,{'snapshots':[{'kind':'inventory','text':'Test spear','actor':'Test','section':'inventory','structured':[{'group':'Inventory','label':'Test spear','value':'1','extra':'Weapon','key':'item1'}]}]});ui.load_session()
                    root.update_idletasks()
                    def values(w):
                        return ([w.item(i,'values') for i in w.get_children()] if isinstance(w,tk.ttk.Treeview) else [])+sum([values(c) for c in w.winfo_children()],[])
                    self.assertIn('Test spear',str(values(ui.codex.frames['Inventory'])))
                    other=next(k for k,v in ui.campaigns.items() if v!=p);ui.camp.set(other);ui.changed();self.assertNotIn('Test spear',str(values(ui.codex.frames['Inventory'])))
                    self.assertEqual(ui.tabs.tab(4,'text'),'Settings');self.assertEqual(ui.tabs.tab(5,'text'),'Foundry')
                    ui.bridge.close()
                finally:root.destroy()
if __name__=='__main__':unittest.main()
