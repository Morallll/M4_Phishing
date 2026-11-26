import csv,hashlib,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from storage import Store

class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name);self.db=self.folder/'cli.sqlite3'
    def run_cli(self,*args,stdin=None):
        return subprocess.run([sys.executable,str(ROOT/'main.py'),'--db',str(self.db),*args],input=stdin,capture_output=True,text=True,encoding='utf-8',cwd=self.folder,timeout=15)
    def email(self,identity='E-CLI',body='Thông báo giả lập.',label='thuong'):
        return self.run_cli('add-email','--id',identity,'--subject','Hội thảo','--body',body,'--label',label,'--annotator','test_cli','--source','gia_lap','--template','H01')
    def test_init_and_read_across_processes(self):
        r=self.run_cli('init');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['count'],0)
        r=self.email();self.assertEqual(r.returncode,0,r.stderr)
        r=self.run_cli('show','E-CLI');self.assertEqual(r.returncode,0,r.stderr);row=json.loads(r.stdout)['sample'];self.assertEqual(row['nhan'],'thuong');self.assertEqual(row['nguoi_gan'],'test_cli');self.assertEqual(row['noi_dung'],'Thông báo giả lập.')
    def test_add_url_and_pagination(self):
        self.assertEqual(self.email().returncode,0)
        r=self.run_cli('add-url','--id','U-CLI','--url','https://example.org','--label','thuong','--annotator','test_cli','--group','UG-example');self.assertEqual(r.returncode,0,r.stderr)
        r=self.run_cli('list','--limit','1','--offset','1');data=json.loads(r.stdout);self.assertEqual(data['total'],2);self.assertEqual(len(data['samples']),1)
    def test_sensitive_not_stored_and_not_echoed(self):
        r=self.email(body='password: FakeSecretOnly');self.assertEqual(r.returncode,2);self.assertEqual(json.loads(r.stderr)['code'],'SENSITIVE');self.assertNotIn('FakeSecretOnly',r.stdout+r.stderr)
        self.assertEqual(Store(self.db).count(),0)
    def test_csv_batch_failure_is_atomic(self):
        path=self.folder/'batch.csv';path.write_text('ma,url,nhan,nguoi_gan\nU1,https://example.com,thuong,test\nU2,https://example.org/?password=FakeOnly,thuong,test',encoding='utf8')
        r=self.run_cli('import-csv',str(path));self.assertEqual(r.returncode,2,r.stderr);self.assertEqual(json.loads(r.stderr)['inserted'],0);self.assertNotIn('FakeOnly',r.stdout+r.stderr);self.assertEqual(Store(self.db).count(),0)
    def test_body_file_and_interactive_entry(self):
        body=self.folder/'email.txt';body.write_text('Dòng một\nDòng hai, có dấu phẩy.',encoding='utf-8')
        r=self.run_cli('add-email','--id','E-FILE','--subject','Thư giả lập','--body-file',str(body),'--label','thuong','--annotator','test');self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(Store(self.db).get('E-FILE')['noi_dung'],body.read_bytes().decode('utf8'))
        r=self.run_cli('add-email','--id','E-INPUT',stdin='thuong\ntest\nTiêu đề giả lập\nNội dung dòng 1\nNội dung dòng 2\n.\n');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(Store(self.db).get('E-INPUT')['noi_dung'],'Nội dung dòng 1\nNội dung dòng 2')
    def test_unknown_label_persists_but_is_excluded_from_snapshot(self):
        self.assertEqual(self.email(identity='E-UNCERTAIN',label='khong_chac').returncode,0)
        self.assertEqual(self.email().returncode,0)
        target=self.folder/'v1';r=self.run_cli('snapshot','--directory',str(target),'--version','dev-1.0');self.assertEqual(r.returncode,0,r.stderr)
        m=json.loads((target/'manifest.json').read_text(encoding='utf8'));self.assertEqual(m['excluded_ids'],['E-UNCERTAIN']);self.assertEqual(m['channels']['email']['ids'],['E-CLI'])
        for name,info in m['files'].items():self.assertEqual(hashlib.sha256((target/name).read_bytes()).hexdigest(),info['sha256'])
        rows=list(csv.DictReader(io.StringIO((target/'email_snapshot.csv').read_text(encoding='utf-8-sig'))));self.assertEqual(len(rows),1);self.assertEqual(rows[0]['nguoi_gan'],'test_cli')
    def test_snapshot_does_not_overwrite(self):
        self.email();target=self.folder/'v1';target.mkdir();sentinel=target/'keep.txt';sentinel.write_text('unchanged')
        r=self.run_cli('snapshot','--directory',str(target),'--version','1');self.assertEqual(r.returncode,2);self.assertEqual(sentinel.read_text(),'unchanged');self.assertEqual(list(target.iterdir()),[sentinel])
    def test_malformed_encoding_and_header_dont_save(self):
        path=self.folder/'bad.csv';path.write_bytes(b'bad\xff')
        r=self.run_cli('import-csv',str(path));self.assertEqual(r.returncode,2);self.assertFalse(self.db.exists());self.assertEqual(json.loads(r.stderr)['code'],'ENCODING')
        path.write_text('Column1,Column2,Column3,Column4\nma,noi_dung,ky_vong,ghi_chu',encoding='utf8')
        r=self.run_cli('import-csv',str(path));self.assertEqual(r.returncode,2);self.assertEqual(Store(self.db).count(),0)
    def test_list_limit_and_missing_id(self):
        r=self.run_cli('list','--limit','0');self.assertEqual(r.returncode,2);self.assertEqual(json.loads(r.stderr)['code'],'PAGE')
        r=self.run_cli('show','MISSING');self.assertEqual(r.returncode,2);self.assertEqual(json.loads(r.stderr)['code'],'NOT_FOUND')
    def test_corrupted_database_has_friendly_error(self):
        self.db.write_bytes(b'not a database')
        r=self.run_cli('init');self.assertEqual(r.returncode,2);self.assertNotIn('Traceback',r.stderr)
    def test_no_command_help_does_not_create_database(self):
        r=self.run_cli();self.assertEqual(r.returncode,0);self.assertFalse(self.db.exists())
    def test_snapshot_exports_all_records_without_list_limit(self):
        # Export must not silently truncate at the display page size.
        store=Store(self.db)
        for i in range(51):store.add(dict(ma='E-'+str(i),loai='email',noi_dung='Nội dung giả lập.',nhan='thuong',nguoi_gan='test'))
        r=self.run_cli('snapshot','--directory',str(self.folder/'full'),'--version','1');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['exported'],51)
    def test_reserved_rules_filename_is_case_insensitive(self):
        self.email();rules=self.folder/'EMAIL_SNAPSHOT.CSV';rules.write_bytes((ROOT/'docs/QUY_UOC_NHAN.md').read_bytes())
        out=self.folder/'conflict';r=self.run_cli('snapshot','--directory',str(out),'--version','1','--rules',str(rules));self.assertEqual(r.returncode,2);self.assertFalse(out.exists());self.assertEqual(json.loads(r.stderr)['code'],'RULES_NAME')
if __name__=='__main__':unittest.main()
