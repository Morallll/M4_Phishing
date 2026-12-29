"""Mô-đun dùng chung cho huấn luyện, đánh giá và ứng dụng Flask (email).

Pipeline tự chứa: tiền xử lý -> TF-IDF -> Logistic Regression. Mọi bước học từ dữ liệu
(từ vựng, IDF, hệ số) chỉ được fit trên train vì nằm trong Pipeline.
"""
import hashlib
import json
import os
import re
import sys
import unicodedata
from functools import lru_cache

import pandas as pd
import yaml
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
URL_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
HOST_RE = re.compile(r"(https?://)([^/\s?#]+)", re.IGNORECASE)

# Thứ tự = độ đơn giản tăng dần (dùng khi hòa điểm)
CANDIDATES = ["E0", "E1", "E1u", "E2", "E2u"]
CANDIDATE_DESC = {
    "E0": "Đoán theo phân bố nhãn train (mốc tham khảo)",
    "E1": "TF-IDF word (1,2) + LR, văn bản gốc",
    "E1u": "TF-IDF word (1,2) + LR, tách từ underthesea",
    "E2": "TF-IDF word + char (3,5) + LR, văn bản gốc",
    "E2u": "TF-IDF word + char (3,5) + LR, tách từ underthesea",
}


def load_config():
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def clean_text(s):
    s = "" if s is None or (isinstance(s, float) and pd.isna(s)) else str(s)
    s = unicodedata.normalize("NFC", s).replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def make_text(tieu_de, noi_dung):
    """X = tieu_de + xuống dòng + noi_dung (kế hoạch mục 10, 12)."""
    return clean_text(tieu_de) + "\n" + clean_text(noi_dung)


def mask_hostname(text):
    return HOST_RE.sub(r"\1HOSTNAME", text)


def remove_urls(text):
    return URL_RE.sub(" ", text)


@lru_cache(maxsize=None)
def tokenize_vi(text):
    from underthesea import word_tokenize
    return word_tokenize(text.replace("\n", " "), format="text")


def prep_texts(texts, tokenize=False, url_mode="keep"):
    out = []
    for t in texts:
        if url_mode == "mask_host":
            t = mask_hostname(t)
        elif url_mode == "drop_url":
            t = remove_urls(t)
        out.append(tokenize_vi(t) if tokenize else t)
    return out


def _tfidf(cfg, kind):
    m = cfg["mo_hinh"]
    if kind == "word":
        return TfidfVectorizer(analyzer="word", ngram_range=tuple(m["word_ngram"]),
                               sublinear_tf=m["sublinear_tf"])
    return TfidfVectorizer(analyzer="char", ngram_range=tuple(m["char_ngram"]),
                           sublinear_tf=m["sublinear_tf"])


def build_pipeline(name, cfg=None, url_mode="keep"):
    cfg = cfg or load_config()
    seed, m = cfg["seed"], cfg["mo_hinh"]
    tok = name.endswith("u")
    prep = FunctionTransformer(prep_texts, kw_args={"tokenize": tok, "url_mode": url_mode},
                               validate=False)
    if name == "E0":
        return Pipeline([("prep", prep), ("tfidf", _tfidf(cfg, "word")),
                         ("clf", DummyClassifier(strategy="stratified", random_state=seed))])
    feats = _tfidf(cfg, "word") if name in ("E1", "E1u") else FeatureUnion(
        [("word", _tfidf(cfg, "word")), ("char", _tfidf(cfg, "char"))])
    clf = LogisticRegression(C=m["C"], max_iter=m["max_iter"], random_state=seed)
    return Pipeline([("prep", prep), ("tfidf", feats), ("clf", clf)])


def load_emails(cfg=None):
    cfg = cfg or load_config()
    df = pd.read_csv(os.path.join(ROOT, cfg["du_lieu"]), encoding="utf-8-sig")
    df = df.sort_values("ma").reset_index(drop=True)      # sắp xếp ổn định theo id trước khi tách
    df["van_ban"] = [make_text(a, b) for a, b in zip(df["tieu_de"], df["noi_dung"])]
    return df


def predict_with_proba(model, text, pos="lua_dao"):
    """Trả (nhãn, xác suất lớp dương, độ tin cậy của nhãn dự đoán). Kiểm tra ánh xạ lớp."""
    classes = list(model.classes_)
    p = model.predict_proba([text])[0]
    p_pos = float(p[classes.index(pos)])
    label = classes[int(p.argmax())] if len(classes) > 1 else classes[0]
    return label, p_pos, float(max(p))


def metrics_binary(y_true, y_pred, pos="lua_dao"):
    y_true, y_pred = list(y_true), list(y_pred)
    tp = sum(t == pos and p == pos for t, p in zip(y_true, y_pred))
    fp = sum(t != pos and p == pos for t, p in zip(y_true, y_pred))
    fn = sum(t == pos and p != pos for t, p in zip(y_true, y_pred))
    tn = len(y_true) - tp - fp - fn
    prec = tp / (tp + fp) if tp + fp else None       # không có dự đoán dương -> không xác định
    rec = tp / (tp + fn) if tp + fn else None
    f1 = (2 * prec * rec / (prec + rec)) if prec is not None and rec is not None and (prec + rec) else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": len(y_true),
            "precision": prec, "recall": rec, "f1": f1,
            "accuracy": (tp + tn) / len(y_true) if y_true else None}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def env_versions():
    import importlib.metadata as md
    out = {"python": sys.version.split()[0]}
    for p in ["scikit-learn", "pandas", "numpy", "underthesea", "flask", "PyYAML", "tldextract"]:
        try:
            out[p] = md.version(p)
        except Exception:
            out[p] = None
    return out


def git_commit():
    import subprocess
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return (r.stdout.strip() or None) + (" (có thay đổi chưa commit)" if dirty else "")
    except Exception:
        return None


def dump_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
