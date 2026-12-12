import json, shutil, sqlite3, tempfile, unittest, zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from app import create_app
from backup_restore import backup,inspect,restore,CORE,RUNS,CACHE,sha
ROOT=Path(__file__).resolve().parents[1]
class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for name in CORE[1:]:
            target=self.root/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(ROOT/name,target)
        self.app=create_app(self.root/CORE[0]); client=self.app.test_client(); client.get('/')
        with client.session_transaction() as s: csrf=s['csrf']
        client.post('/students/new',data={'csrf':csrf,'full_name':'Siswa Fiktif Backup','nickname':'Fiktif','nis':'00001'})
        with closing(sqlite3.connect(self.root/CORE[0])) as c:
            sid=c.execute('SELECT id FROM students').fetchone()[0]
            c.execute('INSERT INTO report_drafts VALUES (?,?,?,?,?,?)',(sid,'2026/2027','1',json.dumps({'sick':'0'}),1,'2026-12-12T16:00:00')); c.commit()
        self.run=self.root/RUNS/('a'*32); self.run.mkdir(parents=True); (self.run/'manifest.json').write_text('{}')
        (self.root/CACHE).mkdir(parents=True); (self.root/CACHE/'disposable').write_text('cache')
    def change(self):
        with closing(sqlite3.connect(self.root/CORE[0])) as c:
            c.execute("UPDATE students SET full_name='Changed'"); c.commit()
    def name(self):
        with closing(sqlite3.connect(self.root/CORE[0])) as c: return c.execute('SELECT full_name FROM students').fetchone()[0]
    def test_backup_and_restore_roundtrip(self):
        archive=backup(self.root); self.assertEqual(inspect(self.root,archive),{'students':1,'drafts':1})
        with zipfile.ZipFile(archive) as z:
            self.assertTrue(all(x in z.namelist() for x in CORE)); self.assertNotIn(CACHE+'/disposable',z.namelist()); self.assertIsNone(z.testzip())
        self.change(); (self.run/'manifest.json').write_text('changed')
        safety,counts=restore(self.root,archive)
        self.assertEqual(counts,{'students':1,'drafts':1}); self.assertEqual(self.name(),'Siswa Fiktif Backup')
        self.assertEqual((self.run/'manifest.json').read_text(),'{}'); self.assertFalse((self.root/CACHE).exists())
        self.assertTrue(safety.is_file())
        restore(self.root,safety); self.assertEqual(self.name(),'Changed')
    def test_corruption_rejected_without_modification(self):
        archive=backup(self.root); bad=self.root/'bad.zip'
        with zipfile.ZipFile(archive) as src,zipfile.ZipFile(bad,'w') as out:
            for name in src.namelist(): out.writestr(name,b'bad' if name==CORE[1] else src.read(name))
        self.change()
        with self.assertRaises(ValueError): restore(self.root,bad)
        self.assertEqual(self.name(),'Changed')
    def test_traversal_rejected(self):
        archive=backup(self.root); bad=self.root/'bad.zip'
        with zipfile.ZipFile(archive) as src,zipfile.ZipFile(bad,'w') as out:
            for name in src.namelist(): out.writestr(name,src.read(name))
            out.writestr('../outside.txt','bad')
        with self.assertRaises(ValueError): inspect(self.root,bad)
        self.assertFalse((self.root.parent/'outside.txt').exists())
    def test_refuse_overwrite(self):
        a=backup(self.root)
        with self.assertRaises(ValueError): backup(self.root,a)
    def test_rollback_if_install_fails(self):
        a=backup(self.root); self.change()
        original=Path.rename
        def fail(p,target):
            if 'new' in p.parts and p.name=='defaults.json': raise OSError('simulated')
            return original(p,target)
        with patch.object(Path,'rename',fail):
            with self.assertRaises(OSError): restore(self.root,a)
        self.assertEqual(self.name(),'Changed'); self.assertTrue((self.root/CORE[2]).is_file())
    def test_backup_page(self):
        client=self.app.test_client()
        self.assertIn(b'Backup_Data.bat',client.get('/backup').data)
