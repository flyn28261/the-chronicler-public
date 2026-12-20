import tkinter as tk
import unittest
import journal_markup

class MarkupTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk(); self.root.withdraw(); self.w = tk.Text(self.root, font=('Arial',11))
        journal_markup.configure(self.w, dict(gold='#d6b878',panel='#191f26',muted='#a6b0b6',green='#80c8ad'))
    def tearDown(self): self.root.destroy()
    def test_bold(self):
        journal_markup.render(self.w, 'A **fast turn** has *two* actions. ***Both.***')
        self.assertEqual(self.w.get('1.0','end-1c').strip(), 'A fast turn has two actions. Both.')
        self.assertIn('bold',self.w.tag_names('1.2')); self.assertIn('italic',self.w.tag_names('1.16'))
        self.assertIn('bolditalic', self.w.tag_names('1.29'))
        self.assertEqual(self.w.cget('state'),'disabled')
    def test_structure(self):
        journal_markup.render(self.w, '## Combat\n\n- **Fast turn**\n- Slow turn\n\n| A | B |\n|---|---|\n| 2 | 3 |\n\n`**literal**`')
        text=self.w.get('1.0','end-1c'); self.assertIn('• Fast turn',text); self.assertIn('A   │   B',text); self.assertIn('**literal**',text)
        self.assertIn('h2',self.w.tag_names('1.0'))
    def test_refresh(self):
        journal_markup.render(self.w,'**old**'); journal_markup.render(self.w,'new')
        self.assertEqual(self.w.get('1.0','end-1c').strip(),'new'); self.assertNotIn('bold', self.w.tag_names('1.0'))
if __name__=='__main__': unittest.main()
