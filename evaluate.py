"""FR-03 evaluation with byte-exact provenance, using exported models and stdlib only.

This command evaluates supplied demo records; it does not train or claim an unbiased test.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
EXPECTED_FEATURES = ['url_len', 'num_dots', 'num_subdomains', 'has_ip', 'has_at',
                     'suspicious_tld', 'domain_len', 'num_hyphens', 'num_digits']


def provenance(path: Path, raw: bytes) -> dict:
    return {'file': path.name, 'path': path.resolve().as_posix(), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def load_rules(path: Path) -> tuple[dict, dict]:
    raw = path.read_bytes()
    text = raw.decode('utf-8-sig')
    blocks = re.findall(r'```json\s*(.*?)\s*```', text, flags=re.S)
    if len(blocks) != 1:
        raise ValueError('Quy ước cần đúng một khối JSON hợp đồng nhãn.')
    contract = json.loads(blocks[0])
    if not isinstance(contract, dict):
        raise ValueError('Hợp đồng nhãn phải là một đối tượng JSON.')
    mapping = contract.get('label_mapping', {})
    if not contract.get('version') or contract.get('unknown_label_policy') != 'reject':
        raise ValueError('Quy ước thiếu phiên bản hoặc chính sách từ chối nhãn chưa rõ.')
    if not isinstance(mapping, dict) or not mapping or any(type(v) is not int or v not in (0, 1) for v in mapping.values()):
        raise ValueError('Ánh xạ nhãn phải là các giá trị số nguyên 0 hoặc 1.')
    if set(mapping.values()) != {0, 1} or 'khong_chac' in mapping:
        raise ValueError('Quy ước phải có hai lớp và không ánh xạ khong_chac.')
    return contract, {**provenance(path, raw), 'version': str(contract['version']),
                      'label_mapping_used': mapping, 'unknown_label_policy': 'reject'}


def load_model(path: Path, kind: str) -> tuple[dict, dict]:
    raw = path.read_bytes()
    obj = json.loads(raw.decode('utf-8'))
    if not isinstance(obj, dict) or obj.get('kind') != kind:
        raise ValueError('Tệp mô hình không đúng loại: ' + path.name)
    threshold = obj.get('threshold')
    if not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ValueError('Ngưỡng mô hình không hợp lệ.')
    return obj, {**provenance(path, raw), 'kind': kind, 'version': obj.get('version'),
                 'threshold_used': threshold}


def sigmoid(value: float) -> float:
    return 1 / (1 + math.exp(-value)) if value >= 0 else math.exp(value) / (1 + math.exp(value))


def url_features(value: str, model: dict) -> list:
    value = value.strip()
    if not value or len(value) > 4096 or not re.fullmatch(r'[\x21-\x7e]+', value):
        raise ValueError('URL phải là chuỗi ASCII không có khoảng trắng, dài tối đa 4096.')
    if re.match(r'^[a-z][a-z0-9+.-]*://', value, re.I) and not re.match(r'^https?://', value, re.I):
        raise ValueError('Chỉ hỗ trợ giao thức HTTP hoặc HTTPS.')
    body = re.sub(r'^https?://', '', value, flags=re.I)
    host = (urlsplit('http://' + body).hostname or '').lower().rstrip('.')
    if not host or ('.' not in host and host != 'localhost') or ':' in host:
        raise ValueError('Tên miền không hợp lệ hoặc IPv6 chưa được hỗ trợ.')
    parts = host.split('.')
    suffix = '.'.join(parts[-2:])
    domain = '.'.join(parts[-3:] if suffix in model['suffixes'] else parts[-2:])
    sub = host[:-len(domain)].rstrip('.') if domain and host.endswith(domain) else ''
    return [len(body), body.count('.'), len(sub.split('.')) if sub else 0,
            int(bool(re.fullmatch(r'[0-9]{1,3}(\.[0-9]{1,3}){3}', host))), int('@' in body),
            int(parts[-1] in model['suspicious_tlds']), len(host), body.count('-'),
            len(re.findall('[0-9]', body))]


def predict_url(value: str, model: dict) -> float:
    if model.get('features') != EXPECTED_FEATURES:
        raise ValueError('Thứ tự đặc trưng URL khác hợp đồng.')
    features = url_features(value, model)
    logit = model['base']
    for tree in model['trees']:
        index = 0
        for _ in range(len(tree) + 1):
            node = tree[index]
            if node[5]:
                logit += node[0]
                break
            index = node[3] if features[node[1]] <= node[2] else node[4]
        else:
            raise ValueError('Cây mô hình bị vòng lặp.')
    return sigmoid(logit)


def predict_email(value: str, model: dict) -> float:
    if len(value) > 20000:
        raise ValueError('Email vượt 20000 ký tự.')
    tokens = re.findall(r'(?u)\b\w\w+\b', value.lower())
    counts = Counter(tokens)
    counts.update(a + ' ' + b for a, b in zip(tokens, tokens[1:]))
    weights = []
    for word, count in counts.items():
        index = model['vocabulary'].get(word)
        if index is not None:
            weights.append((index, (1 + math.log(count)) * model['idf'][index]))
    norm = math.sqrt(sum(v * v for _, v in weights))
    logit = model['intercept']
    if norm:
        logit += sum(value / norm * model['weights'][index] for index, value in weights)
    return sigmoid(logit)


def binary_metrics(labels: list[int], scores: list[float], threshold: float) -> dict:
    if not labels or len(labels) != len(scores):
        raise ValueError('Tập đánh giá trống hoặc điểm không khớp số nhãn.')
    if any(v not in (0, 1) for v in labels) or any(not math.isfinite(s) or not 0 <= s <= 1 for s in scores):
        raise ValueError('Nhãn hoặc điểm dự đoán không hợp lệ.')
    tp = sum(y == 1 and s >= threshold for y, s in zip(labels, scores))
    fp = sum(y == 0 and s >= threshold for y, s in zip(labels, scores))
    fn = sum(y == 1 and s < threshold for y, s in zip(labels, scores))
    tn = len(labels) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    # AP and ROC-AUC with tied scores handled as one threshold block.
    positives = sum(labels)
    negatives = len(labels) - positives
    groups = {}
    for y, score in zip(labels, scores):
        groups.setdefault(score, [0, 0])[y] += 1
    cum_pos = cum_total = 0
    ap = 0.0
    for score in sorted(groups, reverse=True):
        neg, pos = groups[score]
        cum_pos += pos
        cum_total += pos + neg
        if positives:
            ap += (pos / positives) * (cum_pos / cum_total)
    below_neg = 0
    favorable = 0.0
    for score in sorted(groups):
        neg, pos = groups[score]
        favorable += pos * (below_neg + neg / 2)
        below_neg += neg
    return {'n': len(labels), 'precision': precision, 'recall': recall,
            'f1': 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            'accuracy': (tp + tn) / len(labels),
            'pr_auc_average_precision': ap if positives else None,
            'roc_auc': favorable / (positives * negatives) if positives and negatives else None,
            'confusion_matrix': [[tn, fp], [fn, tp]],
            'confusion_matrix_order': ['thuong=0', 'lua_dao=1']}


def evaluate_channel(path: Path, channel: str, model: dict, mapping: dict) -> dict:
    raw = path.read_bytes()
    # Reject damaged encoding; never silently repair labels or text used for scoring.
    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True))
    required = {'ma', 'nhan', 'url'} if channel == 'url' else {'ma', 'nhan', 'tieu_de', 'noi_dung'}
    if not rows or not required.issubset(rows[0]):
        raise ValueError('CSV trống hoặc thiếu cột bắt buộc: ' + path.name)
    labels, scores, ids = [], [], set()
    for lineno, row in enumerate(rows, 2):
        if None in row or any(row.get(k) is None for k in required):
            raise ValueError(f'CSV sai số cột ở bản ghi {lineno}.')
        identity = row['ma'].strip()
        if not identity or identity in ids:
            raise ValueError(f'Mã trống hoặc trùng ở bản ghi {lineno}.')
        ids.add(identity)
        label = row['nhan'].strip()
        if label not in mapping:
            raise ValueError(f'Nhãn không thuộc quy ước tại bản ghi {lineno}.')
        text = row['url'].strip() if channel == 'url' else (row['tieu_de'] + '\n' + row['noi_dung']).strip()
        if not text:
            raise ValueError(f'Nội dung trống tại bản ghi {lineno}.')
        scores.append(predict_url(text, model) if channel == 'url' else predict_email(text, model))
        labels.append(mapping[label])
    group_col = 'ma_nhom' if channel == 'url' else 'ma_khuon_mau'
    return {'data': provenance(path, raw), 'labels': dict(Counter(r['nhan'] for r in rows)),
            'group_column': group_col, 'n_groups': len({r.get(group_col, '') for r in rows}),
            'metrics': binary_metrics(labels, scores, model['threshold'])}


def evaluate(email: Path, url: Path, rules: Path, output: Path,
             model_dir: Path = ROOT / 'models') -> dict:
    inputs = [email, url, rules, model_dir / 'url-model.json', model_dir / 'email-model.json']
    if output.resolve() in {p.resolve() for p in inputs}:
        raise ValueError('Tệp kết quả phải khác tệp dữ liệu, mô hình và quy ước.')
    contract, rule_info = load_rules(rules)
    url_model, url_info = load_model(model_dir / 'url-model.json', 'HistGradientBoostingClassifier')
    email_model, email_info = load_model(model_dir / 'email-model.json', 'TF-IDF + Logistic Regression')
    report = {
        'status': 'completed', 'requirement': 'FR-03', 'schema_version': '1.0',
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'protocol': 'demo_all_supplied_records_no_new_training_or_split',
        'is_independent_generalization_benchmark': False,
        'rules': rule_info,
        'label_convention_file': rules.name,
        'label_convention_version': rule_info['version'],
        'label_convention_sha256': rule_info['sha256'],
        'models': {'url': url_info, 'email': email_info},
        'limitations': [
            'Đây là đánh giá demo trên dữ liệu được chỉ định, không phải benchmark độc lập; email_mau.csv và url_mau.csv gốc là dữ liệu giả lập.',
            'Mô hình được nạp từ các tệp JSON có sẵn, không huấn luyện lại bằng hai CSV mẫu.',
            'Không chia train/test mới; đánh giá tất cả bản ghi, gồm bản trùng và cùng khuôn.',
            'Trong bộ URL mẫu gốc, URL thường chỉ có một nhóm; cần kiểm tra điều kiện chia nhóm với dữ liệu dùng thực tế.',
            'Nhãn nguồn chưa được gán chéo độc lập; mô hình email cũ có lệch nguồn tạo so với nhãn.',
            'Quy ước kỹ thuật chưa có xác nhận của nhóm hoặc giảng viên.'
        ],
        'results': {
            'email': evaluate_channel(email, 'email', email_model, contract['label_mapping']),
            'url': evaluate_channel(url, 'url', url_model, contract['label_mapping'])
        }
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    # A unique file cannot collide with an input named e.g. report.json.tmp.
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',prefix='.'+output.name+'.',suffix='.tmp',dir=output.parent,delete=False) as f:
        f.write(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        temporary=Path(f.name)
    temporary.replace(output)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Đánh giá demo và ghi truy vết quy ước FR-03.')
    parser.add_argument('--email', required=True, type=Path)
    parser.add_argument('--url', required=True, type=Path)
    parser.add_argument('--rules', type=Path, default=ROOT / 'docs/QUY_UOC_NHAN.md')
    parser.add_argument('--models-dir', type=Path, default=ROOT / 'models')
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/metrics_demo.json')
    args = parser.parse_args(argv)
    try:
        report = evaluate(args.email, args.url, args.rules, args.output, args.models_dir)
    except (OSError, ValueError, KeyError, TypeError, IndexError, csv.Error):
        # No exception payload: decoding/parser errors may contain source bytes.
        print('Đánh giá thất bại. Kiểm tra đường dẫn, UTF-8, cột bắt buộc, nhãn, mô hình và tệp quy ước. Tệp kết quả phải khác tệp đầu vào.', file=sys.stderr)
        return 1
    print(json.dumps({'status': report['status'], 'output': str(args.output),
                      'rules_file': report['rules']['file'], 'rules_sha256': report['rules']['sha256'],
                      'email_n': report['results']['email']['metrics']['n'],
                      'url_n': report['results']['url']['metrics']['n']}, ensure_ascii=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
