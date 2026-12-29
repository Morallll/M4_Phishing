import json,threading,unittest,tempfile
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from app import local_server,create_app
from bridge import prepare,DB,Store
from importlib.util import find_spec

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DB
        if not DB.is_file():
            # Exercise the same path on isolated samples if the bundled dataset is absent.
            tmp = tempfile.TemporaryDirectory()
            cls.addClassCleanup(tmp.cleanup)
            cls.db = Path(tmp.name) / "test.sqlite3"
            store = Store(cls.db)
            for i in range(40):
                store.add(dict(ma=f"E{i}", loai="email", nguoi_gan="test",
                               ma_khuon_mau=f"G{i}", tieu_de=f"Mẫu thử {i}",
                               noi_dung=f"Nội dung thử nghiệm số {i}",
                               nhan="thuong" if i % 2 else "lua_dao"))
            store.add(dict(ma="U1", loai="url", url="https://example.org",
                           nhan="thuong", nguoi_gan="test"))
        cls.service,cls.runs=prepare(cls.db,runs=2)
        cls.server=local_server(cls.service,0)
        cls.root='http://127.0.0.1:'+str(cls.server.server_port)
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self,data):
        q=Request(self.root+'/api/check',json.dumps(data).encode(),{'Content-Type':'application/json'})
        try:
            res=urlopen(q,timeout=5)
        except HTTPError as e:res=e
        with res:return res.status,json.load(res)

    def test_replay(self):
        self.assertEqual(self.runs[0],self.runs[1])
        self.assertFalse(set(self.service.report['train_groups']) & set(self.service.report['test_groups']))

    def test_pages(self):
        for path in ['/','/static/css/style.css','/static/js/script.js','/api/info']:
            with urlopen(self.root+path,timeout=5) as r:
                self.assertEqual(r.status,200)
                self.assertTrue(r.read())

    def test_both_channels(self):
        n=Store(self.db).count()
        for q in [{'title':'Thông báo','content':'Lịch học chiều nay'}, {'url':'https://example.org'}]:
            code,d=self.post(q)
            self.assertEqual(code,200)
            self.assertIn(d['prediction'],['thuong','lua_dao'])
            self.assertLessEqual(len(d['indicators']),3)
        self.assertEqual(n,Store(self.db).count())

    def test_email_explanations(self):
        if self.db != DB:
            self.skipTest("Kiểm tra hai nhãn cần kho mẫu tích hợp.")
        for title, content, expected in [
            ("Thông báo hội thảo", "Mời các bạn tham dự hội thảo lúc 8 giờ sáng thứ Sáu tại phòng A101.", "thuong"),
            ("Khẩn cấp xác minh tài khoản", "Tài khoản của bạn sẽ bị khóa trong 24 giờ. Vui lòng đăng nhập ngay tại http://xac-minh.example để xác minh tài khoản.", "lua_dao"),
        ]:
            code, data = self.post(dict(title=title, content=content))
            self.assertEqual(code, 200)
            self.assertEqual(data['prediction'], expected)
            self.assertTrue(1 <= len(data['indicators']) <= 3)
            if expected == "thuong":
                self.assertIn("góp phần", data["indicators"][0])
            else:
                self.assertEqual(len(data["indicators"]), 3)

    def test_otp_block(self):
        for text in ['Mã OTP của bạn là 123456','OPT: 123456','123456 là mã OTP của bạn','OTP: 123 456']:
            for q in [dict(title='Tin',content=text),dict(title=text,content='Tin')]:
                status,d=self.post(q)
                self.assertEqual(status,400)
                self.assertIn('OTP_VALUE',d['violations'])
                self.assertIn('OTP',d['message'])
                self.assertNotIn('prediction',d)
                self.assertNotIn('123456',str(d))
        self.assertEqual(self.post(dict(title='Tin',content='Mã đơn hàng 123456'))[0],200)

    def test_invalid(self):
        for q in [{},{'title':'a','content':'OTP của bạn là 000000'},{'url':'not a domain'},{'url':'ftp://example.org'},{'url':'https://user@example.org'}]:
            self.assertEqual(self.post(q)[0],400)
        self.assertEqual(self.post({'title':'a','content':'b'*20000})[0],413)

    @unittest.skipUnless(find_spec('flask'),'Flask chưa cài trong môi trường này')
    def test_flask(self):
        c=create_app(self.service).test_client()
        self.assertEqual(c.get('/').status_code,200)
        for q in [{'url':'https://example.org'},{'title':'Tin','content':'Lịch học'}]:
            self.assertEqual(c.post('/api/check',json=q).get_json(),self.post(q)[1])
