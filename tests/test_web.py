import io, tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
from app import create_app
from openpyxl import Workbook

class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.db'
        self.app=create_app(self.path); self.client=self.app.test_client()
        self.client.get('/')
        with self.client.session_transaction() as s: self.csrf=s['csrf']
    def post(self,url,**data):
        return self.client.post(url,data={'csrf':self.csrf,**data})
    def count(self):
        with closing(sqlite3.connect(self.path)) as c: return c.execute('select count(*) from students').fetchone()[0]
    def test_pages(self):
        for url in ['/','/students','/students/new','/settings','/students/import','/reports','/generate','/students/template.xlsx','/static/css/bootstrap.min.css']:
            with self.subTest(url=url):
                with self.client.get(url) as response: self.assertEqual(response.status_code,200)
    def test_csrf(self):
        self.assertEqual(self.client.post('/students/new',data={}).status_code,400)
    def test_nonlocal(self):
        self.assertEqual(self.client.get('/',environ_overrides={'REMOTE_ADDR':'192.168.0.2'}).status_code,403)
    def test_untrusted_host(self):
        self.assertEqual(self.client.get('/',headers={'Host':'example.com'}).status_code,400)
    def test_create_edit_archive_restore(self):
        self.assertEqual(self.post('/students/new',full_name='Ahmad Demo',nickname='Ahmad',nis='0001').status_code,302)
        with closing(sqlite3.connect(self.path)) as c: sid=c.execute('select id from students').fetchone()[0]
        self.assertEqual(self.post('/students/'+sid+'/edit',full_name='Ahmad Revisi',nickname='Ahmad',nis='0001').status_code,302)
        self.assertIn(b'Ahmad Revisi',self.client.get('/students?q=Revisi').data)
        self.post('/students/'+sid+'/archive'); self.assertNotIn(b'Ahmad Revisi',self.client.get('/students').data)
        self.assertIn(b'Ahmad Revisi',self.client.get('/students?archived=1').data)
        self.post('/students/'+sid+'/archive'); self.assertIn(b'Ahmad Revisi',self.client.get('/students').data)
        self.assertEqual(self.count(),1)
    def test_duplicate(self):
        for _ in range(2): self.post('/students/new',full_name='Demo',nickname='D',nis='001')
        self.assertEqual(self.count(),1)
    def test_bad_date(self):
        r=self.post('/students/new',full_name='Demo',nickname='D',nis='001',birth_date='2999-01-01')
        self.assertEqual(r.status_code,200); self.assertEqual(self.count(),0)
    def test_settings(self):
        data={'school':'TK Contoh','school_address':'Alamat','principal':'Kepala Contoh','teacher':'Guru Contoh','classroom':'TK B','year':'2026/2027','semester':'2','city':'Bandung','issue_date':'2027-06-20'}
        self.assertEqual(self.post('/settings',**data).status_code,302)
        self.assertIn(b'Guru Contoh',self.client.get('/').data)
    def import_file(self,action,rows):
        w=Workbook(); s=w.active
        for row in rows: s.append(row)
        f=io.BytesIO(); w.save(f); f.seek(0)
        return self.client.post('/students/import',data={'csrf':self.csrf,'action':action,'file':(f,'demo.xlsx')})
    def test_import_preview_and_commit(self):
        rows=[['full_name','nickname','nis'],['Demo','D','0001']]
        self.assertIn(b'1 baris valid',self.import_file('preview',rows).data); self.assertEqual(self.count(),0)
        self.assertEqual(self.import_file('commit',rows).status_code,302); self.assertEqual(self.count(),1)
        self.assertIn(b'0001',self.client.get('/students').data)
    def test_import_atomic(self):
        rows=[['full_name','nickname','nis'],['Demo','D','0001'],['Demo 2','E','0001']]
        self.assertIn(b'duplikat',self.import_file('commit',rows).data); self.assertEqual(self.count(),0)
    def test_csv(self):
        r=self.client.post('/students/import',data={'csrf':self.csrf,'action':'commit','file':(io.BytesIO(b'full_name,nickname,nis\nDemo,D,0002\n'),'demo.csv')})
        self.assertEqual(r.status_code,302); self.assertEqual(self.count(),1)
if __name__=='__main__': unittest.main()
