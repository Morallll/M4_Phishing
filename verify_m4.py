"""Offline checks. Run from the project root with the application dependencies."""
import argparse
import csv
import hashlib
import json
import logging
import platform
import sqlite3
import statistics
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter_ns
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError

from werkzeug.serving import make_server
from app import create_app, prepare
from evaluate import load_model, predict_url
from storage import Store, InputError


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(name, obj):
    (out/name).write_text(json.dumps(obj, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")


def check_labels():
    pairs = read("evidence/audit/pairs.csv")
    assert len(pairs) == len({r["ma"] for r in pairs}) == 298
    labels = ["lua_dao", "thuong", "khong_chac"]
    counts = [[sum(r["Linh"] == x and r["Hau"] == y for r in pairs)
               for y in labels] for x in labels]
    n = len(pairs)
    assert sum(map(sum, counts)) == n
    same = sum(row[i] for i, row in enumerate(counts))
    pe = sum(sum(r)*sum(c) for r, c in zip(counts, zip(*counts))) / n**2
    save("agreement.json", dict(n=n, labels=labels, rows="Linh", columns="Hau",
         counts=counts, agree=same, observed=same/n, expected=pe,
         kappa=(same/n-pe)/(1-pe) if pe < 1 else None))


def url_check():
    file = Path("models/url-model.json")
    model, _ = load_model(file, "HistGradientBoostingClassifier")
    known = read("data/url_mau.csv")
    cases = read("fixtures/url_scenarios.csv")
    def hosts(rows):
        return {urlsplit(r["url"]).hostname for r in rows}
    assert not hosts(known) & hosts(cases)
    assert len(hosts(cases)) == len(cases) == 24
    with sqlite3.connect("file:data/m4_498_v3.sqlite3?mode=ro", uri=True) as conn:
        stored = conn.execute("SELECT url,nhan FROM samples WHERE loai='url'").fetchall()
    assert sorted(stored) == sorted((r["url"], r["nhan"]) for r in known)
    result = dict(threshold=model["threshold"], sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    with (out/"predictions.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["set","ma","label","score","prediction"])
        for name, rows in [("inventory",known), ("synthetic",cases)]:
            m = dict(tp=0, fp=0, fn=0, tn=0)
            for r in rows:
                assert r["nhan"] in ("lua_dao","thuong")
                score = predict_url(r["url"], model)
                pred = "lua_dao" if score >= model["threshold"] else "thuong"
                w.writerow([name,r["ma"],r["nhan"],score,pred])
                m[("t" if pred == r["nhan"] else "f")+("p" if pred == "lua_dao" else "n")] += 1
            a,b,c,d = m.values()
            m.update(n=len(rows), precision=a/(a+b) if a+b else None, recall=a/(a+c),
                     f1=2*a/(2*a+b+c), accuracy=(a+d)/len(rows))
            result[name] = m
    save("url.json", result)


def storage_check():
    with TemporaryDirectory() as tmp:
        db = Store(Path(tmp)/"demo.db")
        n = db.import_csv(Path("fixtures/email_demo.csv").read_text(encoding="utf-8-sig"))
        r = db.get("DEMO-EMAIL")
        assert n == db.count() == 1 and r["nhan"] == "thuong"
        try:
            db.add(dict(loai="email",noi_dung="000000000000",nhan="thuong",nguoi_gan="demo"))
        except InputError as e:
            assert "ID_NUMBER" in e.violations and db.count() == 1
            save("storage.json", dict(ma=r["ma"], label=r["nhan"], annotator=r["nguoi_gan"],
                                      before=n, error=e.payload(), after=db.count()))
        else:
            raise RuntimeError("FR-02")


def benchmark():
    samples = json.loads(Path("evidence/rebuild/browser.json").read_text(encoding="utf-8"))["email"]
    cases = [dict(title=r["title"], content=r["content"]) for r in reversed(samples)]
    cases.append(dict(title="Mẫu thử",content="OTP: 123456"))
    info = dict(os=platform.system(),arch=platform.machine(),python=platform.python_version(),
                flask=version("flask"),werkzeug=version("werkzeug"),warmup=5,unit="ms",cases=[])
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    opener = build_opener(ProxyHandler({}))
    service, _ = prepare()
    with make_server("127.0.0.1",0,create_app(service),threaded=True) as srv:
        thread = Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        try:
            for case, expected in zip(cases, ["thuong","lua_dao","SENSITIVE"]):
                times = []
                for i in range(55):
                    req = Request(f"http://127.0.0.1:{srv.server_port}/api/check",
                                  json.dumps(case).encode(), {"Content-Type":"application/json"})
                    start = perf_counter_ns()
                    try:
                        response = opener.open(req,timeout=10)
                    except HTTPError as e:
                        response = e
                    with response:
                        body = response.read()
                        elapsed = (perf_counter_ns()-start)/1e6
                    data = json.loads(body)
                    assert response.status == (400 if expected=="SENSITIVE" else 200)
                    assert data.get("prediction",data.get("code")) == expected
                    if i >= 5:
                        times.append(elapsed)
                info["cases"].append(dict(result=expected,status=response.status,n=len(times),
                    median=statistics.median(times),p95=sorted(times)[47],raw=times))
        finally:
            srv.shutdown()
            thread.join()
    save("timing.json",info)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True,exist_ok=False)
    check_labels()
    url_check()
    storage_check()
    benchmark()
    print("OK",out)
