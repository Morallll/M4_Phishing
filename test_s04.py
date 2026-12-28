import csv
import io
import tempfile
import unittest
from pathlib import Path
from storage import InputError, Store, sensitive_codes


class TestS04(unittest.TestCase):
    def test_positive(self):
        for text in [
            'Mã OTP của bạn là 123456',
            'OTP: 123456',
            'OTP của bạn: 123456',
            'OTP là 123456',
            'OTP is 123456',
            'Mã xác nhận của bạn là: 123456',
            'Mã xác thực = １２３４５６',
            'ma xac nhan cua ban la 123456',
        ]:
            with self.subTest(text=text):
                self.assertEqual(sensitive_codes(text), ['OTP_VALUE'])

    def test_negative(self):
        for text in [
            'Không chia sẻ OTP cho ai.',
            'Mã đơn hàng 123456',
            'OTP: 12345',
            'OTP: 1234567',
            'Mã OTP đã gửi qua SMS.',
        ]:
            with self.subTest(text=text):
                self.assertEqual(sensitive_codes(text), [])
        self.assertEqual(sensitive_codes('OTP: 123456', otp_enabled=False), [])

    def test_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Store(Path(folder) / 'test.db')
            good = dict(ma='A', loai='email', noi_dung='Lịch học', nhan='thuong', nguoi_gan='test')
            bad = dict(good, ma='B', noi_dung='Mã OTP của bạn là 123456')
            with self.assertRaises(InputError) as err:
                db.add(bad)
            self.assertEqual(err.exception.violations, ['OTP_VALUE'])
            self.assertEqual(db.count(), 0)
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=list(good))
            writer.writeheader()
            writer.writerows([good, bad])
            with self.assertRaises(InputError) as err:
                db.import_csv(buf.getvalue())
            self.assertEqual(err.exception.code, 'BATCH_REJECTED')
            self.assertEqual(err.exception.row_errors[0]['code'], 'SENSITIVE')
            self.assertEqual(db.count(), 0)
            db.add(good)
            self.assertEqual(db.count(), 1)


if __name__ == '__main__':
    unittest.main()
