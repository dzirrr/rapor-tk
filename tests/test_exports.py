import io, json, shutil, sqlite3, tempfile, unittest, zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from pypdf import PdfReader, PdfWriter
from docx import Document
from app import create_app, DEFAULTS
from report_forms import GRADE_FIELDS,NARRATIVE_LABELS

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.db=self.root/'test.db'
        self.app=create_app(self.db); self.app.config['EXPORT_ROOT']=self.root/'exports'; self.client=self.app.test_client()
        self.client.get('/')
        with self.client.session_transaction() as s: self.csrf=s['csrf']
        self.cfg={**DEFAULTS,'teacher':'Guru Contoh','principal':'Kepala Contoh'}
        self.client.post('/settings',data={'csrf':self.csrf,**self.cfg})
        self.a=self.student('Ahmad Uji Ekspor','001')
        self.b=self.student('Maryam Uji Ekspor','002')
    def student(self,name,nis):
        r=self.client.post('/students/new',data={'csrf':self.csrf,'full_name':name,'nickname':name.split()[0],'nis':nis,'gender':'Laki-laki','birth_place':'Bandung','birth_date':'2021-05-10','religion':'Islam','birth_order':'1','siblings':'0','address':'Alamat fiktif'})
        self.assertEqual(r.status_code,302)
        with closing(sqlite3.connect(self.db)) as c: return c.execute('select id from students where nis=?',(nis,)).fetchone()[0]
    def complete(self,sid,revision=0,**override):
        d={k:'BSH' for k in GRADE_FIELDS}
        d.update({'narrative_'+k:'Narasi sintetis untuk pengujian.' for k in NARRATIVE_LABELS})
        d.update(quran_method='Utsmani',quran_volume='1',quran_page='13',quran_grade='BSH',reading_method='Montessori',reading_volume='1',reading_page='13',reading_grade='BSH',sick='0',permission='0',absent='0',weight='15,7',height='103',head='47',growth_note='Keterangan contoh.',general_note='Catatan contoh.',recommendations='Saran pertama.\nSaran kedua.')
        d.update(override)
        r=self.client.post('/reports/'+sid,data={'csrf':self.csrf,'year':'2026/2027','semester':'1','revision':str(revision),**d},headers={'X-Requested-With':'XMLHttpRequest'})
        self.assertTrue(r.json['ready'])
    def post(self,url,**data):
        return self.client.post(url,data={'csrf':self.csrf,'year':'2026/2027','semester':'1',**data})
    def result(self,r):
        self.assertEqual(r.status_code,302)
        self.assertIn('/generate/result/',r.location)
        job=r.location.split('/')[-1]; folder=self.root/'exports/runs'/job
        return job,folder,json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    @staticmethod
    def fake_pdf(doc,out):
        p=Path(out)/'report.pdf'; w=PdfWriter(); w.add_blank_page(width=595,height=842)
        with p.open('wb') as f: w.write(f)
        w.close(); return p
    def test_empty_and_incomplete_blocked(self):
        self.assertIn(b'Rapor belum diisi',self.client.get('/generate').data)
        self.assertEqual(self.post('/generate/export',student_ids=[self.a],format='both').location,'/generate')
        self.assertEqual(self.post('/generate/preview/'+self.a).location,'/generate')
        self.assertFalse((self.root/'exports/runs').exists())
    def test_mixed_selection_and_archived_blocked(self):
        self.complete(self.a)
        self.assertEqual(self.post('/generate/export',student_ids=[self.a,self.b],format='word').location,'/generate')
        self.client.post('/students/'+self.a+'/archive',data={'csrf':self.csrf})
        self.assertEqual(self.post('/generate/preview/'+self.a).status_code,404)
        self.assertEqual(self.post('/generate/export',student_ids=[self.a],format='word').location,'/generate')
    def test_invalid_period_format_and_csrf(self):
        self.complete(self.a)
        self.assertEqual(self.post('/generate/export',student_ids=[self.a],format='exe').location,'/generate')
        self.assertEqual(self.post('/generate/export',student_ids=[self.a],format='word',semester='2').location,'/generate')
        self.assertEqual(self.client.post('/generate/export',data={}).status_code,400)
    def test_word_only_download_and_repeat(self):
        self.complete(self.a)
        with patch('report_exports.convert_pdf',side_effect=AssertionError('PDF should not be called')):
            j,f,m=self.result(self.post('/generate/export',student_ids=[self.a],format='word'))
            j2,f2,m2=self.result(self.post('/generate/export',student_ids=[self.a],format='word'))
        self.assertNotEqual(j,j2); self.assertIsNone(m['zip']); self.assertEqual(len(m['files']),1)
        p=f/m['files'][0]; self.assertTrue(p.is_file())
        self.assertIn('Ahmad Uji Ekspor',' '.join(x.text for x in Document(p).paragraphs))
        self.assertEqual(p.read_bytes(),(f2/m2['files'][0]).read_bytes())
        with self.client.get('/generate/download/'+j+'/'+p.name) as response:
            self.assertEqual(response.status_code,200); self.assertIn('attachment',response.headers['Content-Disposition'])
            self.assertEqual(response.data,p.read_bytes())
    def test_preview_cache_and_invalidation(self):
        self.complete(self.a)
        with patch('report_exports.convert_pdf',side_effect=self.fake_pdf) as convert:
            a=self.post('/generate/preview/'+self.a); b=self.post('/generate/preview/'+self.a)
            self.assertEqual(a.location,b.location); self.assertEqual(convert.call_count,1)
            key=a.location.split('/')[-1]
            self.assertIn(b'Pratinjau PDF',self.client.get(a.location).data)
            with self.client.get('/generate/preview/pdf/'+key) as response:
                self.assertEqual(response.status_code,200); self.assertEqual(response.mimetype,'application/pdf')
                self.assertEqual(response.headers['X-Frame-Options'],'SAMEORIGIN')
                self.assertIn('inline',response.headers['Content-Disposition'])
            self.complete(self.a,revision=1,general_note='Catatan baru.')
            c=self.post('/generate/preview/'+self.a)
            self.assertNotEqual(a.location,c.location); self.assertEqual(convert.call_count,2)
    def test_pdf_only_and_zip(self):
        self.complete(self.a)
        with patch('report_exports.convert_pdf',side_effect=self.fake_pdf):
            j,f,m=self.result(self.post('/generate/export',student_ids=[self.a],format='pdf',zip='1'))
        self.assertEqual(len(m['files']),1); self.assertTrue(m['files'][0].endswith('.pdf'))
        with zipfile.ZipFile(f/m['zip']) as z: self.assertEqual(z.namelist(),m['files']); self.assertIsNone(z.testzip())
    def test_partial_failure_batch(self):
        self.complete(self.a); self.complete(self.b)
        def intermittent(doc,out):
            text=' '.join(p.text for p in Document(doc).paragraphs)
            if 'Maryam Uji Ekspor' in text: raise RuntimeError('simulated conversion failure')
            return self.fake_pdf(doc,out)
        with patch('report_exports.convert_pdf',side_effect=intermittent):
            j,f,m=self.result(self.post('/generate/export',student_ids=[self.a,self.b],format='both'))
        self.assertEqual(len(m['success']),1); self.assertEqual(len(m['failures']),1)
        self.assertEqual(len(m['files']),2)
        with zipfile.ZipFile(f/m['zip']) as z: self.assertEqual(set(z.namelist()),set(m['files']))
        self.assertIn(b'hasil berhasil saja',self.client.get('/generate/result/'+j).data)
    def test_all_failed_no_zip(self):
        self.complete(self.a)
        with patch('report_exports.convert_pdf',side_effect=RuntimeError('simulated')):
            j,f,m=self.result(self.post('/generate/export',student_ids=[self.a],format='pdf',zip='1'))
        self.assertFalse(m['success']); self.assertEqual(len(m['failures']),1); self.assertIsNone(m['zip'])
    def test_download_whitelist_and_path(self):
        self.complete(self.a)
        j,f,m=self.result(self.post('/generate/export',student_ids=[self.a],format='word'))
        for url in ['/generate/download/'+j+'/manifest.json','/generate/download/'+j+'/unknown.docx','/generate/result/not-a-job','/generate/preview/pdf/not-a-key']:
            self.assertEqual(self.client.get(url).status_code,404)
    @unittest.skipUnless(Path(r'C:\Program Files\LibreOffice\program\soffice.exe').is_file() or shutil.which('soffice'),'LibreOffice not installed')
    def test_real_pdf_preview_and_batch(self):
        self.complete(self.a); self.complete(self.b)
        a=self.post('/generate/preview/'+self.a); self.assertIn('/generate/preview/view/',a.location)
        key=a.location.split('/')[-1]
        with self.client.get('/generate/preview/pdf/'+key) as response:
            self.assertEqual(response.status_code,200); preview=response.data
        reader=PdfReader(io.BytesIO(preview)); self.assertGreater(len(reader.pages),0)
        self.assertIn('Ahmad Uji Ekspor',' '.join(p.extract_text() or '' for p in reader.pages))
        j,f,m=self.result(self.post('/generate/export',student_ids=[self.a,self.b],format='both'))
        self.assertEqual(len(m['success']),2); self.assertEqual(len(m['files']),4)
        self.assertFalse(m['failures'])
        a_pdf=next(f/x for x in m['success'][0]['files'] if x.endswith('.pdf'))
        b_pdf=next(f/x for x in m['success'][1]['files'] if x.endswith('.pdf'))
        self.assertEqual(a_pdf.read_bytes(),preview)
        with b_pdf.open('rb') as stream:
            pdf=PdfReader(stream); text=' '.join(p.extract_text() or '' for p in pdf.pages)
            self.assertIn('Maryam Uji Ekspor',text); self.assertNotIn('Ahmad Uji Ekspor',text)
        with zipfile.ZipFile(f/m['zip']) as z: self.assertEqual(len(z.namelist()),4); self.assertIsNone(z.testzip())
        print('REAL PDF E2E pages:',[s['pages'] for s in m['success']],'ZIP files:',len(m['files']),flush=True)
