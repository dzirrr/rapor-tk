import json,tempfile,unittest
from pathlib import Path
from docx import Document
from report_engine.prepare_template import reference_markers
from report_engine.generator import generate,validate,GRADES,GROUPS,GROUP_TABLE,all_paragraphs
ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=ROOT/'report_templates/master_template.docx'
class ReportTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'examples/ahmad.json').read_text(encoding='utf-8'))
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.dest=Path(self.tmp.name)/'test.docx'
    def render(self,engine='docxtpl'):
        return Document(generate(TEMPLATE,self.data,self.dest,engine,ROOT/'examples'))
    def test_required_field(self):
        self.data['fields']['full_name']=''; self.assertRaises(ValueError,validate,self.data)
    def test_missing_grade(self):
        self.data['groups']['surah'][0]['grade']=None; self.assertRaises(ValueError,validate,self.data)
    def test_bd_not_bb(self):
        d=self.render(); self.assertEqual([c.text.strip() for c in d.tables[7].rows[-1].cells[2:]],['']*4)
    def test_bd_not_allowed_development(self):
        self.data['groups']['religion'][0]['grade']='BD'; self.assertRaises(ValueError,validate,self.data)
    def test_negative_attendance(self):
        self.data['fields']['sick']=-1; self.assertRaises(ValueError,validate,self.data)
    def test_zero_attendance(self):
        self.assertEqual(validate(self.data)['absent'],0)
    def test_all_checklists_both_engines(self):
        for engine in ['python-docx','docxtpl']:
            with self.subTest(engine=engine):
                d=self.render(engine)
                for g in GROUPS:
                    rows={r.cells[1].text:r for r in d.tables[GROUP_TABLE[g]].rows if len(r.cells)==6 and r.cells[0].text.isdigit()}
                    for x in self.data['groups'][g]:
                        self.assertEqual([c.text.strip() for c in rows[x['name']].cells[2:]],[('✓' if x['grade']==v else '') for v in GRADES])
    def test_no_personal_reference_or_tokens(self):
        d=self.render(); text=' '.join(p.text for p in all_paragraphs(d)).casefold()
        for token in reference_markers()+['{{','}}','maryam contoh']:
            self.assertNotIn(token,text)
        self.assertIn('ahmad contoh',text)
    def test_dynamic_groups_and_theme(self):
        self.data['groups']['religion'].append({'name':'Indikator uji baru','grade':'MB'}); self.data['groups']['surah'].append({'name':'Surat uji','grade':'BD'}); self.data['themes'].append('Tema uji'); d=self.render()
        self.assertEqual(len(d.tables[6].rows),21); self.assertEqual(len(d.tables[7].rows),15); self.assertEqual(len(d.tables[2].rows),10)
        nums=[r.cells[0].text for r in d.tables[6].rows if r.cells[0].text.isdigit()]; self.assertEqual(nums,[str(x) for x in range(1,18)])
    def test_photo_and_recommendations(self):
        self.data['photo']='foto_sintetis.png'; self.data['recommendations'].append('Contoh keempat'); d=self.render(); self.assertEqual(len(d.inline_shapes),1); self.assertEqual(len(d.tables[13].cell(1,0).paragraphs),4)
    def test_no_photo_placeholder(self):
        d=self.render(); self.assertIn('Pas Foto',d.tables[0].cell(0,4).tables[0].cell(0,0).text)
    def test_template_syntax_rejected(self):
        self.data['fields']['full_name']='{{ test }}'; self.assertRaises(ValueError,validate,self.data)
    def test_arabic_and_special_chars(self):
        self.data['fields']['narrative_literasi']='ر dan ز & teks <contoh>'; d=self.render(); self.assertIn('ر dan ز & teks <contoh>',d.paragraphs[37].text)
if __name__=='__main__': unittest.main()
