# M4 · Phát hiện email và URL lừa đảo tiếng Việt

Bản tích hợp FR-01 đến FR-08 của Nhóm 12. Phần web dùng chung kho SQLite và bộ lọc FR-02 với phần terminal. Trang MAIL GUARD hỗ trợ kiểm tra email và URL riêng biệt.

## Khởi động bản tích hợp trên Windows

1. Cài Python 3.12 và mở PowerShell tại thư mục gốc của kho.
2. Dùng kho dữ liệu nội bộ của nhóm tại `data/m4_498_v3.sqlite3`. Nếu vừa clone, sao chép tệp này từ gói M4_Linh_Hau_498 của nhóm vào thư mục data. Không đổi tên tệp m4.sqlite3 cũ để thay thế.
3. Chạy các lệnh sau rồi mở http://127.0.0.1:5000 khi máy chủ khởi động. Lần đầu cần mạng để cài thư viện.

```powershell
py -3.12 -m venv .venv
.\CHAY_M4.cmd
```

Giao diện chỉ phục vụ trên máy cục bộ. Không nhập bí mật thật. Bộ lọc chặn OTP sáu chữ số có ngữ cảnh, mật khẩu dạng gán giá trị và chuỗi từ 12 chữ số liên tiếp. Dự đoán không tự ghi vào kho. Khởi động lại sau khi thay đổi dữ liệu. Dừng ứng dụng bằng Ctrl+C.

## Kiểm thử và đánh giá

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py main.py list --limit 5
& $py -m unittest discover -s tests -v
& $py -m unittest -v test_s04
& $py bridge.py --out evidence/lan_moi
```

Thư mục kết quả phải chưa tồn tại. [Kết quả tích hợp](evidence/integrated/report.json) ghi cấu hình, mã băm tệp, quy ước và độ đo. E1 mặc định dùng 323 email huấn luyện và 95 email kiểm tra thuộc 15 khuôn giữ lại. Điểm trên email không áp dụng cho 80 URL. Kênh URL sử dụng models/url-model.json có sẵn. Muốn chạy E1u, cài thêm underthesea và dùng --model E1u với bridge.py.

Mã nguồn tham khảo và tích hợp từ [dự án của Hậu](https://github.com/lnph229/m4-phishing/tree/f73a875), gói cập nhật nội bộ và phần quản lý mẫu của Linh. Bản vá OTP đã tích hợp trực tiếp. [Hướng dẫn CLI gốc](docs/TERMINAL_FR01_FR03.md) mô tả bản trước khi tích hợp, với kho cũ có thể chỉ định rõ --db data/m4.sqlite3.

Khi chưa có kho nội bộ, các bài kiểm thử tích hợp tự tạo dữ liệu giả trong thư mục tạm. Dữ liệu này chỉ dùng để kiểm tra luồng chương trình. Để đánh giá 498 mẫu và mở ứng dụng, cần đặt đúng tệp SQLite theo hướng dẫn ở trên.
