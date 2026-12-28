# FR-03 — Rà soát và gán nhãn chéo

Áp dụng cho kho SQLite hiện có của M4_Phishing (main 60afb02b9b). Không sửa mẫu gốc, không đổi mô hình, không cần cài thư viện ngoài Python 3.11+.

## 1. Kiểm thử và xuất phiếu

Tại thư mục gốc repository, chạy PowerShell hoặc CMD:

```powershell
python -m unittest discover -s tests -p test_review_fr03.py -v
python review_fr03.py export --db data/m4.sqlite3 --out evidence/FR03_review
```

`quality.json` thống kê số mẫu, phân bố nhãn, các bản ghi trùng nội dung (email chuẩn hóa chữ hoa và khoảng trắng; URL so khớp chuỗi), thiếu nguồn/người gán/nhóm và nhãn chưa chắc. Không tự xóa mẫu hoặc gộp nhóm. Chưa phát hiện đầy đủ mẫu gần trùng hoặc xác minh nguồn thực tế.

## 2. Gán nhãn độc lập

- Linh nhận `linh.csv`, Hậu nhận `hau.csv`; cả hai dùng cùng `docs/QUY_UOC_NHAN.md`. Không gửi `original.csv` hoặc `quality.json` cho người đang rà soát, không xem phiếu của nhau trước khi hoàn tất.
- Mỗi người chỉ điền `nhan_kiem_tra` (`lua_dao`, `thuong`, `khong_chac`) và `ly_do` cho từng mẫu. Không sửa mã, nội dung hay nhóm. Khi thiếu căn cứ xác minh, chọn `khong_chac`; không mở liên kết mẫu, không nhập thông tin cá nhân hoặc mật khẩu thật.
- Nên dùng trình soạn thảo CSV ngoại tuyến hoặc nhập mọi cột dưới dạng văn bản (không thực thi công thức hoặc liên kết trong bảng tính). Không làm mất dấu, xuống dòng hoặc mã khi lưu CSV UTF-8.
- Mỗi người tự xác nhận đã rà soát độc lập, ngày thực hiện và tên người rà soát. Chương trình không xác thực danh tính; không thay phiếu trống bằng nhãn AI rồi ghi là người thật đã gán.

## 3. Đối chiếu và xử lý bất đồng

```powershell
python review_fr03.py compare --folder evidence/FR03_review --out evidence/FR03_result
```

Kết quả gồm `doi_chieu.csv` và `ket_qua.json`: số mẫu, đồng thuận, tỷ lệ đồng thuận, Cohen's kappa (null nếu không xác định), số mẫu cần thảo luận và SHA256 của quy ước/phiếu. Mẫu bất đồng, chưa chắc hoặc khác nhãn gốc phải được thảo luận. Hai người ghi lại mã mẫu, quyết định nhãn cuối cùng, căn cứ, ngày và xác nhận trong nhật ký riêng; chỉ cập nhật kho bằng quy trình được nhóm thống nhất. Không đưa mẫu chưa chắc vào dữ liệu đánh giá chính.

## 4. Nghiệm thu

Sau khi hai người hoàn tất đối chiếu và xác nhận, xử lý các vấn đề chất lượng cần thiết rồi dùng lệnh snapshot sẵn có để bàn giao cho Hậu. Giữ nguyên quy ước và hash đã dùng; nếu đổi quy ước thì tạo phiên bản mới và chạy lại đối chiếu.

Tiến độ chỉ được nâng lên 100% khi có phiếu thực tế, kết quả đối chiếu và xác nhận của hai thành viên. Bộ kiểm thử mới dùng dữ liệu giả lập; không phải bằng chứng hai người đã gán nhãn.
