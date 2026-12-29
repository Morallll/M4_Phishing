# M4 · Phát hiện email và URL lừa đảo tiếng Việt

**MAIL GUARD** là ứng dụng cục bộ của Nhóm 12. Người dùng dán tiêu đề và nội dung email hoặc nhập một URL để nhận dự đoán. Ứng dụng không kết nối hộp thư, không gửi email và không mở địa chỉ đích. Dự đoán không tự ghi vào kho mẫu.

**Bản tích hợp đã có [kho SQLite 498 mẫu](data/m4_498_v3.sqlite3) trên GitHub.** Sau khi clone, bạn có thể khởi động trực tiếp mà không cần sao chép dữ liệu từ ZIP.

## 1. Khởi động trên Windows

Cài Git và Python có trình khởi chạy `py`. Khuyến nghị Python 3.12 để gần với môi trường đánh giá. Nhóm cũng đã chạy `bridge.py` trên Windows với Python 3.14.3. Dùng PowerShell và kết nối Internet trong lần cài thư viện đầu tiên.

### Tải và kiểm tra dự án

Mở PowerShell tại thư mục bạn muốn lưu dự án. Nếu đã có mã nguồn, mở thư mục chứa `app.py` và bỏ qua hai lệnh đầu.

```powershell
git clone https://github.com/Morallll/M4_Phishing.git
Set-Location M4_Phishing
git log -1 --oneline
py --version
Test-Path .\data\m4_498_v3.sqlite3
Test-Path .\models\url-model.json
Test-Path .\requirements.txt
Test-Path .\CHAY_M4.cmd
```

Cả bốn lệnh `Test-Path` cần trả về `True`. Nếu thiếu tệp, kiểm tra thư mục hiện tại và phiên bản đã tải trước khi chạy chương trình. Kho cũ `data/m4.sqlite3` có dữ liệu khác. Không đổi tên kho cũ để thay thế.

### Khởi động máy chủ

```powershell
py -3.12 -m venv .venv
.\CHAY_M4.cmd
```

Nếu máy chỉ có Python 3.14, thay `-3.12` bằng `-3.14`. Các lần sau chỉ cần chạy `.\CHAY_M4.cmd`. Tệp này kiểm tra môi trường ảo, cài thư viện còn thiếu từ [requirements.txt](requirements.txt) và chạy `app.py`.

Mở [MAIL GUARD](http://127.0.0.1:5000) khi máy chủ đã khởi động. Giữ cửa sổ này mở. Nhấn **Ctrl+C** để dừng. Khởi động lại sau khi thay đổi dữ liệu.

### Xác nhận dữ liệu sau khi cài

Mở cửa sổ PowerShell thứ hai tại thư mục gốc dự án.

```powershell
Invoke-RestMethod "http://127.0.0.1:5000/api/info" | Format-List
$py = ".\.venv\Scripts\python.exe"
& $py main.py list --limit 1
```

Với kho gốc, lệnh `list` trả về `total = 498`. API trả về các giá trị sau.

| Mô hình | Email | URL | Huấn luyện | Kiểm thử | Loại do chưa rõ nhãn |
|---|---:|---:|---:|---:|---:|
| E1 | 418 | 80 | 323 | 95 | 0 |

## 2. Sử dụng MAIL GUARD

- **Email** – Nhập đủ tiêu đề và nội dung, sau đó chọn **Kiểm tra email**.
- **URL** – Chọn URL và nhập một địa chỉ. Hệ thống phân tích chuỗi địa chỉ bằng [mô hình URL](models/url-model.json).
- **Dữ liệu nhạy cảm** – Chỉ dùng dữ liệu giả lập. Bộ lọc chặn chuỗi từ 12 chữ số liên tiếp, mật khẩu có giá trị cụ thể và OTP sáu chữ số có ngữ cảnh. Hãy che thông tin nhạy cảm trước khi gửi.

| Thử nghiệm | Tiêu đề | Nội dung giả lập | Kết quả tham chiếu |
|---|---|---|---|
| Thư thường | Thông báo hội thảo | Mời các bạn tham dự hội thảo lúc 8 giờ sáng thứ Sáu tại phòng A101. | Nhãn `thuong`, từ góp phần vào dự đoán và nhận xét của bộ quy tắc |
| Thư đáng ngờ | Khẩn cấp xác minh tài khoản | Tài khoản của bạn sẽ bị khóa trong 24 giờ. Vui lòng đăng nhập ngay tại `http://xac-minh.example` để xác minh tài khoản. | Nhãn `lua_dao` và ba dấu hiệu |
| Bộ lọc | Xác nhận giao dịch | `OTP: 123456` | Từ chối trước khi dự đoán |

API `POST /api/check` nhận JSON gồm `title` và `content` cho email hoặc `url` cho URL. Dữ liệu hợp lệ trả HTTP 200. Mẫu chứa OTP bị chặn trả HTTP 400 với mã `SENSITIVE`. Nhãn thông thường không bảo đảm nội dung an toàn.

## 3. Quản lý mẫu bằng dòng lệnh

Mỗi khi mở PowerShell mới, đặt lại biến `$py`. Ví dụ sau tạo kho thử riêng để tránh thay đổi bộ dữ liệu dùng cho đánh giá.

```powershell
$py = ".\.venv\Scripts\python.exe"
$db = "data/demo_$(Get-Date -Format yyyyMMdd_HHmmssfff).sqlite3"
& $py main.py --db $db import-csv fixtures/email_demo.csv
& $py main.py --db $db show DEMO-EMAIL
& $py main.py --db $db import-csv fixtures/url_demo.csv
& $py main.py --db $db list
```

Đặt `--db` trước tên lệnh. Nếu bỏ tham số này, chương trình dùng kho 498 mẫu. Khi một dòng CSV vi phạm điều kiện nhập, chương trình hủy toàn bộ lô. Xem [quy ước nhãn v1.0](docs/QUY_UOC_NHAN.md) và [hướng dẫn đối chiếu phiếu](docs/FR03_MO_RONG.md). [Tài liệu CLI gốc](docs/TERMINAL_FR01_FR03.md) mô tả phiên bản trước khi tích hợp.

## 4. Kiểm thử và chạy lại đánh giá

Chạy tại thư mục gốc sau khi cài thư viện. Lệnh `bridge.py` chạy hai lượt và yêu cầu thư mục kết quả chưa tồn tại.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py --version
& $py -m unittest discover -s tests -v
& $py -m unittest -v test_s04
$out = "evidence/lan_$(Get-Date -Format yyyyMMdd_HHmmssfff)"
& $py bridge.py --out $out
$r = Get-Content "$out/report.json" -Raw -Encoding utf8 | ConvertFrom-Json
$r | Select-Object model,seed,email,url,train,test
$r.metrics | Format-List
$a = Get-FileHash "$out/run_1.json" -Algorithm SHA256
$b = Get-FileHash "$out/run_2.json" -Algorithm SHA256
$a.Hash -eq $b.Hash
```

`True` cho biết hai tệp kết quả có nội dung giống hệt nhau. Nếu nhận `False`, so sánh danh sách mẫu, dự đoán và độ đo giữa hai lượt. Khi đối chiếu với lần chạy khác, kiểm tra thêm dữ liệu, seed, phiên bản thư viện và cấu hình trong `report.json`.

[Nhật ký kiểm thử đã lưu](evidence/integrated/tests.txt) ghi nhận 67 ca, gồm 66 ca đạt, 0 ca lỗi và 1 ca Flask bị bỏ qua vì môi trường đó thiếu Flask. Khi thiếu SQLite, một số bài kiểm thử có thể dùng dữ liệu tạm. Luôn kiểm tra `total` và `/api/info` để xác nhận đã dùng đủ 498 mẫu.

### Dựng lại trên Linux với Python 3.12

Từ thư mục gốc của bản sao mới, chạy các lệnh sau. Có thể dùng [bộ phiên bản đã kiểm tra](evidence/rebuild/requirements-linux.txt) thay cho `requirements.txt` để đối chiếu đúng môi trường Linux.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest -v test_s04
.venv/bin/python bridge.py --out "evidence/lan_$(date +%s)"
.venv/bin/python app.py --port 5092
```

Mở http://127.0.0.1:5092 và đối chiếu [kết quả trình duyệt](evidence/rebuild/browser.json) cùng [báo cáo E1](evidence/rebuild/report.json).

| Lần kiểm tra | Đạt | Bỏ qua | Bằng chứng |
|---|---:|---:|---|
| Linux ban đầu | 66/67 | 1 | [Nhật ký ban đầu](evidence/integrated/tests.txt) |
| Windows trước bổ sung FR-07 | 67/67 | 0 | [Hai nhóm kiểm thử](evidence/integrated/tests_windows.txt), [tổng kết riêng](evidence/integrated/windows_summary.txt) |
| Linux, môi trường ảo mới có Flask và thêm một ca FR-07 | 68/68 | 0 | [Nhật ký mới](evidence/rebuild/tests_linux.txt) |

## 5. Dữ liệu và kết quả thực nghiệm

| Loại mẫu | Lừa đảo | Thông thường | Tổng |
|---|---:|---:|---:|
| Email | 212 | 206 | 418 |
| URL | 40 | 40 | 80 |
| **Tổng** | **252** | **246** | **498** |

E1 dùng TF-IDF và hồi quy logistic. Với seed 42, chương trình tách 59 khuôn để huấn luyện và giữ lại 15 khuôn để kiểm thử. Hai tập không có khuôn chung. Nhãn dương là `lua_dao`. Mẫu `khong_chac` cần được rà soát riêng.

| Tập kiểm thử E1 | Precision | Recall | F1-score | Accuracy |
|---|---:|---:|---:|---:|
| 95 email | 79,55% | 100% | 88,61% | 90,53% |

Mô hình phát hiện 35/35 thư lừa đảo, phân loại đúng 51/60 thư thường và cảnh báo nhầm 9 thư. Các độ đo này chỉ áp dụng cho tập email giữ lại. Ở ngưỡng 0,2, mô hình URL cảnh báo cả 80 mẫu trong kho và cả 24 mẫu giả lập mới, kể cả toàn bộ địa chỉ thường.

- **Bản tích hợp E1** – [Báo cáo](evidence/integrated/report.json), [lượt 1](evidence/integrated/run_1.json), [lượt 2](evidence/integrated/run_2.json). Môi trường tham chiếu dùng Python 3.12.16, Scikit-learn 1.8.0, pandas 2.2.3, NumPy 2.3.5 và PyYAML 6.0.3.
- **Thử nghiệm E1u trước tích hợp** – [Độ đo trên 30 email](evidence/FR-06/metrics.json) và [báo cáo tái lập](evidence/FR-08/reproducibility_report.json). Muốn thử E1u trên kho hiện tại, cài `underthesea` trong môi trường ảo rồi thêm `--model E1u` vào lệnh `bridge.py` với thư mục đầu ra mới.

## 6. Thành viên và phạm vi chức năng

| Thành viên | Phần việc chính |
|---|---|
| Phan Văn Hoài Linh | FR-01 đến FR-03 – quản lý mẫu, bộ lọc và quy ước nhãn |
| Lê Nguyễn Phước Hậu | FR-04 đến FR-08 – tách tập, phân loại, độ đo, cảnh báo và chạy lại |

| Mã | Chức năng | Tệp đối chiếu |
|---|---|---|
| FR-01 | Nhập và tra cứu mẫu | [Kiểm tra dữ liệu](evidence/FR-01/v2_498/kiem_tra_du_lieu.json) |
| FR-02 | Chặn dữ liệu nhạy cảm | [Kiểm thử OTP](evidence/FR-02/v2_498/test_otp.txt) |
| FR-03 | Quản lý quy ước và đối chiếu nhãn | [Kiểm thử FR-03](evidence/FR-03/v2_498/test_fr03.txt) |
| FR-04 | Chia tập theo khuôn | [Danh sách nhóm](evidence/integrated/report.json) |
| FR-05 | Phân loại mẫu mới | [Kiểm thử tích hợp](tests/test_integration.py) |
| FR-06 | Đánh giá lớp lừa đảo | [Kết quả E1](evidence/integrated/report.json) |
| FR-07 | Hiển thị tối đa ba dấu hiệu | [Xử lý giao diện](static/js/script.js) |
| FR-08 | Đối chiếu hai lần chạy | [Lượt 1](evidence/integrated/run_1.json) và [lượt 2](evidence/integrated/run_2.json) |

## 7. Cấu trúc dự án

| Đường dẫn | Vai trò |
|---|---|
| `CHAY_M4.cmd`, `requirements.txt` | Khởi động trên Windows và cài thư viện |
| `app.py`, `templates/`, `static/` | Máy chủ Flask, API và giao diện |
| `main.py`, `storage.py`, `data/` | Lệnh quản lý mẫu, kiểm tra đầu vào và SQLite |
| `bridge.py`, `config.yaml`, `scripts/`, `models/` | Chuẩn bị dữ liệu, huấn luyện và dự đoán |
| `fixtures/`, `tests/`, `test_s04.py` | Mẫu giả lập và kiểm thử tự động |
| `docs/`, `evidence/` | Tài liệu và bằng chứng thực nghiệm |

## 8. Khắc phục lỗi thường gặp

- **Không tìm thấy Python 3.12** – Chạy `py -0p` để xem các phiên bản đã cài và chọn phiên bản phù hợp khi tạo môi trường ảo.
- **Thiếu Flask hoặc thư viện khác** – Sau khi tạo môi trường ảo, chạy `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` rồi chạy lại `.\CHAY_M4.cmd`.
- **Thiếu `scripts.week05.explain_email`** – Kiểm tra [tệp nguồn](scripts/week05/explain_email.py) và mở đúng thư mục dự án đã clone đầy đủ.
- **Cổng 5000 đang bận** – Chạy `.\.venv\Scripts\python.exe app.py --port 5050` và đổi cổng trong trình duyệt cùng lệnh gọi API. Thêm `--local` để dùng máy chủ HTTP dự phòng.
- **Thư mục kết quả đã tồn tại** – Tạo giá trị `$out` mới trước khi chạy lại. Không cần xóa bằng chứng cũ.

## 9. Giới hạn và hướng phát triển

Các cảnh báo nhầm của E1 tập trung ở hai khuôn K23 và K58. Nhóm cần bổ sung thông báo thanh toán và bảo mật hợp lệ, kiểm tra lại trên các khuôn mới và kiểm tra URL trên dữ liệu thực có nguồn gốc rõ ràng. Với E1, thư thường có thể hiển thị tối đa hai từ hoặc cụm từ có đóng góp dương vào nhãn dự đoán. Giao diện hiển thị riêng nhận xét từ các quy tắc rà soát nội dung.

## 10. Nguồn và giấy phép

Bản tích hợp kết hợp phần quản lý mẫu của Linh với [mã nguồn của Hậu](https://github.com/lnph229/m4-phishing/tree/f73a875) và gói cập nhật của nhóm. Bộ email có 120 mẫu ban đầu và 298 mẫu tự soạn bổ sung. Các mẫu dùng cho học tập, kiểm thử và đánh giá trong phạm vi đồ án.

Xem [thông báo giấy phép MIT của thành phần bên thứ ba](THIRD_PARTY_LICENSE.txt). Đối chiếu 80 cặp URL và nhãn trong SQLite cho kết quả trùng với `data/url_mau.csv` của nhóm. Trường nguồn trong SQLite để trống. [PhishVN](https://github.com/vuthainguyen1602/phishvn) tách giấy phép mã nguồn MIT và dữ liệu CC BY 4.0. Chưa có căn cứ để gán giấy phép dữ liệu đó cho 80 URL của M4.

## Kiểm tra bằng chứng bổ sung

Mở [phiếu tự kiểm](evidence/nghiem_thu.md) và [ma trận truy vết](docs/truy_vet.csv). Chạy tại thư mục gốc sau khi cài thư viện. Đổi tên thư mục đích nếu đã tồn tại.

```powershell
.\.venv\Scripts\python.exe verify_m4.py --out evidence/kiem_lai
```

Đối chiếu với [kết quả gốc](evidence/audit/results/url.json). Tệp agreement.json tính lại Kappa từ hai cột nhãn. storage.json ghi số mẫu trước và sau thử nghiệm FR-02. predictions.csv liệt kê từng dự đoán URL. timing.json chứa các lần đo HTTP trên Flask, thời gian thay đổi tùy máy. Bộ giả lập nằm riêng và không thay đổi 498 mẫu.
