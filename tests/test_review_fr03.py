import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from review_fr03 import export, compare, quality, load_rows


class TestReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / 'store.sqlite3'
        self.rules = self.root / 'rules.md'
        self.rules.write_text('Rules 1.0', encoding='utf-8')
        self.folder = self.root / 'reviews'
        self.out = self.root / 'result'
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute('CREATE TABLE samples (ma TEXT, loai TEXT, tieu_de TEXT, noi_dung TEXT, url TEXT, nhan TEXT, nguoi_gan TEXT, nguon TEXT, ma_khuon_mau TEXT, ma_nhom TEXT)')
            c.executemany('INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?,?)', [
                ('E1','email','Demo','Synthetic notice','','thuong','author','synthetic','G1',''),
                ('E2','email','Demo','Synthetic notice','','thuong','author','synthetic','G1',''),
                ('U1','url','','','https://example.org','lua_dao','author','synthetic','','G2')])
        export(self.db, self.rules, self.folder)

    def fill(self, name, labels, alter=False):
        path = self.folder / (name + '.csv')
        with path.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            fields, rows = reader.fieldnames, list(reader)
        for r, label in zip(rows, labels):
            r['nhan_kiem_tra'], r['ly_do'] = label, 'Synthetic test reason'
        if alter:
            rows[0]['noi_dung'] = 'Changed'
        with path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def test_blind_and_quality(self):
        header = (self.folder / 'linh.csv').read_text(encoding='utf-8-sig').splitlines()[0]
        self.assertNotIn('nguoi_gan', header)
        self.assertNotIn('nguon', header)
        self.assertNotIn(',nhan,', header)
        self.assertEqual(quality(load_rows(self.db))['trung_noi_dung_chuan_hoa'], [['E1','E2']])

    def test_unfilled(self):
        with self.assertRaises(ValueError):
            compare(self.folder, self.rules, self.out)
        self.assertFalse(self.out.exists())

    def test_disagreement(self):
        self.fill('linh', ['thuong','thuong','lua_dao'])
        self.fill('hau', ['thuong','khong_chac','lua_dao'])
        compare(self.folder, self.rules, self.out)
        result = json.loads((self.out / 'ket_qua.json').read_text())
        self.assertEqual(result['dong_nhan'], 2)
        self.assertEqual(result['can_thao_luan'], 1)
        self.assertAlmostEqual(result['ty_le_dong_nhan'], 2/3)

    def test_changed_content(self):
        self.fill('linh', ['thuong','thuong','lua_dao'], alter=True)
        self.fill('hau', ['thuong','thuong','lua_dao'])
        with self.assertRaises(ValueError):
            compare(self.folder, self.rules, self.out)

    def test_rules_changed(self):
        self.rules.write_text('Rules 2.0')
        with self.assertRaises(ValueError):
            compare(self.folder, self.rules, self.out)

    def test_agree_but_original_differs(self):
        self.fill('linh', ['thuong','thuong','thuong'])
        self.fill('hau', ['thuong','thuong','thuong'])
        compare(self.folder, self.rules, self.out)
        result = json.loads((self.out / 'ket_qua.json').read_text())
        self.assertEqual(result['dong_nhan'], 3)
        self.assertEqual(result['can_thao_luan'], 1)
        self.assertIsNone(result['cohen_kappa'])

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            export(self.db, self.rules, self.folder)


if __name__ == '__main__':
    unittest.main()
