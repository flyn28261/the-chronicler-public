import unittest
from structured_data import component_rows,collect

class RenderedComponentTests(unittest.TestCase):
    def test_split_resource_labels_and_values(self):
        fs=[]
        for i,label,a,b in [(1,'Health','46','46'),(2,'Focus','4','6'),(3,'Investiture','7','7')]:
            base=f'section:4/section:2/section:0/app-actor-resource:{i}/div:0/'
            fs.append({'key':base+'div:0/span:0/text:0','text':label})
            fs.extend({'key':base+f'div:1/div:0/div:3/span:{j}/text:0','text':v} for j,v in enumerate([a,'/',b]))
        rows=component_rows(fs)
        self.assertEqual({r['label']:r['value'] for r in rows},{'Health':'46/46','Focus':'4/6','Investiture':'7/7'})
        # A truncated resource does not borrow values from other widgets.
        self.assertNotIn('Health',[r['label'] for r in component_rows(fs[1:])])
        record={'kind':'character','actor':'Test','captured':'first','fragments':fs,'structured':[]}
        changed=[dict(f) for f in fs]; changed[5]['text']='2'
        rows,_,_=collect([record,{**record,'captured':'second','fragments':changed}]); self.assertEqual(next(r for r in rows if r['label']=='Focus')['value'],'2/6')
    def test_grouped_defenses(self):
        fs=[]
        for i,label,value in [(0,'Physical','17'),(1,'Cognitive','15'),(2,'Spiritual','16')]:
            base=f'app-actor-attributes:0/div:0/div:{i}/'
            fs.extend({'key':base+k,'text':v} for k,v in [('span:0/text:0',label),('section:1/div:1/span:0/text:0','DEF'),('section:1/div:1/div:1/span:3/text:0',value)])
        self.assertEqual({r['label']:r['value'] for r in component_rows(fs)},{'Physical defense':'17','Cognitive defense':'15','Spiritual defense':'16'})
    def test_no_unrelated_data(self):
        self.assertEqual(component_rows([{'key':'div:0/span:0/text:0','text':'Health'},{'key':'div:1/span:0/text:0','text':'46/46'}]),[])
if __name__=='__main__':unittest.main()
