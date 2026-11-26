import csv
import hashlib
import contextlib
import io
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('m4_evaluate', ROOT / 'evaluate.py')
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


class EvaluateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def csvfile(self, name, header, rows):
        p = self.base / name
        with p.open('w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return p

    def files(self):
        email = self.csvfile('emails.csv', ['ma','nhan','tieu_de','noi_dung','ma_khuon_mau'],
                             [['E1','thuong','Thông báo','Lịch hội thảo.','H01'],
                              ['E2','lua_dao','Khẩn','Xác minh tài khoản.','P01']])
        url = self.csvfile('urls.csv', ['ma','nhan','url','ma_nhom'],
                           [['U1','thuong','https://example.com','G1'],
                            ['U2','lua_dao','https://demo.example.xyz/login','G2']])
        return email, url

    def test_exact_custom_rules_name_and_hash_are_recorded(self):
        email, url = self.files()
        rules = self.base / 'QUY_UOC_DA_DOI_TEN.md'
        rules.write_bytes((ROOT / 'docs/QUY_UOC_NHAN.md').read_bytes() + b'\nCustom audit note.\n')
        out = self.base / 'metrics.json'
        report = ev.evaluate(email, url, rules, out)
        self.assertEqual(report['label_convention_file'], rules.name)
        self.assertEqual(report['rules']['path'], rules.resolve().as_posix())
        self.assertEqual(report['rules']['sha256'], hashlib.sha256(rules.read_bytes()).hexdigest())
        self.assertEqual(json.loads(out.read_text(encoding='utf-8')), report)
        self.assertFalse(report['is_independent_generalization_benchmark'])

    def test_mapping_is_actually_loaded_from_rules(self):
        email, url = self.files()
        # Unequal class counts make the effect observable even if both example URLs
        # receive the same prediction from the real model.
        with url.open('a', newline='', encoding='utf-8') as f:
            csv.writer(f).writerow(['U3','thuong','https://example.org','G3'])
        text = (ROOT / 'docs/QUY_UOC_NHAN.md').read_text(encoding='utf-8')
        text = text.replace('"lua_dao": 1', '"lua_dao": 0').replace('"thuong": 0', '"thuong": 1')
        rules = self.base / 'custom_mapping.md'
        rules.write_text(text, encoding='utf-8')
        contract, info = ev.load_rules(rules)
        self.assertEqual(contract['label_mapping']['lua_dao'], 0)
        model, _ = ev.load_model(ROOT/'models/url-model.json', 'HistGradientBoostingClassifier')
        original = ev.evaluate_channel(url, 'url', model, {'lua_dao':1,'thuong':0})
        changed = ev.evaluate_channel(url, 'url', model, contract['label_mapping'])
        self.assertNotEqual(original['metrics']['confusion_matrix'], changed['metrics']['confusion_matrix'])

    def test_unknown_label_fails_without_creating_output(self):
        email, url = self.files()
        email.write_text(email.read_text(encoding='utf-8').replace('lua_dao','khong_chac'), encoding='utf-8')
        out = self.base/'metrics.json'
        with self.assertRaisesRegex(ValueError, 'Nhãn không thuộc'):
            ev.evaluate(email, url, ROOT/'docs/QUY_UOC_NHAN.md', out)
        self.assertFalse(out.exists())

    def test_empty_or_invalid_dataset_fails(self):
        email, url = self.files()
        for invalid in ['ma,nhan,url\n', 'ma,nhan,url\nU1,thuong,\n', 'ma,nhan,url\nU1,thuong,javascript://example.com\n']:
            url.write_text(invalid, encoding='utf-8')
            with self.assertRaises(ValueError):
                ev.evaluate(email,url,ROOT/'docs/QUY_UOC_NHAN.md',self.base/'metrics.json')

    def test_model_scores_match_existing_python_reference(self):
        reference = json.loads((ROOT/'tests/reference.json').read_text(encoding='utf-8'))
        u, _ = ev.load_model(ROOT/'models/url-model.json','HistGradientBoostingClassifier')
        e, _ = ev.load_model(ROOT/'models/email-model.json','TF-IDF + Logistic Regression')
        for row in reference['url']:
            with self.subTest(channel='url',value=row['input']):
                self.assertEqual(ev.url_features(row['input'],u),row['features'])
                self.assertAlmostEqual(ev.predict_url(row['input'],u),row['score'],places=10)
        for row in reference['email']:
            with self.subTest(channel='email',value=row['input']):
                self.assertAlmostEqual(ev.predict_email(row['input'],e),row['score'],places=10)

    def test_tied_scores_metrics_are_correct(self):
        m=ev.binary_metrics([0,1,0,1],[.5,.5,.5,.5],.5)
        self.assertEqual(m['confusion_matrix'],[[0,2],[0,2]])
        self.assertEqual(m['precision'],.5)
        self.assertEqual(m['recall'],1)
        self.assertEqual(m['roc_auc'],.5)
        self.assertEqual(m['pr_auc_average_precision'],.5)
    def test_temporary_file_does_not_collide_with_input(self):
        email,url=self.files();special=self.base/'report.json.tmp';special.write_bytes(email.read_bytes());before=special.read_bytes()
        report=ev.evaluate(special,url,ROOT/'docs/QUY_UOC_NHAN.md',self.base/'report.json')
        self.assertEqual(special.read_bytes(),before);self.assertEqual(report['results']['email']['metrics']['n'],2)

    def test_output_cannot_overwrite_input(self):
        email, url = self.files()
        before = email.read_bytes()
        with self.assertRaises(ValueError):
            ev.evaluate(email, url, ROOT/'docs/QUY_UOC_NHAN.md', email)
        self.assertEqual(email.read_bytes(), before)

    def test_cli_model_directory_and_redacted_errors(self):
        email, url = self.files()
        output = self.base/'metrics-cli.json'
        args=['--email',str(email),'--url',str(url),'--rules',str(ROOT/'docs/QUY_UOC_NHAN.md'),
              '--models-dir',str(ROOT/'models'),'--output',str(output)]
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(ev.main(args),0)
        self.assertEqual(json.loads(stdout.getvalue())['rules_file'],'QUY_UOC_NHAN.md')
        marker='SYNTHETIC_PRIVATE_MARKER'
        email.write_bytes(b'\xff'+marker.encode('ascii'))
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(ev.main(args),1)
        self.assertNotIn(marker,stderr.getvalue())

    def test_malformed_rule_contract_fails(self):
        path=self.base/'bad-rules.md'
        for text in ['[]','{"version":"1.0","label_mapping":[],"unknown_label_policy":"reject"}']:
            path.write_text('```json\n'+text+'\n```',encoding='utf-8')
            with self.assertRaises(ValueError):ev.load_rules(path)


if __name__=='__main__':
    unittest.main()
