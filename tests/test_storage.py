import csv,io,json,sqlite3,tempfile,unittest
from pathlib import Path
from storage import Store,InputError,sensitive_codes

def sample(**kw):
    r=dict(ma='DEMO-01',loai='email',tieu_de='Lịch hội thảo giả lập',noi_dung='Hội thảo ngày 20/12 tại phòng A101.',nhan='thuong',nguoi_gan='kiem_thu_tu_dong',nguon='du_lieu_gia_lap');r.update(kw);return r
def csvtext(rows):
    f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);return f.getvalue()

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'test.sqlite3';self.store=Store(self.path)
    def tearDown(self):self.tmp.cleanup()
    def test_email_persists_exact_fields(self):
        r=sample(noi_dung='Dòng một\nDòng hai, có dấu phẩy.');self.store.add(r)
        actual=Store(self.path).get(r['ma'])
        for k,v in r.items():self.assertEqual(actual[k],v)
    def test_url_persists(self):
        r=dict(ma='U-DEMO',loai='url',url='https://example.org/demo',nhan='thuong',nguoi_gan='kiem_thu_tu_dong');self.store.add(r);self.assertEqual(Store(self.path).get('U-DEMO')['url'],r['url'])
    def test_duplicate_does_not_replace(self):
        self.store.add(sample())
        with self.assertRaises(InputError):self.store.add(sample(noi_dung='Nội dung thay đổi.'))
        self.assertEqual(self.store.get('DEMO-01')['noi_dung'],sample()['noi_dung']);self.assertEqual(self.store.count(),1)
    def test_required_fields_and_unknown_label(self):
        for update in [dict(nguoi_gan=''),dict(nhan='unknown'),dict(loai='sms'),dict(noi_dung='')]:
            with self.subTest(update=update),self.assertRaises(InputError):self.store.add(sample(**update))
        self.assertEqual(self.store.count(),0)
    def test_sensitive_single_and_csv_no_storage(self):
        # All strings in these cases are synthetic; not real credentials or personal identifiers.
        cases={'S01':'Mã giả dùng thử: 999123456789.','S02':'mật khẩu: DemoOnly!42','S03':'password = FakeOnly!42','S04':'OTP: 654321'}
        self.store.add(sample(ma='KEEP'))
        for case,content in cases.items():
            with self.subTest(case=case):
                before=self.store.count()
                with self.assertRaises(InputError) as e:self.store.add(sample(ma=case,noi_dung=content))
                self.assertEqual(e.exception.code,'SENSITIVE');self.assertEqual(self.store.count(),before);self.assertIsNone(self.store.get(case))
                # A valid first row must also be absent after an invalid second row.
                with self.assertRaises(InputError):self.store.import_csv(csvtext([sample(ma='VALID-'+case),sample(ma=case,noi_dung=content)]))
                self.assertEqual(self.store.count(),before);self.assertIsNone(self.store.get('VALID-'+case));self.assertIsNone(self.store.get(case))
                # Error response exposes no rejected payload.
                self.assertNotIn(content,json.dumps(e.exception.payload(),ensure_ascii=False))
    def test_non_sensitive_s05_s06_h05(self):
        for case,content in {'S05':'Hội thảo ngày 20/12 tại phòng A101.','S06':'Tổng đài mô phỏng 19001234.','H05':'Không bao giờ cung cấp mật khẩu hoặc OTP qua email.'}.items():self.store.add(sample(ma=case,noi_dung=content))
        self.assertEqual(self.store.count(),3)
    def test_filter_also_checks_title_and_metadata(self):
        for update in [dict(tieu_de='password: FakeOnly!42'),dict(nguon='mật khẩu=FakeOnly!42'),dict(nguoi_gan='999123456789')]:
            with self.assertRaises(InputError):self.store.add(sample(**update))
        self.assertEqual(self.store.count(),0)
    def test_unicode_equivalent_secrets_blocked(self):
        self.assertIn('ID_NUMBER',sensitive_codes('９９９１２３４５６７８９'))
        self.assertIn('PASSWORD_VALUE',sensitive_codes('mật\u200b khẩu: FakeOnly!42'))
    def test_csv_success_preserves_multiline(self):
        rows=[sample(ma='E-A',noi_dung='Một dòng\nDòng hai, dấu phẩy.'),sample(ma='E-B')]
        self.assertEqual(self.store.import_csv(csvtext(rows)),2);self.assertEqual(self.store.get('E-A')['noi_dung'],rows[0]['noi_dung'])
    def test_database_conflict_rolls_back_batch(self):
        self.store.add(sample())
        with self.assertRaises(InputError):self.store.import_csv(csvtext([sample(ma='NEW'),sample()]))
        self.assertEqual(self.store.count(),1);self.assertIsNone(self.store.get('NEW'))
    def test_reject_extra_header_without_writes(self):
        with self.assertRaises(InputError):self.store.import_csv('Column1,Column2,Column3,Column4\nma,noi_dung,ky_vong,ghi_chu\n')
        self.assertEqual(self.store.count(),0)
    def test_csv_shape_and_size(self):
        for value in ['nhan,nguoi_gan,url\nthuong,test,https://example.com,extra','url,url,nhan,nguoi_gan\nx,x,thuong,test','url,nhan,nguoi_gan\n"unclosed',None]:
            with self.subTest(value=value),self.assertRaises(InputError):self.store.import_csv(value)
        self.assertEqual(self.store.count(),0)
    def test_sample_url_csv_type_inference(self):
        self.assertEqual(self.store.import_csv('ma,url,nhan,nguoi_gan,ma_nhom\nU1,https://example.com,thuong,test,UG-example'),1)
        self.assertEqual(self.store.get('U1')['loai'],'url')
    def test_sql_injection_is_text(self):
        self.store.add(sample(nguoi_gan="x'); DROP TABLE samples; --"));self.assertEqual(self.store.count(),1)
    def test_unknown_label_is_recorded_but_not_negative(self):
        self.store.add(sample(nhan='khong_chac'));self.assertEqual(self.store.get('DEMO-01')['nhan'],'khong_chac')
    def test_otp_policy_is_explicit(self):
        self.assertIn('OTP_VALUE',sensitive_codes('OTP 654321'))
        self.assertNotIn('OTP_VALUE',sensitive_codes('OTP 654321',False))
    def test_encoding_error_does_not_write(self):
        with self.assertRaises(InputError):self.store.add(sample(noi_dung='Mật kh\ufffdu: ExampleOnly'))
        self.assertEqual(self.store.count(),0)
    def test_short_or_possessive_password_values_blocked(self):
        for text in ['password: a','mật khẩu: ab','mật khẩu của tôi là FakeOnly!42']:
            with self.subTest(text=text),self.assertRaises(InputError):self.store.add(sample(noi_dung=text))
        self.assertEqual(self.store.count(),0)
    def test_date_format_is_strict(self):
        with self.assertRaises(InputError):self.store.add(sample(ngay_gan='2026-1-2'))
        self.store.add(sample(ngay_gan='2026-01-02'));self.assertEqual(self.store.get('DEMO-01')['ngay_gan'],'2026-01-02')
if __name__=='__main__':unittest.main()
