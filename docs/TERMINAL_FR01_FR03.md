# M4 FR-01 đến FR-03 chạy trên terminal

Bộ mã Python để nhập và xem email/URL trong SQLite, chặn dữ liệu nhạy cảm trước khi lưu, xuất snapshot có SHA256 và chạy đánh giá ghi đúng tệp quy ước đã dùng. Không có giao diện web hoặc máy chủ.

Cần Python 3.11. Các chức năng dùng thư viện chuẩn, không cần `pip install`. Mở PowerShell tại thư mục đã giải nén; có thể chạy `CHAY_TERMINAL.cmd` để xem trợ giúp.

## Bắt đầu

```powershell
python main.py --help
python main.py init
```

Kho mặc định là `data/m4.sqlite3`. Muốn dùng kho khác, đặt `--db` **trước tên lệnh**:

```powershell
python main.py --db data/demo.sqlite3 init
```

## FR-01 Nhập và xem mẫu

Nhập tương tác; chương trình hỏi các giá trị bắt buộc còn thiếu:

```powershell
python main.py add-email
python main.py add-url
```

Khi nhập nội dung email nhiều dòng, gõ dấu `.` riêng một dòng để kết thúc. Không biết ngày gán thì để trống; ngày nhập không thay thế ngày gán cũ.

Ví dụ hoàn toàn giả lập:

```powershell
python main.py add-email --id E001 --subject "Hoi thao gia lap" --body "Hoi thao tai phong A101." --label thuong --annotator "nhom_m4_soan" --source "tu soan gia lap" --template H01
python main.py add-url --id U001 --url "https://example.org/demo" --label thuong --annotator "nhom_m4_soan" --source "tu soan gia lap" --group UG-example
python main.py list --limit 50 --offset 0
python main.py show E001
```

Với email dài, lưu nội dung thành UTF-8 rồi thay `--body` bằng `--body-file noi_dung.txt`. Có thể thêm `--date 2026-11-26` khi đó là ngày gán thực tế. Mã trùng bị từ chối, không ghi đè mẫu cũ.

Ba giá trị nhãn: `lua_dao`, `thuong`, `khong_chac`. Nhãn chưa chắc được lưu để chờ rà soát, không tự đổi thành mẫu thường.

## Nhập CSV

Có thể chạy ngay với hai tệp giả lập đã kèm trong gói; mỗi tệp chỉ có một mẫu `thuong`:

```powershell
python main.py import-csv fixtures/email_demo.csv
python main.py import-csv fixtures/url_demo.csv
python main.py list
```

Chỉ nhập mỗi tệp một lần vào cùng kho; nhập lại cùng mã sẽ bị từ chối. Khi dùng bộ mẫu của bạn, thay đường dẫn tương ứng:

```powershell
python main.py import-csv "DUONG_DAN/email_mau.csv"
python main.py import-csv "DUONG_DAN/url_mau.csv"
```

CSV cần UTF-8, có dòng tiêu đề đúng và các trường nhãn, người gán, nội dung tương ứng. Bộ đọc hỗ trợ ô có dấu phẩy và xuống dòng trong dấu ngoặc kép. Tham khảo các tệp trong `fixtures/` và trợ giúp lệnh.

Các trường kho: `ma`, `loai`, `tieu_de`, `noi_dung`, `url`, `nhan`, `nguoi_gan`, `nguon`, `ma_khuon_mau`, `ma_nhom`, `ngay_gan`. Giữ người gán và nguồn gốc ban đầu. CSV của bộ mẫu có thể thiếu một số trường tùy chọn; không tự điền ngày gán cũ.

## FR-02 Chặn trước khi lưu

Nhập tương tác, nhập qua tham số và nhập CSV đều gọi cùng bộ kiểm tra trong `storage.py`:

- Từ chối dãy số liền từ 12 chữ số và từ khóa mật khẩu có giá trị theo cú pháp gán.
- Luật OTP sáu số có ngữ cảnh đang bật.
- Câu cảnh báo không có giá trị bí mật, ví dụ “không bao giờ cung cấp mật khẩu”, không tự bị chặn.
- CSV có một dòng lỗi thì toàn bộ lô không được lưu. Mã trùng cũng làm hủy toàn bộ giao dịch.

Thông báo lỗi không chép lại chuỗi bí mật bị chặn. Đây là bộ luật phục vụ yêu cầu đề tài, không bảo đảm nhận ra mọi loại thông tin nhạy cảm. Các ví dụ và ca thử kèm gói đều là dữ liệu giả lập.

## Snapshot để bàn giao teammate

```powershell
python main.py snapshot --directory exports/v1 --version dev-1.0 --rules docs/QUY_UOC_NHAN.md
```

Lệnh tạo `email_snapshot.csv`, `url_snapshot.csv`, bản sao `QUY_UOC_NHAN.md` và `manifest.json` trong `exports/v1`. Manifest có số mẫu, nhóm, danh sách mã và SHA256. Thư mục snapshot phải chưa tồn tại để tránh sửa âm thầm bản đã bàn giao. Mẫu `khong_chac` không xuất vào dữ liệu đánh giá chính; manifest ghi các mã bị loại. Không tự dựng ngày hoặc nguồn chưa biết.

## FR-03 Quy ước và đánh giá có truy vết

Tệp chuẩn: `docs/QUY_UOC_NHAN.md`. `evaluate.py` đọc hợp đồng nhãn trong chính tệp được chỉ định và ghi tên, đường dẫn, phiên bản, SHA256 của quy ước, dữ liệu và mô hình vào kết quả.

```powershell
python evaluate.py --email exports/v1/email_snapshot.csv --url exports/v1/url_snapshot.csv --rules exports/v1/QUY_UOC_NHAN.md --models-dir models --output reports/metrics_demo.json
```

Ví dụ trên chạy sau bước nhập mẫu và tạo snapshot. Nếu chỉ dùng hai fixture kèm gói thì dữ liệu chỉ có nhãn thường; kết quả chỉ minh họa luồng đọc tệp và ghi truy vết, không đủ để đánh giá khả năng phát hiện lừa đảo. Với dữ liệu riêng, có thể thay hai đường dẫn CSV và quy ước tương ứng.

Hai mô hình JSON đã có nằm trong `models/`: HistGradientBoosting cho URL và TF-IDF kết hợp Logistic Regression cho email. Lệnh này đánh giá các mẫu được cung cấp, **không huấn luyện lại, không tạo tập giữ lại mới và chưa thực hiện FR-04 đến FR-08**. Điểm trên toàn bộ bộ mẫu không phải benchmark độc lập. Nhãn ngoài hợp đồng, gồm `khong_chac`, bị từ chối khi đánh giá.

Tệp `docs/HOP_DONG_TEAMMATE.md` mô tả cách teammate dùng snapshot và thông tin quy ước trong lệnh huấn luyện–đánh giá chung.

## Chạy kiểm thử và minh chứng

```powershell
python demo.py
python -m unittest discover -s tests -v
```

`demo.py` tạo kho giả lập riêng tại `evidence/demo-<thoi_diem>/demo.sqlite3`, kiểm tra nhập/đọc lại, từ chối trước khi ghi và cập nhật `evidence/demo_latest.json`. Kho đang dùng không bị thay đổi bởi demo. Thư mục evidence và SQLite không được đóng gói sẵn; chúng được tạo khi bạn chạy demo. Xem kết quả chạy thật trong JSON và đầu ra terminal; không dùng số dự kiến làm kết quả kiểm thử. Tệp `KIEM_THU_DA_CHAY.json` kèm gói ghi thông tin phiên kiểm tra đã thực hiện trước bàn giao.

Tệp `kiem_thu_du_lieu_nhay_cam.csv` người dùng cung cấp có tiêu đề phụ và không qua giải mã UTF-8 nghiêm ngặt. Các ca trong `fixtures/` được tái dựng UTF-8 theo mô tả và ghi rõ xuất xứ; không tuyên bố là chạy nguyên byte tệp gốc đã lỗi. S04 gốc phụ thuộc lựa chọn luật OTP; bản này bật luật đó.

Bộ mẫu gốc có 120 email nhưng 110 cặp tiêu đề–nội dung khác nhau. Toàn bộ 40 URL thường nằm trong một nhóm. Cần xử lý các hạn chế này trước khi teammate đánh giá theo nhóm; không tự chia giả nhóm để tạo điểm số đẹp.

## Tệp chính

| Tệp/thư mục | Vai trò |
|---|---|
| `main.py`, `storage.py` | Lệnh terminal, kho SQLite và kiểm tra trước khi ghi |
| `evaluate.py`, `models/` | Đánh giá với hai mô hình đã có và ghi truy vết |
| `docs/` | Quy ước nhãn và hợp đồng bàn giao |
| `fixtures/`, `tests/`, `demo.py` | Ca giả lập và kiểm thử có thể chạy lại |
| `KIEM_THU_DA_CHAY.json` | Thông tin phiên kiểm tra đã chạy trước bàn giao |
| `data/`, `exports/`, `evidence/` | Dữ liệu phát sinh khi sử dụng và chạy demo |

Gói chỉ chứa mã nguồn, mô hình, tài liệu, fixture nhỏ và kiểm thử. Hai CSV nguồn gồm 200 bản ghi của người dùng không được phân phối lại; dùng đường dẫn tới bản bạn đang có khi cần nhập hoặc đánh giá bộ đó.

Không sửa dữ liệu nguồn hoặc mã của teammate. Bản quy ước là nội dung kỹ thuật có hỗ trợ AI; cần nhóm rà soát trước khi ký nghiệm thu chính thức.

## Ghi nhận nguồn code và mô hình

Hai mô hình JSON được giữ nguyên từ bản M4 trước đó. Cách trích đặc trưng URL tham khảo bộ code PhishVN người dùng cung cấp; giấy phép MIT của phần tham khảo được giữ trong `THIRD_PARTY_LICENSE.txt`. Không coi kết quả mô hình trên bộ mẫu là số liệu đã được tác giả PhishVN xác nhận.
