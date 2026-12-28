"""FR-03: independent, offline review of the existing SQLite sample store."""
import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

LABELS = {'lua_dao', 'thuong', 'khong_chac'}
FIELDS = ['ma', 'loai', 'tieu_de', 'noi_dung', 'url', 'ma_khuon_mau', 'ma_nhom']
REVIEW = FIELDS + ['nhan_kiem_tra', 'ly_do']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(db):
    if not db.is_file():
        raise ValueError('Khong tim thay kho SQLite.')
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute('SELECT * FROM samples ORDER BY ma')]


def write_csv(path, fields, rows):
    with path.open('x', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def write_json(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def norm(value):
    return ' '.join(value.casefold().split())


def quality(rows):
    keys = {}
    missing = []
    for row in rows:
        key = (row['loai'], norm(row['tieu_de']), norm(row['noi_dung'])) if row['loai'] == 'email' else ('url', row['url'].strip())
        keys.setdefault(key, []).append(row['ma'])
        group = 'ma_khuon_mau' if row['loai'] == 'email' else 'ma_nhom'
        absent = [k for k in ('nguon', 'nguoi_gan', group) if not row[k].strip()]
        if absent:
            missing.append({'ma': row['ma'], 'truong_thieu': absent})
    return {'tong_mau': len(rows), 'phan_bo': dict(Counter(f"{r['loai']}:{r['nhan']}" for r in rows)),
            'trung_noi_dung_chuan_hoa': [v for v in keys.values() if len(v) > 1],
            'thieu_thong_tin': missing,
            'nhan_chua_chac': [r['ma'] for r in rows if r['nhan'] == 'khong_chac']}


def export(db, rules, out):
    rows = load_rows(db)
    if not rows:
        raise ValueError('Kho rong; can nhap du lieu truoc.')
    rules_hash = digest(rules)
    out.mkdir(parents=True, exist_ok=False)
    # Neither sheet contains original labels, sources or annotator names.
    for name in ('linh', 'hau'):
        write_csv(out / f'{name}.csv', REVIEW, rows)
    # Keep this file with the coordinator; do not send to reviewers.
    write_csv(out / 'original.csv', FIELDS + ['nhan', 'nguoi_gan', 'nguon'], rows)
    write_json(out / 'quality.json', quality(rows))
    write_json(out / 'manifest.json', {'rules_sha256': rules_hash,
        'original_sha256': digest(out / 'original.csv'), 'total': len(rows)})


def read_csv(path, expected_fields):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != expected_fields:
            raise ValueError(f'Sai cot CSV: {path.name}')
        rows = list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError(f'Sai so cot: {path.name}')
    ids = [r['ma'] for r in rows]
    if len(set(ids)) != len(ids) or any(not x for x in ids):
        raise ValueError(f'Ma trong hoac trung: {path.name}')
    return {r['ma']: r for r in rows}


def compare(folder, rules, out):
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    if digest(rules) != manifest['rules_sha256'] or digest(folder / 'original.csv') != manifest['original_sha256']:
        raise ValueError('Quy uoc hoac du lieu goc da thay doi.')
    original = read_csv(folder / 'original.csv', FIELDS + ['nhan', 'nguoi_gan', 'nguon'])
    if not original or len(original) != manifest['total']:
        raise ValueError('So mau khong khop manifest.')
    reviews = [read_csv(folder / f'{n}.csv', REVIEW) for n in ('linh', 'hau')]
    for review in reviews:
        if review.keys() != original.keys():
            raise ValueError('Danh sach ma khong khop ban goc.')
        for key, row in review.items():
            if any(row[f] != original[key][f] for f in FIELDS):
                raise ValueError(f'Noi dung mau bi thay doi: {key}')
            if row['nhan_kiem_tra'] not in LABELS or not row['ly_do'].strip():
                raise ValueError(f'Chua co nhan/ly do hop le: {key}')
    agreed = 0
    pairs = Counter()
    decisions = []
    for key, row in original.items():
        a, b = (r[key]['nhan_kiem_tra'] for r in reviews)
        agreed += a == b
        pairs[a, b] += 1
        status = 'can_thao_luan' if a != b or a == 'khong_chac' or a != row['nhan'] else 'dong_thuan'
        decisions.append({'ma': key, 'loai': row['loai'], 'nhan_goc': row['nhan'],
            'nhan_linh': a, 'nhan_hau': b, 'trang_thai': status,
            'ly_do_linh': reviews[0][key]['ly_do'], 'ly_do_hau': reviews[1][key]['ly_do']})
    n = len(original)
    chance = sum(sum(pairs[a, b] for b in LABELS) * sum(pairs[b, a] for b in LABELS) for a in LABELS) / n**2
    agreement = agreed / n
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / 'doi_chieu.csv', list(decisions[0]), decisions)
    write_json(out / 'ket_qua.json', {'tong_mau': n, 'dong_nhan': agreed,
        'ty_le_dong_nhan': agreement, 'cohen_kappa': None if chance == 1 else (agreement - chance) / (1 - chance),
        'can_thao_luan': sum(d['trang_thai'] == 'can_thao_luan' for d in decisions),
        'rules_sha256': manifest['rules_sha256'], 'original_sha256': manifest['original_sha256'],
        'linh_sha256': digest(folder / 'linh.csv'), 'hau_sha256': digest(folder / 'hau.csv'),
        'xac_nhan_doc_lap': 'Can hai thanh vien xac nhan; chuong trinh khong chung minh danh tinh.'})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rules', type=Path, default=Path('docs/QUY_UOC_NHAN.md'))
    sub = p.add_subparsers(dest='command', required=True)
    e = sub.add_parser('export')
    e.add_argument('--db', type=Path, default=Path('data/m4.sqlite3'))
    e.add_argument('--out', type=Path, required=True)
    c = sub.add_parser('compare')
    c.add_argument('--folder', type=Path, required=True)
    c.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        if args.command == 'export':
            export(args.db, args.rules, args.out)
        else:
            compare(args.folder, args.rules, args.out)
    except (ValueError, OSError, sqlite3.Error, KeyError) as exc:
        p.exit(1, f'Loi: {exc}\n')
    print(f'Da tao: {args.out}')


if __name__ == '__main__':
    main()
