"""FR-01/FR-02: validated, atomic SQLite writes. Standard library only."""
from __future__ import annotations
import csv,io,re,sqlite3,unicodedata,uuid
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path

POLICY_VERSION='1.0'
class InputError(ValueError):
    def __init__(self,code,message,violations=None,row_errors=None):
        super().__init__(message);self.code=code;self.message=message
        self.violations=violations or [];self.row_errors=row_errors or []
    def payload(self):
        return dict(ok=False,code=self.code,message=self.message,violations=self.violations,row_errors=self.row_errors,inserted=0)

def sensitive_codes(text,otp_enabled=True):
    # Fold accents only for recognizing keywords; original safe input is preserved on successful write.
    t=unicodedata.normalize('NFKC',text)
    t=''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in t)
    t=''.join(c for c in t if unicodedata.category(c)!='Cf')
    t=''.join(c for c in unicodedata.normalize('NFD',t) if unicodedata.category(c)!='Mn').lower()
    codes=[]
    if re.search(r'\d{12,}',t):codes.append('ID_NUMBER')
    # Require assignment context: keyword alone and cautionary prose are not secrets.
    if re.search(r'\b(?:mat\s*khau|password|passwd|pwd)\b(?:\s+(?:cua\s+(?:toi|ban)|moi|hien\s*tai))?\s*(?::|=|\bla\b|\bis\b)\s*[\"\x27]?[^\s\"\x27,;<>]+',t):codes.append('PASSWORD_VALUE')
    # FR-02 / S04: đúng sáu số và có ngữ cảnh OTP, kể cả lỗi gõ OPT.
    keyword = r'\b(?:otp|opt|ma\s*(?:xac\s*thuc|xac\s*nhan))\b'
    digits = r'(?<!\d)\d{3}[ \t-]?\d{3}(?!\d)'
    otp_pattern = (
        keyword + r'(?:\s+cua\s+ban)?(?:\s+(?:la|is))?\s*[:=\-]?\s*' + digits
        + '|' + digits + r'\s+(?:la|is)\s+(?:(?:ma|your)\s+)?' + keyword
    )
    if otp_enabled and re.search(otp_pattern, t):
        codes.append('OTP_VALUE')
    return codes

FIELDS=['ma','loai','tieu_de','noi_dung','url','nhan','nguoi_gan','nguon','ma_khuon_mau','ma_nhom','ngay_gan']
SCHEMA='''CREATE TABLE IF NOT EXISTS samples (
 ma TEXT PRIMARY KEY, loai TEXT NOT NULL CHECK(loai IN ('email','url')),
 tieu_de TEXT NOT NULL DEFAULT '', noi_dung TEXT NOT NULL DEFAULT '',url TEXT NOT NULL DEFAULT '',
 nhan TEXT NOT NULL CHECK(nhan IN ('lua_dao','thuong','khong_chac')),
 nguoi_gan TEXT NOT NULL CHECK(length(trim(nguoi_gan))>0),nguon TEXT NOT NULL DEFAULT '',
 ma_khuon_mau TEXT NOT NULL DEFAULT '',ma_nhom TEXT NOT NULL DEFAULT '',ngay_gan TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL, filter_policy_version TEXT NOT NULL,
 CHECK((loai='email' AND length(trim(noi_dung))>0 AND url='') OR (loai='url' AND length(trim(url))>0 AND noi_dung='' AND tieu_de=''))
);'''

class Store:
    def __init__(self,path,otp_enabled=True):
        self.path=Path(path);self.otp_enabled=otp_enabled
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:c.executescript(SCHEMA)
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=10);c.row_factory=sqlite3.Row
        try:
            with c:yield c
        finally:c.close()
    def count(self):
        with self.connect() as c:return c.execute('SELECT COUNT(*) FROM samples').fetchone()[0]
    def list(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM samples ORDER BY created_at DESC,ma LIMIT 1000')]
    def list_page(self,limit=50,offset=0):
        if not 1<=limit<=1000 or offset<0:raise InputError('PAGE','Giới hạn phải từ 1 đến 1000, vị trí bắt đầu không âm.')
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM samples ORDER BY created_at,ma LIMIT ? OFFSET ?',(limit,offset))]
    def all_samples(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM samples ORDER BY ma')]
    def get(self,ma):
        with self.connect() as c:r=c.execute('SELECT * FROM samples WHERE ma=?',(ma,)).fetchone();return dict(r) if r else None
    def validate(self,record):
        if not isinstance(record,dict):raise InputError('FORMAT','Mẫu phải là một đối tượng dữ liệu.')
        if any(not isinstance(v,str) for v in record.values()):raise InputError('FORMAT','Các trường mẫu phải có giá trị văn bản.')
        if any(k not in FIELDS for k in record):raise InputError('FIELDS','Mẫu có trường không được hỗ trợ.')
        if any(len(v)>20000 for v in record.values()):raise InputError('TOO_LONG','Một trường vượt quá 20.000 ký tự.')
        if any('\ufffd' in v or '\x00' in v for v in record.values()):raise InputError('ENCODING','Nội dung có ký tự lỗi. Hãy dùng bản UTF-8 đã xác minh.')
        codes=sensitive_codes('\n'.join(record.values()),self.otp_enabled)
        if codes:raise InputError('SENSITIVE','Từ chối lưu: mẫu chứa dãy giống căn cước, giá trị mật khẩu hoặc OTP theo chính sách.',codes)
        r={k:record.get(k,'').strip() for k in FIELDS}
        if r['loai'] not in ('email','url'):raise InputError('TYPE','Loại mẫu phải là email hoặc url.')
        if r['nhan'] not in ('lua_dao','thuong','khong_chac'):raise InputError('LABEL','Nhãn phải là lua_dao, thuong hoặc khong_chac.')
        if not r['nguoi_gan']:raise InputError('ANNOTATOR','Vui lòng nhập người gán nhãn.')
        if r['loai']=='email':
            if not r['noi_dung']:raise InputError('CONTENT','Email cần có nội dung.')
            if r['url']:raise InputError('CONTENT','Liên kết của email đặt trong nội dung; trường URL riêng dành cho mẫu URL.')
        else:
            if not r['url'] or re.search(r'\s',r['url']):raise InputError('CONTENT','URL không được trống hoặc chứa khoảng trắng.')
            if r['noi_dung'] or r['tieu_de']:raise InputError('CONTENT','Mẫu URL không dùng trường tiêu đề và nội dung email.')
            # Structural validation only; never request the target.
            from urllib.parse import urlsplit
            value=r['url'] if '://' in r['url'] else 'https://'+r['url']
            try:
                u=urlsplit(value)
                if u.scheme not in ('http','https') or not u.hostname or u.username is not None or u.password is not None:raise ValueError()
                _=u.port
            except ValueError:raise InputError('URL','URL chưa đúng định dạng hoặc chứa thông tin đăng nhập.')
        if r['ngay_gan']:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',r['ngay_gan']):raise InputError('DATE','Ngày gán cần đúng định dạng YYYY-MM-DD.')
            try:datetime.strptime(r['ngay_gan'],'%Y-%m-%d')
            except ValueError:raise InputError('DATE','Ngày gán cần đúng định dạng YYYY-MM-DD và là ngày hợp lệ.')
        if not r['ma']:r['ma']=('E-' if r['loai']=='email' else 'U-')+uuid.uuid4().hex[:12]
        if len(r['ma'])>100 or len(r['nguoi_gan'])>200:raise InputError('TOO_LONG','Mã mẫu hoặc tên người gán quá dài.')
        r['created_at']=datetime.now(timezone.utc).isoformat();r['filter_policy_version']=POLICY_VERSION
        return r
    def _insert(self,c,r):
        cols=FIELDS+['created_at','filter_policy_version']
        c.execute('INSERT INTO samples ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',[r[k] for k in cols])
    def add(self,record):
        r=self.validate(record)
        try:
            with self.connect() as c:self._insert(c,r)
        except sqlite3.IntegrityError:raise InputError('DUPLICATE','Mã mẫu đã có hoặc dữ liệu không thỏa ràng buộc. Không ghi mẫu mới.')
        return r
    def import_csv(self,text):
        if not isinstance(text,str) or len(text.encode('utf-8'))>2*1024*1024:raise InputError('SIZE','CSV cần là văn bản UTF-8, tối đa 2 MB.')
        try:
            reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff'),newline=''),strict=True)
            headers=reader.fieldnames or []
            if not headers or len(headers)!=len(set(headers)):raise InputError('HEADER','CSV thiếu tiêu đề hoặc lặp tên cột.')
            required={'nhan','nguoi_gan'}
            if not required.issubset(headers) or not ({'noi_dung','url'}&set(headers)):raise InputError('HEADER','CSV cần nhan, nguoi_gan và noi_dung hoặc url. Dòng tiêu đề phải là dòng đầu.')
            if set(headers)-set(FIELDS):raise InputError('HEADER','CSV có tên cột không được hỗ trợ.')
            rows=[];errors=[];seen=set()
            for index,row in enumerate(reader,2):
                if index>1001:raise InputError('SIZE','Mỗi lô tối đa 1.000 mẫu.')
                try:
                    if None in row or any(v is None for v in row.values()):raise InputError('ROW','Số cột không khớp tiêu đề.')
                    if 'loai' not in row:row['loai']='email' if 'noi_dung' in headers and 'url' not in headers else 'url' if 'url' in headers and 'noi_dung' not in headers else ''
                    r=self.validate(row)
                    if r['ma'] in seen:raise InputError('DUPLICATE','Mã mẫu lặp trong cùng lô.')
                    seen.add(r['ma']);rows.append(r)
                except InputError as e:errors.append(dict(row=index,code=e.code,message=e.message))
        except csv.Error:raise InputError('CSV','CSV sai dấu ngoặc kép hoặc định dạng dòng.')
        if errors:raise InputError('BATCH_REJECTED','Từ chối toàn lô; không có dòng nào được lưu.',row_errors=errors)
        if not rows:raise InputError('EMPTY','CSV không có dòng dữ liệu.')
        try:
            with self.connect() as c:
                for r in rows:self._insert(c,r)
        except sqlite3.IntegrityError:raise InputError('DUPLICATE','Có mã mẫu đã tồn tại; đã hủy toàn bộ lô.')
        return len(rows)
