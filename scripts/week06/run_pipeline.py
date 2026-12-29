"""Chạy trọn quy trình email: tách nhóm -> chọn mô hình bằng CV theo nhóm TRONG TRAIN -> đánh giá test một lần.

    py scripts/week06/run_pipeline.py --out results/week06/run_chinh [--save-model models/email_final.pkl]
"""
import argparse
import os
import pickle
import sys

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, LeaveOneGroupOut

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from scripts.common.email_model import (CANDIDATES, CANDIDATE_DESC, ROOT, build_pipeline, dump_json,  # noqa: E402
                                        env_versions, git_commit, load_config, load_emails,
                                        metrics_binary, sha256_file)


def split(df, cfg):
    gss = GroupShuffleSplit(n_splits=1, test_size=cfg["test_size"], random_state=cfg["seed"])
    tr, te = next(gss.split(df, df[cfg["cot_nhan"]], df[cfg["cot_nhom"]]))
    return tr, te


def check_split(df, tr, te, cfg):
    g, y = cfg["cot_nhom"], cfg["cot_nhan"]
    gtr, gte = set(df.iloc[tr][g]), set(df.iloc[te][g])
    assert not (gtr & gte), f"Rò nhóm: {gtr & gte}"
    assert set(df.iloc[tr][y]) == set(df.iloc[te][y]) == {cfg["lop_duong"], cfg["lop_am"]}, "Thiếu nhãn ở một phía"
    key = lambda d: set(zip(d["tieu_de"], d["noi_dung"]))  # noqa: E731
    dup = key(df.iloc[tr]) & key(df.iloc[te])
    assert not dup, f"Trùng nguyên văn giữa train và test: {len(dup)}"
    return sorted(gtr), sorted(gte)


def cv_oof(df_train, name, cfg, url_mode="keep"):
    """Dự đoán out-of-fold gộp bằng leave-one-group-out (mỗi nhóm bị loại lần lượt)."""
    g, y = cfg["cot_nhom"], cfg["cot_nhan"]
    oof = pd.Series(index=df_train.index, dtype=object)
    for a, b in LeaveOneGroupOut().split(df_train, df_train[y], df_train[g]):
        m = build_pipeline(name, cfg, url_mode).fit(df_train.iloc[a]["van_ban"], df_train.iloc[a][y])
        oof.iloc[b] = m.predict(df_train.iloc[b]["van_ban"])
    return oof


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--save-model")
    a = ap.parse_args()
    out = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    os.makedirs(out, exist_ok=True)

    cfg = load_config()
    pos, y, g = cfg["lop_duong"], cfg["cot_nhan"], cfg["cot_nhom"]
    df = load_emails(cfg)
    data_hash = sha256_file(os.path.join(ROOT, cfg["du_lieu"]))
    tr, te = split(df, cfg)
    gtr, gte = check_split(df, tr, te, cfg)
    dtr, dte = df.iloc[tr].copy(), df.iloc[te].copy()

    # ---- FR-04: manifest tách tập
    man = pd.concat([dtr.assign(tap_du_lieu="train"), dte.assign(tap_du_lieu="test")])[
        ["ma", y, g, "tap_du_lieu"]]
    man.to_csv(os.path.join(out, "email_group_split.csv"), index=False, encoding="utf-8-sig")
    summary = {
        "seed": cfg["seed"], "test_size": cfg["test_size"], "tong_mau": len(df),
        "train_mau": len(dtr), "test_mau": len(dte), "train_nhom": gtr, "test_nhom": gte,
        "train_nhan": dtr[y].value_counts().to_dict(), "test_nhan": dte[y].value_counts().to_dict(),
        "giao_nhom_train_test": [], "trung_nguyen_van_train_test": 0,
        "du_nhan_hai_phia": True,
        "ghi_chu": "GroupShuffleSplit tính tỷ lệ theo số nhóm, không bảo đảm đúng 20% dòng. "
                   "Mỗi nhóm trong bộ mẫu chỉ có một nhãn.",
        "sha256_email_mau_csv": data_hash,
        "train_ids": dtr["ma"].tolist(), "test_ids": dte["ma"].tolist(),
        "phien_ban": env_versions(), "git_commit": git_commit(),
    }
    dump_json(summary, os.path.join(out, "split_manifest.json"))

    # ---- Chọn mô hình: CHỈ dùng train
    rows, bygroup = [], []
    for name in CANDIDATES:
        oof = cv_oof(dtr, name, cfg)
        m = metrics_binary(dtr[y], oof, pos)
        rows.append({"mo_hinh": name, "mo_ta": CANDIDATE_DESC[name], **m})
        for grp, sub in dtr.groupby(g):
            bygroup.append({"mo_hinh": name, "nhom": grp, "nhan": sub[y].iloc[0], "so_mau": len(sub),
                            "so_dung": int((oof.loc[sub.index] == sub[y]).sum())})
    pd.DataFrame(bygroup).to_csv(os.path.join(out, "cv_theo_nhom.csv"), index=False, encoding="utf-8-sig")
    cv = pd.DataFrame(rows)
    cv.to_csv(os.path.join(out, "cv_selection.csv"), index=False, encoding="utf-8-sig")
    cand = cv[cv["mo_hinh"] != "E0"].copy()
    cand["f1_sort"] = cand["f1"].fillna(-1)
    best_f1 = cand["f1_sort"].max()
    chosen = [n for n in CANDIDATES if n in set(cand[cand["f1_sort"] == best_f1]["mo_hinh"])][0]  # hòa -> đơn giản hơn
    dump_json({"tieu_chi": cfg["chon_mo_hinh"], "da_chon": chosen, "mo_ta": CANDIDATE_DESC[chosen],
               "f1_cv": float(best_f1), "so_nhom_train": len(gtr)},
              os.path.join(out, "cv_selection.json"))

    # ---- FR-05/06: huấn luyện trên train, đánh giá test MỘT lần
    final = build_pipeline(chosen, cfg).fit(dtr["van_ban"], dtr[y])
    classes = list(final.classes_)
    proba = final.predict_proba(dte["van_ban"])
    pred = final.predict(dte["van_ban"])
    preds = pd.DataFrame({"ma": dte["ma"].values, g: dte[g].values, "nhan_that": dte[y].values,
                          "nhan_du_doan": pred, "p_lua_dao": proba[:, classes.index(pos)]})
    preds["dung"] = preds["nhan_that"] == preds["nhan_du_doan"]
    preds.to_csv(os.path.join(out, "predictions.csv"), index=False, encoding="utf-8-sig")
    m = metrics_binary(dte[y], pred, pos)
    metrics = {"mo_hinh": chosen, "mo_ta": CANDIDATE_DESC[chosen], "lop_duong": pos,
               "thu_tu_lop_model": classes, "nguong": cfg["mo_hinh"]["nguong"],
               "so_mau_test": m["n"], "so_nhom_test": len(gte),
               "support": dte[y].value_counts().to_dict(),
               "precision_lua_dao": m["precision"], "recall_lua_dao": m["recall"], "f1_lua_dao": m["f1"],
               "accuracy": m["accuracy"],
               "confusion_matrix": {"nhan": [pos, cfg["lop_am"]], "hang_la_nhan_that": [[m["tp"], m["fn"]], [m["fp"], m["tn"]]]},
               "ghi_chu": "precision/recall = None nghĩa là không xác định (mẫu số bằng 0)."}
    dump_json(metrics, os.path.join(out, "metrics.json"))
    pd.DataFrame([[m["tp"], m["fn"]], [m["fp"], m["tn"]]], index=["That_lua_dao", "That_thuong"],
                 columns=["Doan_lua_dao", "Doan_thuong"]).to_csv(
        os.path.join(out, "confusion_matrix.csv"), encoding="utf-8-sig")
    with open(os.path.join(out, "classification_report.txt"), "w", encoding="utf-8") as f:
        from sklearn.metrics import classification_report
        f.write(classification_report(dte[y], pred, labels=[pos, cfg["lop_am"]], zero_division=0))

    # ---- Bảng tham chiếu (SAU khi đã chọn): mọi mô hình + RQ2 trên test. Không dùng để chọn.
    ref = []
    variants = [(n, "keep") for n in CANDIDATES] + [(chosen, "mask_host"), (chosen, "drop_url")]
    for n, um in variants:
        mdl = build_pipeline(n, cfg, um).fit(dtr["van_ban"], dtr[y])
        mm = metrics_binary(dte[y], mdl.predict(dte["van_ban"]), pos)
        oof = cv_oof(dtr, n, cfg, um) if um != "keep" else None
        mc = metrics_binary(dtr[y], oof, pos) if oof is not None else cv[cv["mo_hinh"] == n].iloc[0].to_dict()
        ref.append({"mo_hinh": n, "xu_ly_url": um, "cv_precision": mc["precision"], "cv_recall": mc["recall"],
                    "cv_f1": mc["f1"], "test_precision": mm["precision"], "test_recall": mm["recall"],
                    "test_f1": mm["f1"], "test_tp": mm["tp"], "test_fp": mm["fp"], "test_fn": mm["fn"], "test_tn": mm["tn"]})
    pd.DataFrame(ref).to_csv(os.path.join(out, "bang_tham_chieu_E0_E3.csv"), index=False, encoding="utf-8-sig")

    if a.save_model:
        p = a.save_model if os.path.isabs(a.save_model) else os.path.join(ROOT, a.save_model)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            pickle.dump(final, f)
        print("Đã lưu mô hình:", p)

    print(f"Train {len(dtr)} ({dtr[y].value_counts().to_dict()}), test {len(dte)} ({dte[y].value_counts().to_dict()})")
    print("Nhóm test:", gte, "| Nhóm train:", gtr)
    print(cv[["mo_hinh", "precision", "recall", "f1"]].to_string(index=False))
    print("Đã chọn (CV trong train):", chosen)
    print("TEST:", {k: metrics[k] for k in ["precision_lua_dao", "recall_lua_dao", "f1_lua_dao", "accuracy"]}, m)


if __name__ == "__main__":
    main()
