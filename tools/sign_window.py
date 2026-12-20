import sys, os, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import sign_release as s

def run(ask,confirm):
    stage='checking update.json and release files'
    try:
        f=json.loads((ROOT/'update.json').read_text(encoding='utf8'))
        if f['version']!=s.build_feed.VERSION or s.build_feed.build(ROOT,f['notes'])!=f:
            return 'Release files differ. Stop and check your original Publisher ZIP.'
        folder=Path(os.environ['LOCALAPPDATA'])/'ChroniclerPublisher'
        path=folder/'publisher-private.pem'
        if not path.exists() and (ROOT/'publisher.pub').exists():
            return 'Existing public key found. Restore your original private key from backup.'
        if not confirm(): return 'Canceled.'
        stage='opening password prompt'
        def prompt(msg):
            p=ask(msg)
            if p is None: raise KeyboardInterrupt
            if msg.startswith('New'):
                if len(p)<16: raise Short
                if any(ord(c)<32 for c in p): raise Invalid
                prompt.first=p
            if msg.startswith('Repeat') and p!=prompt.first: raise Mismatch
            return p
        s.getpass.getpass=prompt
        stage='unlocking existing key' if path.exists() else 'creating encrypted key in LocalAppData'
        key=s.load_key(folder)
        stage='writing public files and verifying signature in Publisher folder'
        s.sign(ROOT,key,f)
        return 'Success. Share only release-public.json from the folder containing update.json.'
    except Short: return 'Password too short. Use at least 16 characters.'
    except Invalid: return 'Unexpected control character. Paste using Ctrl+V in the password box.'
    except Mismatch: return 'Passwords did not match. No key created.'
    except KeyboardInterrupt: return 'Canceled.'
    except Exception as e:
        return f'Stopped while {stage}. {type(e).__name__} (OS code {getattr(e,"winerror",None)}).'
class Short(Exception): pass
class Invalid(Exception): pass
class Mismatch(Exception): pass
if __name__=='__main__':
    import tkinter as tk
    from tkinter import simpledialog,messagebox
    top=tk.Tk()
    top.withdraw()
    title='The Chronicler ' + s.build_feed.VERSION
    result=run(lambda m:simpledialog.askstring(title,m,show='*',parent=top),
               lambda:messagebox.askyesno(title,f'Sign release {s.build_feed.VERSION}? Continue only if you reviewed and trust this release.',parent=top))
    print(result)
    messagebox.showinfo(title,result,parent=top)
