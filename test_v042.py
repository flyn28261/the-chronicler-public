import unittest
from structured_data import collect

def f(k,v):return {'key':k,'text':v}
def record(actor,fs,kind='character',rows=()):return {'kind':kind,'actor':actor,'fragments':fs,'structured':list(rows)}
class RealShapeTests(unittest.TestCase):
    def test_alias_and_ambiguity(self):
        header='section:4/header:1/div:0/h1:0/input:0/value'
        stat=dict(group='Stats',label='Level',value='6',extra='',key='Stats/Level')
        a=record('Example Hero',[f(header,'Example Hero “Hero”')],rows=[stat]);b=record('example hero',[],rows=[stat]);c=record('Other',[f(header,'Other')],rows=[stat]);self.assertEqual({x['actor'] for x in collect([a,b,c])[0]},{'Example Hero “Hero”','Other'})
        d=record('example hero',[f(header,'Example Hero Two')],rows=[stat]);self.assertEqual({x['actor'] for x in collect([a,b,d])[0]},{'Example Hero “Hero”','Example Hero Two','example hero'})
    def test_inventory_and_delta(self):
        p='app-actor-equipment-list:2/ul:0/'; k=p+'li:id=sword/section:0/'
        r=record('Hero',[f(p+'li:0/section:0/span:0/text:0','Weapons'),f(k+'div:1/span:0/text:0','Sword'),f(k+'div:1/span:1/span:0/text:0','Melee'),f(k+'div:2/span:1/text:0','1'),f(k+'div:3/span:1/text:0','4')],'inventory'); r2=record('Hero',[f(k+'div:2/span:1/text:0','0')],'inventory')
        rows=collect([r,r2])[0]; self.assertEqual(len(rows),1);self.assertEqual((rows[0]['label'],rows[0]['value']),('Sword','0'));self.assertIn('Displayed weight: 4',rows[0]['extra'])
    def test_goal_connection_and_no_fake_progress(self):
        r=record('Hero',[f('app-character-goals-list:1/ul:0/li:1/section:0/input:1/value','Help friend'),f('app-character-connections-list:1/ul:0/li:1/section:0/input:1/value','Friend')],'goals');rows=collect([r])[0];self.assertEqual({x['label']:x['value'] for x in rows},{'Help friend':'Progress unconfirmed','Friend':'Relationship details unconfirmed'})
    def test_effect_categories(self):
        fs=[]
        for i,cat in [(4,'Passive Effects'),(5,'Inactive Effects')]:
            p=f'app-actor-effects-list:{i}/ul:0/';fs.extend([f(p+'li:0/section:0/span:0/text:0',cat),f(p+'li:1/section:0/div:1/span:0/text:0','Same name'),f(p+'li:1/section:0/div:2/span:0/text:0','None')])
        rows=collect([record('Hero',fs,'effects')])[0];self.assertEqual({x['extra'] for x in rows},{'Passive Effects','Inactive Effects'})
    def test_action_delta(self):
        p='app-actor-actions-list:1/ul:3/li:id=skill/section:0/';a=record('Hero',[f(p+'span:1/text:0','Skill'),f(p+'div:2/i:0/text:0','1'),f(p+'div:3/span:0/text:0','1 Focus')],'actions');b=record('Hero',[f(p+'div:3/span:0/text:0','2 Focus')],'actions');r=collect([a,b])[0];self.assertEqual(len(r),1);self.assertIn('Action: 1 · Cost: 2 Focus',r[0]['value'])
if __name__=='__main__':unittest.main()
