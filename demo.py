"""Run real SQLite demo with synthetic fixtures. No original file is modified."""
import csv,io,json,platform
from datetime import datetime,timezone
from pathlib import Path
from storage import Store,InputError

ROOT=Path(__file__).resolve().parent
def record(ma,body):return dict(ma=ma,loai='email',tieu_de='Kiểm thử giả lập',noi_dung=body,nhan='thuong',nguoi_gan='terminal_demo',nguon='tai_dung_gia_lap')
def csv_text(rows):
    s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);return s.getvalue()
def main():
    when=datetime.now(timezone.utc);folder=ROOT/'evidence'/('demo-'+when.strftime('%Y%m%dT%H%M%S%fZ'));folder.mkdir(parents=True)
    store=Store(folder/'demo.sqlite3');results=[]
    for r in [record('DEMO-E001','Thông báo hội thảo giả lập ở phòng A101.'),dict(ma='DEMO-U001',loai='url',url='https://example.org/demo',nhan='thuong',nguoi_gan='terminal_demo',nguon='gia_lap')]:
        before=store.count();store.add(r);actual=Store(store.path).get(r['ma']);matches=all(actual[k]==v for k,v in r.items());assert matches
        results.append(dict(ma=r['ma'],before=before,after=store.count(),read_after_reopen_matches=matches))
    cases=json.loads((ROOT/'fixtures/sensitive_cases.json').read_text(encoding='utf-8'));checks=[]
    for case in cases['cases']:
        ma=case['id'];allow=case['expected']=='cho_luu';before=store.count()
        try:store.add(record(ma,case['text']));accepted=True;codes=[]
        except InputError as e:accepted=False;codes=e.violations
        after=store.count();exists=store.get(ma) is not None
        assert accepted==allow and exists==allow and after==before+int(allow)
        batch=Store(folder/(ma+'_batch.sqlite3'));batch_before=batch.count()
        try:count=batch.import_csv(csv_text([record('VALID-'+ma,'Mẫu giả lập không chứa bí mật.'),record(ma,case['text'])]));batch_accepted=True
        except InputError:count=0;batch_accepted=False
        batch_after=batch.count();assert batch_accepted==allow and batch_after==(2 if allow else 0)
        checks.append(dict(id=ma,passed=True,expected=case['expected'],single=dict(accepted=accepted,before=before,after=after,present=exists,codes=codes),csv=dict(accepted=batch_accepted,before=batch_before,after=batch_after,inserted=count)))
    report=dict(status='passed',generated_at_utc=when.isoformat(),python=platform.python_version(),platform=platform.platform(),all_data_synthetic=True,fixture_origin=cases['origin'],otp_enabled=True,FR01=results,FR02=checks,demo_database=str((folder/'demo.sqlite3').relative_to(ROOT)),evidence_directory=str(folder.relative_to(ROOT)))
    raw=json.dumps(report,ensure_ascii=False,indent=2);(folder/'result.json').write_text(raw,encoding='utf-8');(ROOT/'evidence/demo_latest.json').write_text(raw,encoding='utf-8')
    print(json.dumps({'status':'passed','fr01_cases':len(results),'fr02_cases':len(checks),'evidence':str(folder),'all_data_synthetic':True},ensure_ascii=True));return 0
if __name__=='__main__':raise SystemExit(main())
