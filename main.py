"""FR-01/02 terminal commands. No server, browser or network dependencies."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,sys,uuid,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from storage import Store,InputError,FIELDS

ROOT=Path(__file__).resolve().parent
def configure_stdio():
    for stream in (sys.stdin,sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')
def output(value,stream=None):print(json.dumps(value,ensure_ascii=False,indent=2),file=stream or sys.stdout)
def read_utf8(path,max_bytes=2*1024*1024):
    try:
        with Path(path).open('rb') as f:raw=f.read(max_bytes+1)
    except OSError:raise InputError('FILE','Không đọc được tệp đầu vào. Kiểm tra đường dẫn và quyền đọc.')
    if len(raw)>max_bytes:raise InputError('SIZE','Tệp vượt quá giới hạn cho phép.')
    try:return raw.decode('utf-8-sig')
    except UnicodeError:raise InputError('ENCODING','Tệp không phải UTF-8 hợp lệ. Hãy xác minh bảng mã, không tự sửa nội dung hoặc bỏ dấu.')
def prompt_nonempty(value,label):
    if value is not None:return value
    result=input(label+': ').strip()
    if not result:raise InputError('REQUIRED','Thiếu thông tin bắt buộc: '+label)
    return result
def input_record(args):
    record=dict(ma=args.id or '',loai='email' if args.command=='add-email' else 'url',nhan=prompt_nonempty(args.label,'Nhãn (lua_dao/thuong/khong_chac)'),nguoi_gan=prompt_nonempty(args.annotator,'Người gán'),nguon=args.source or '',ngay_gan=args.date or '',ma_khuon_mau=getattr(args,'template','') or '',ma_nhom=getattr(args,'group','') or '')
    if args.command=='add-email':
        record['tieu_de']=prompt_nonempty(args.subject,'Tiêu đề email')
        if args.body_file:body=read_utf8(args.body_file,max_bytes=100000)
        elif args.body is not None:body=args.body
        else:
            print('Nội dung email, nhập nhiều dòng; kết thúc bằng một dòng chỉ có dấu chấm (.):',file=sys.stderr)
            lines=[]
            while True:
                try:line=input()
                except EOFError:break
                if line=='.':break
                lines.append(line)
                if sum(len(s) for s in lines)>20000:raise InputError('SIZE','Email vượt quá 20.000 ký tự.')
            body='\n'.join(lines)
        record.update(noi_dung=body,url='')
    else:record.update(url=prompt_nonempty(args.url,'URL'),tieu_de='',noi_dung='')
    return record

def snapshot(store,directory,version,rules):
    from evaluate import load_rules
    contract,rule_info=load_rules(rules)
    if rules.name.casefold() in ('manifest.json','email_snapshot.csv','url_snapshot.csv'):raise InputError('RULES_NAME','Tên tệp quy ước trùng tên tệp snapshot. Hãy đổi tên quy ước.')
    if not version.strip():raise InputError('VERSION','Cần phiên bản snapshot.')
    directory=directory.resolve()
    if directory.exists():raise InputError('EXISTS','Thư mục snapshot đã tồn tại. Chọn phiên bản/thư mục mới; không ghi đè.')
    all_rows=store.all_samples();rows=[r for r in all_rows if r['nhan'] in ('lua_dao','thuong')];excluded=[r['ma'] for r in all_rows if r['nhan']=='khong_chac']
    if not rows:raise InputError('EMPTY','Kho chưa có mẫu với nhãn lua_dao hoặc thuong để bàn giao.')
    # Capture rule bytes once and verify against the metadata returned by the actual reader.
    rule_bytes=rules.read_bytes()
    if hashlib.sha256(rule_bytes).hexdigest()!=rule_info['sha256']:raise InputError('RULES_CHANGED','Tệp quy ước thay đổi trong lúc xuất. Hãy chạy lại.')
    directory.parent.mkdir(parents=True,exist_ok=True)
    temporary=directory.parent/('.'+directory.name+'.partial-'+uuid.uuid4().hex)
    temporary.mkdir()
    manifest={'snapshot_version':version,'generated_at_utc':datetime.now(timezone.utc).isoformat(),'source':'SQLite samples that passed write validation','rules':rule_info,'excludes_unknown_labels':True,'excluded_ids':excluded,'files':{},'channels':{}}
    # Leave a named partial folder for diagnosis on failure; never remove user directories.
    for channel,name in [('email','email_snapshot.csv'),('url','url_snapshot.csv')]:
        group_key='ma_khuon_mau' if channel=='email' else 'ma_nhom'
        selected=[r for r in rows if r['loai']==channel]
        cols=FIELDS+['created_at','filter_policy_version']
        path=temporary/name
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(selected)
        manifest['files'][name]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'rows':len(selected),'bytes':path.stat().st_size}
        manifest['channels'][channel]={'n':len(selected),'labels':{label:sum(r['nhan']==label for r in selected) for label in ('lua_dao','thuong')},'ids':[r['ma'] for r in selected],'group_column':group_key,'groups':sorted({r[group_key] for r in selected if r[group_key]}),'missing_group_ids':[r['ma'] for r in selected if not r[group_key]],'evaluation_ready_not_verified':True}
    rule_copy=temporary/rules.name;rule_copy.write_bytes(rule_bytes)
    manifest['files'][rules.name]={'sha256':hashlib.sha256(rule_bytes).hexdigest(),'bytes':len(rule_bytes)}
    manifest['limitations']=['Chưa chia train/test hoặc xác nhận đủ nhóm và hai nhãn mỗi phía.','CSV là bản xuất kho, chưa có rà nhãn độc lập; thiếu nguồn/nhóm cần bổ sung.','Dữ liệu thử nghiệm mô phỏng phải được phân biệt khi đưa vào đánh giá.']
    (temporary/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.rename(directory)
    return {'ok':True,'directory':str(directory),'version':version,'exported':len(rows),'excluded_unknown':len(excluded),'manifest':str(directory/'manifest.json')}

def parser():
    ap=argparse.ArgumentParser(description='M4 FR-01 đến FR-03: kho mẫu và quy ước, chỉ chạy terminal.')
    ap.add_argument('--db',type=Path,default=ROOT/'data/m4_498_v3.sqlite3',help='Đường dẫn SQLite; đặt trước tên lệnh.')
    sub=ap.add_subparsers(dest='command')
    sub.add_parser('init',help='Tạo kho rỗng nếu chưa có.')
    for name in ['add-email','add-url']:
        p=sub.add_parser(name,help='Nhập mẫu; thông tin bắt buộc còn thiếu sẽ được hỏi.')
        for flag in ['id','label','annotator','source','date']:p.add_argument('--'+flag)
        if name=='add-email':
            p.add_argument('--subject');body=p.add_mutually_exclusive_group();body.add_argument('--body');body.add_argument('--body-file',type=Path);p.add_argument('--template')
        else:p.add_argument('--url');p.add_argument('--group')
    p=sub.add_parser('list',help='Xem danh sách theo trang.');p.add_argument('--limit',type=int,default=50);p.add_argument('--offset',type=int,default=0)
    p=sub.add_parser('show',help='Xem đủ trường của một mẫu.');p.add_argument('id')
    p=sub.add_parser('import-csv',help='Nhập CSV UTF-8, hủy cả lô nếu có lỗi.');p.add_argument('file',type=Path)
    p=sub.add_parser('snapshot',help='Xuất gói bàn giao bất biến, chưa chia tập.');p.add_argument('--directory',required=True,type=Path);p.add_argument('--version',required=True);p.add_argument('--rules',type=Path,default=ROOT/'docs/QUY_UOC_NHAN.md')
    return ap
def main(argv=None):
    configure_stdio();ap=parser();args=ap.parse_args(argv)
    if not args.command:ap.print_help();return 0
    try:
        # Reading and validating an input file first avoids writing even an empty DB for malformed encoding.
        text=read_utf8(args.file) if args.command=='import-csv' else None
        store=Store(args.db)
        if args.command=='init':result={'ok':True,'database':str(args.db.resolve()),'count':store.count(),'otp_enabled':True}
        elif args.command in ('add-email','add-url'):
            r=store.add(input_record(args));result={'ok':True,'inserted':1,'ma':r['ma'],'count':store.count()}
        elif args.command=='list':result={'ok':True,'total':store.count(),'limit':args.limit,'offset':args.offset,'samples':store.list_page(args.limit,args.offset)}
        elif args.command=='show':
            r=store.get(args.id)
            if r is None:raise InputError('NOT_FOUND','Không tìm thấy mã mẫu trong kho.')
            result={'ok':True,'sample':r}
        elif args.command=='import-csv':result={'ok':True,'inserted':store.import_csv(text),'count':store.count()}
        else:result=snapshot(store,args.directory,args.version,args.rules)
        output(result);return 0
    except InputError as e:output(e.payload(),sys.stderr);return 2
    except (EOFError,KeyboardInterrupt):output({'ok':False,'code':'CANCELLED','message':'Thao tác bị ngắt. Dùng list hoặc show để kiểm tra trạng thái lưu trước khi nhập lại.'},sys.stderr);return 2
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
        output({'ok':False,'code':'OPERATION','message':'Không thực hiện được thao tác. Kiểm tra tệp, quy ước và quyền truy cập.'},sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
