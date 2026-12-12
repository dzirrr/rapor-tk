import json, tempfile, unittest, sqlite3
from contextlib import closing
from pathlib import Path
from app import create_app,DEFAULTS
from report_forms import GRADE_FIELDS, NARRATIVE_LABELS, EXTRAS, normalize,payload,progress
from report_engine.generator import generate
ROOT=Path(__file__).resolve().parents[1]
class ReportFormTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.db'; self.app=create_app(self.path); self.client=self.app.test_client()
        self.client.get('/')
        with self.client.session_transaction() as s: self.csrf=s['csrf']
        self.student=dict(full_name='Siswa Fiktif',nickname='Fiktif',nis='0009',gender='Laki-laki',birth_place='Bandung',birth_date='2021-05-10',religion='Islam',birth_order='1',siblings='0',address='Alamat fiktif')
        self.client.post('/students/new',data={'csrf':self.csrf,**self.student})
        self.cfg={**DEFAULTS,'teacher':'Guru Contoh','principal':'Kepala Contoh'}
        self.client.post('/settings',data={'csrf':self.csrf,**self.cfg})
        with closing(sqlite3.connect(self.path)) as c: self.sid=c.execute('select id from students').fetchone()[0]
        self.url='/reports/'+self.sid
    def save(self,revision=0,year='2026/2027',semester='1',**fields):
        return self.client.post(self.url,data={'csrf':self.csrf,'year':year,'semester':semester,'revision':str(revision),**fields},headers={'X-Requested-With':'XMLHttpRequest'})
    def complete(self):
        d={k:'BSH' for k in GRADE_FIELDS}
        d.update({'narrative_'+k:'Ananda berlatih huruf ر dan ز.' for k in NARRATIVE_LABELS})
        d.update(quran_method='Utsmani',quran_volume='1',quran_page='13',quran_grade='BSH',reading_method='Montessori',reading_volume='1',reading_page='13',reading_grade='BSH',sick='0',permission='0',absent='0',weight='15,7',height='103',head='47',growth_note='Keterangan contoh.',general_note='Catatan contoh.',recommendations='Saran pertama.\nSaran kedua.')
        return d
    def stored(self,semester='1'):
        with closing(sqlite3.connect(self.path)) as c:
            row=c.execute('select data,revision from report_drafts where student_id=? and semester=?',(self.sid,semester)).fetchone()
            return (json.loads(row[0]),row[1]) if row else (None,0)
    def test_form_and_indicators(self):
        page=self.client.get(self.url)
        self.assertEqual(page.status_code,200)
        self.assertEqual(len(GRADE_FIELDS),45); self.assertEqual(len(NARRATIVE_LABELS),10)
        for k in GRADE_FIELDS: self.assertIn(('name="'+k+'"').encode(),page.data)
        self.assertIn(b'Belum diisi',self.client.get('/reports').data)
    def test_draft_and_resume(self):
        r=self.save(grade_surah_0='BD',sick='0',weight='15,7')
        self.assertTrue(r.json['ok']); self.assertFalse(r.json['ready'])
        d,rev=self.stored(); self.assertEqual((d['weight'],d['sick'],d['grade_surah_0'],rev),('15.7','0','BD',1))
        self.assertIn(b'15.7',self.client.get(self.url).data)
    def test_bad_grade(self):
        self.assertEqual(self.save(grade_religion_0='BD').status_code,409)
        self.assertEqual(self.stored()[1],0)
    def test_invalid_numbers(self):
        for fields in [{'sick':'-1'},{'weight':'nan'},{'head':'0'}]:
            self.assertEqual(self.save(**fields).status_code,409)
    def test_stale_write(self):
        self.assertEqual(self.save(grade_religion_0='BSH').status_code,200)
        self.assertEqual(self.save(grade_religion_0='BB').status_code,409)
        self.assertEqual(self.stored()[0]['grade_religion_0'],'BSH')
        self.assertEqual(self.save(1,grade_religion_0='BSB').json['revision'],2)
    def test_semester_isolation(self):
        self.save(sick='3')
        self.client.post('/settings',data={'csrf':self.csrf,**self.cfg,'semester':'2'})
        self.assertEqual(self.save(1,sick='9').status_code,409)
        self.assertEqual(self.save(0,semester='2',sick='0').status_code,200)
        self.assertEqual(self.stored('1')[0]['sick'],'3')
        self.assertEqual(self.stored('2')[0]['sick'],'0')
    def test_complete_engine_contract(self):
        r=self.save(**self.complete()); self.assertTrue(r.json['ready'])
        data,_=self.stored()
        result=payload(self.student,self.cfg,data)
        self.assertEqual(result['fields']['weight'],15.7)
        self.assertEqual(result['fields']['sick'],0)
        self.assertEqual(len(result['recommendations']),2)
        p=generate(ROOT/'report_templates/master_template.docx',result,Path(self.tmp.name)/'output.docx')
        self.assertTrue(p.is_file())
    def test_missing_biodata_blocks_ready(self):
        self.client.post('/students/'+self.sid+'/edit',data={'csrf':self.csrf,**self.student,'address':''})
        self.assertFalse(self.save(**self.complete()).json['ready'])
    def test_manual_save(self):
        r=self.client.post(self.url,data={'csrf':self.csrf,'year':'2026/2027','semester':'1','revision':'0','sick':'0'})
        self.assertEqual(r.status_code,302); self.assertEqual(self.stored()[0]['sick'],'0')
    def test_archived_blocked(self):
        self.client.post('/students/'+self.sid+'/archive',data={'csrf':self.csrf})
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertEqual(self.save(sick='0').status_code,404)
