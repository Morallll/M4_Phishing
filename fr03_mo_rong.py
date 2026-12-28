"""Kiểm tra phiếu M4 tuần 6 và đối chiếu trước khi chốt nhãn."""
import argparse
import csv
from collections import Counter
from pathlib import Path
from review_fr03 import LABELS, digest, read_csv, write_csv, write_json

BASE = 'ma loai tieu_de noi_dung nhan nguoi_gan ma_khuon_mau nguon'.split()
FORM = 'ma tieu_de noi_dung nhan ghi_chu'.split()
OUTPUT = 'ma tieu_de noi_dung nhan_Hau ghi_chu_Hau nhan_Linh ghi_chu_Linh khop nhan_chot'.split()


def check(base, path):
    rows = read_csv(path, FORM)
    if rows.keys() != base.keys():
        raise ValueError(f'{path.name} sai tập mã, xem {sorted(rows.keys() ^ base.keys())[:5]}')
    for key, row in rows.items():
        for field in ('tieu_de', 'noi_dung'):
            if row[field].splitlines() != base[key][field].splitlines():
                raise ValueError(f'{key} thay đổi {field}')
        if row['nhan'] not in LABELS:
            raise ValueError(f'{path.name} thiếu hoặc sai nhãn tại {key}')
        if row['nhan'] == 'khong_chac' and not row['ghi_chu'].strip():
            raise ValueError(f'{key} thiếu lý do')
    return rows


def compare_forms(linh, hau):
    left, right = Counter(), Counter()
    results = []
    for key, row in linh.items():
        a, b = row['nhan'], hau[key]['nhan']
        left[a] += 1
        right[b] += 1
        results.append(dict(ma=key, tieu_de=row['tieu_de'], noi_dung=row['noi_dung'],
                            nhan_Hau=b, ghi_chu_Hau=hau[key]['ghi_chu'],
                            nhan_Linh=a, ghi_chu_Linh=row['ghi_chu'],
                            khop=a == b, nhan_chot=a if a == b else ''))
    n = len(results)
    same = sum(r['khop'] for r in results)
    chance = sum(left[k] * right[k] for k in LABELS)
    denom = n*n - chance
    return results, dict(dong_y=same, bat_dong=n-same, ty_le=same/n,
                         cohen_kappa=(n*same-chance)/denom if denom else None,
                         phan_bo_Hau=dict(right))


def run(source, linh, rules, out, hau=None):
    base = read_csv(source, BASE)
    groups = {r['ma_khuon_mau'].strip() for r in base.values()}
    if len(base) != 298 or len(groups) != 62 or '' in groups:
        raise ValueError('Bộ tuần 6 cần đủ 298 email và 62 khuôn.')
    if any(r['loai'] != 'email' or not k.strip() or not r['noi_dung'].strip()
           for k, r in base.items()):
        raise ValueError('Mã, loại hoặc nội dung không hợp lệ.')
    rows = check(base, linh)
    report = dict(tong_mau=len(rows), so_khuon=len(groups),
                  phan_bo_Linh=dict(Counter(r['nhan'] for r in rows.values())),
                  so_ghi_chu=sum(bool(r['ghi_chu'].strip()) for r in rows.values()),
                  nguon_nhan_Linh='Phiếu có AI hỗ trợ',
                  quy_uoc=rules.name, trang_thai='Chờ phiếu Hậu')
    files = [source, linh, rules]
    if hau is not None:
        if hau.samefile(linh):
            raise ValueError('Hai đường dẫn trỏ đến cùng một phiếu.')
        results, stats = compare_forms(rows, check(base, hau))
        report.update(stats, trang_thai='Đã đối chiếu trước khi chốt nhãn')
        files.append(hau)
    report['sha256'] = {p.name: digest(p) for p in files}
    out.mkdir(parents=True, exist_ok=False)
    if hau is not None:
        write_csv(out/'doi_chieu_mo_rong.csv', OUTPUT, results)
    write_json(out/'ket_qua.json', report)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder', type=Path, default=Path('gan_nhan'))
    p.add_argument('--rules', type=Path, default=Path('docs/QUY_UOC_NHAN_DE_XUAT_v1.0.md'))
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--doi-chieu', action='store_true')
    args = p.parse_args()
    f = args.folder
    try:
        info = run(f/'email_ung_vien_mo_rong.csv', f/'phieu_Linh_mo_rong.csv',
                   args.rules, args.out, f/'phieu_Hau_mo_rong.csv' if args.doi_chieu else None)
    except (ValueError, OSError, csv.Error) as err:
        p.exit(1, f'Lỗi: {err}\n')
    print(info['trang_thai'], args.out/'ket_qua.json')
