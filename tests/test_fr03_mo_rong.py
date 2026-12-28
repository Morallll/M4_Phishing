import tempfile
import unittest
from pathlib import Path
from fr03_mo_rong import check, compare_forms, FORM, write_csv


class TestForms(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name)/'form.csv'
        self.base = {k: dict(ma=k, tieu_de='test', noi_dung='demo',
                              nhan=v, ghi_chu='') for k, v in zip('AB', ['thuong', 'lua_dao'])}
        self.a, self.b = self.base.values()

    def reject(self, rows):
        write_csv(self.file, FORM, rows)
        with self.assertRaises(ValueError):
            check(self.base, self.file)

    def test_duplicate(self):
        self.reject([self.a, self.a])

    def test_missing(self):
        self.reject([self.b])

    def test_changed(self):
        self.reject([dict(self.a, noi_dung='changed'), self.b])

    def test_missing_reason(self):
        self.reject([dict(self.a, nhan='khong_chac'), self.b])

    def test_invalid_label(self):
        self.reject([self.a, dict(self.b, nhan='')])

    def test_reverse_order(self):
        write_csv(self.file, FORM, [self.b, self.a])
        rows = check(self.base, self.file)
        self.assertEqual(compare_forms(self.base, rows)[1]['cohen_kappa'], 1)

    def test_disagree(self):
        result, stats = compare_forms(self.base, {'A': self.b, 'B': self.a})
        self.assertEqual(stats['cohen_kappa'], -1)
        self.assertTrue(all(r['nhan_chot'] == '' for r in result))

    def test_constant_label(self):
        rows = {'A': self.a}
        self.assertIsNone(compare_forms(rows, rows)[1]['cohen_kappa'])

    def test_three_labels(self):
        rows = dict(self.base, C=dict(self.a, nhan='khong_chac', ghi_chu='Thiếu nguồn'))
        other = dict(rows, B=self.a)
        self.assertAlmostEqual(compare_forms(rows, other)[1]['cohen_kappa'], 0.5)
