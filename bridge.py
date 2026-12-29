"""Ghép kho SQLite và bộ lọc của Linh với pipeline và luật cảnh báo của Hậu."""
import json
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
import re
import pandas as pd
from main import snapshot
from evaluate import load_rules, load_model, predict_url, url_features
from storage import Store, sensitive_codes
from scripts.common.email_model import (load_config, make_text, build_pipeline,
    predict_with_proba, metrics_binary, sha256_file, env_versions)
from scripts.week06.run_pipeline import split, check_split
from scripts.week05.explain_email import extract_indicators

ROOT = Path(__file__).resolve().parent
DB = ROOT/'data/m4_498_v3.sqlite3'
RULES = ROOT/'docs/QUY_UOC_NHAN.md'


def explain_email(model, text, label):
    """Separate word contributions to the predicted class from pattern matches."""
    matches = extract_indicators(text)
    if label == 'lua_dao' and matches:
        return matches
    reasons = []
    vectorizer = model.named_steps['tfidf']
    clf = model.named_steps['clf']
    if hasattr(vectorizer, 'vocabulary_'):
        row = model[:-1].transform([text]).tocsr()
        direction = 1 if clf.classes_[1] == label else -1
        weights = direction * row.data * clf.coef_[0, row.indices]
        names = vectorizer.get_feature_names_out()
        terms = []
        for i in weights.argsort()[::-1]:
            if weights[i] <= 0:
                break
            term = str(names[row.indices[i]])
            if (len(term) <= 40 and not any(c.isdigit() for c in term)
                    and not any(set(term.split()) & set(t.strip("“”").split()) for t in terms)):
                terms.append('“' + term + '”')
            if len(terms) == 2:
                break
        if terms:
            reasons.append('Từ hoặc cụm từ góp phần vào nhãn dự đoán: ' + ', '.join(terms) + '.')
        elif not row.nnz:
            reasons.append('Không có từ nào khớp từ vựng đã học. Mô hình chỉ dựa vào hệ số chặn.')
    if matches:
        reasons.append('Vẫn cần lưu ý: ' + matches[0])
    else:
        reasons.append('Bộ quy tắc chưa nhận diện dấu hiệu đáng ngờ trong nội dung đã nhập.')
    return reasons


def prepare(db=DB, variant=None, runs=1):
    db = Path(db)
    if not db.is_file():
        raise FileNotFoundError('Không tìm thấy kho mẫu. Kiểm tra đường dẫn SQLite.')
    cfg = load_config()
    name = variant or cfg['ung_dung']['bien_the']
    if name not in ('E1','E1u','E2','E2u'):
        raise ValueError('Biến thể mô hình không hợp lệ.')
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)/'batch'
        snapshot(Store(db), folder, 'integrated', RULES)
        manifest = json.loads((folder/'manifest.json').read_text(encoding='utf8'))
        mapping, rules = load_rules(folder/RULES.name)
        rules.pop('path')
        if mapping['label_mapping'].get('lua_dao') != 1 or mapping['label_mapping'].get('thuong') != 0:
            raise ValueError('Quy ước nhãn không khớp với mô hình.')
        if rules['sha256'] != manifest['rules']['sha256']:
            raise ValueError('Quy ước đã thay đổi.')
        for file in manifest['files']:
            if sha256_file(folder/file) != manifest['files'][file]['sha256']:
                raise ValueError('Sai mã băm của tệp '+file)
        df = pd.read_csv(folder/'email_snapshot.csv', dtype=str, keep_default_na=False,
                         encoding='utf-8-sig').sort_values('ma').reset_index(drop=True)
        urls = pd.read_csv(folder/'url_snapshot.csv',dtype=str,keep_default_na=False,encoding='utf-8-sig')
    g, y = cfg['cot_nhom'], cfg['cot_nhan']
    if not len(df) or df[g].str.strip().eq('').any():
        raise ValueError('Email dùng huấn luyện phải có mã khuôn.')
    df['van_ban'] = [make_text(a,b) for a,b in zip(df.tieu_de,df.noi_dung)]
    pos = cfg['lop_duong']
    runs_data = []
    for _ in range(runs):
        tr, te = split(df,cfg)
        a,b = df.iloc[tr],df.iloc[te]
        if (set(a[g]) & set(b[g]) or set(a.van_ban) & set(b.van_ban)
                or set(a[y]) != {'lua_dao','thuong'} or set(b[y]) != set(a[y])):
            raise ValueError('Trùng khuôn, trùng nội dung hoặc thiếu lớp. Kiểm tra lại dữ liệu.')
        gt,ge = check_split(df,tr,te,cfg)
        model = build_pipeline(name,cfg).fit(a.van_ban,a[y])
        pred = model.predict(b.van_ban).tolist()
        runs_data.append(dict(train_ids=a.ma.tolist(),test_ids=b.ma.tolist(),predictions=pred,
                              metrics=metrics_binary(b[y],pred,pos)))
    if any(t != runs_data[0] for t in runs_data):
        raise RuntimeError('Hai lần đánh giá cho kết quả khác nhau.')
    url_model,meta = load_model(ROOT/'models/url-model.json','HistGradientBoostingClassifier')
    for value in urls.url:
        predict_url(value,url_model)
    report = dict(model=name,seed=cfg['seed'],test_size=cfg['test_size'],rules=rules,
        files=manifest['files'], excluded_unknown=len(manifest['excluded_ids']),
        email=len(df),url=len(urls),train=len(tr),test=len(te),train_groups=gt,test_groups=ge,
        metrics=runs_data[0]['metrics'],runs=runs,environment=env_versions(),
        config_sha256=sha256_file(ROOT/'config.yaml'),url_model_sha256=meta['sha256'],
        url_note='Mô hình JSON có sẵn. Không huấn luyện hoặc tính độ đo URL trên tập email.')
    return Service(model,url_model,cfg,report),runs_data


class Service:
    def __init__(self,model,url_model,cfg,report):
        self.model,self.url_model,self.cfg,self.report = model,url_model,cfg,report

    def check(self,data):
        def error(message,status=400):
            return {'success':False,'message':message},status
        if not isinstance(data,dict):
            return error('Dữ liệu gửi lên phải là JSON.')
        kind = data.get('kind','url' if 'url' in data else 'email')
        if kind not in ('email','url'):
            return error('Chọn email hoặc URL.')
        keys = ['title','content'] if kind=='email' else ['url']
        if any(not isinstance(data.get(k),str) or not data[k].strip() for k in keys):
            return error('Vui lòng nhập đầy đủ tiêu đề và nội dung email.' if kind=='email' else 'Vui lòng nhập URL.')
        fields=[data[k].strip() for k in keys]
        if sum(map(len,fields)) > self.cfg['ung_dung']['toi_da_ky_tu']:
            return error('Email quá dài (tối đa 20000 ký tự).',413)
        violations = sensitive_codes('\n'.join(fields))
        if violations:
            msg = ('FR-02 · Đã chặn mã OTP. Hãy xóa hoặc che mã trước khi kiểm tra.'
                   if 'OTP_VALUE' in violations else 'FR-02 · Hãy che thông tin nhạy cảm trước khi kiểm tra.')
            return dict(success=False, code='SENSITIVE', violations=violations,
                        message=msg, inserted=0), 400
        if kind=='email':
            label,_,confidence=predict_with_proba(self.model,make_text(*fields),self.cfg['lop_duong'])
            indicators=explain_email(self.model, make_text(*fields), label)
            status='CANH BAO LUA DAO' if label=='lua_dao' else 'EMAIL THONG THUONG'
        else:
            value=fields[0]
            try:
                u=urlsplit(value if '://' in value else 'https://'+value)
                if u.username is not None or u.password is not None or not u.hostname or u.scheme not in ('http','https') or chr(92) in value:
                    raise ValueError()
                _=u.port
                f=url_features(value,self.url_model)
                score=predict_url(value,self.url_model)
            except (ValueError,UnicodeError):
                return error('URL không hợp lệ. Dùng tên miền ASCII hoặc địa chỉ HTTP/HTTPS, không kèm tài khoản.')
            label='lua_dao' if score>=self.url_model['threshold'] else 'thuong'
            confidence=score if label=='lua_dao' else 1-score
            status='CANH BAO LUA DAO' if label=='lua_dao' else 'URL THONG THUONG'
            indicators=[s for cond,s in [(f[3],'Địa chỉ dùng IP thay cho tên miền.'),
                (f[5],'Đuôi tên miền nằm trong danh sách cần lưu ý của mô hình.'),
                ('xn--' in u.hostname,'Tên miền có nhãn Punycode.'),
                (f[2]>=3,'Địa chỉ có nhiều tầng tên miền phụ.'),
                (f[7]>=3,'Địa chỉ có nhiều dấu gạch nối.') ] if cond]
            if not indicators:
                indicators = [f'Đặc trưng địa chỉ: {int(f[0])} ký tự sau khi bỏ giao thức, {int(f[2])} tên miền phụ và {int(f[7])} dấu gạch nối.']
        return dict(success=True,kind=kind,prediction=label,status=status,confidence=float(confidence),
                    indicators=indicators[:min(3,self.cfg['ung_dung']['toi_da_dau_hieu'])]),200


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',type=Path,default=DB)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--model',choices=['E1','E1u','E2','E2u'])
    args=parser.parse_args()
    service,results=prepare(args.db,args.model,2)
    args.out.mkdir(parents=True,exist_ok=False)
    for name,values in [('report',service.report),('run_1',results[0]),('run_2',results[1])]:
        (args.out/(name+'.json')).write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding='utf8')
    print('Email:',service.report['email'],'URL:',service.report['url'],'Train:',service.report['train'],'Test:',service.report['test'])
    print(service.report['metrics'])
