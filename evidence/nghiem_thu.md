# M4 · Phiếu tự kiểm của Nhóm 12

Phạm vi gồm 498 mẫu, quy ước 1.0, mã ứng dụng 51b5197 và các phép đo bổ sung. Kết quả tự kiểm chỉ áp dụng cho môi trường và ca thử đã ghi.

| Mã | Tiêu chí | Bằng chứng | Tự kiểm |
|---|---|---|---|
| SRS 4.1-1 | Kho hai nhãn và quy ước | [Kho](../data/m4_498_v3.sqlite3), [quy ước](../docs/QUY_UOC_NHAN.md), [phiên bản và mã băm](integrated/report.json) | Đạt |
| SRS 4.1-2 | Tính lại Precision và Recall | [Lượt 1](integrated/run_1.json), [lượt 2](integrated/run_2.json), [dựng lại](rebuild/report.json) | Đạt trên email |
| SRS 4.1-3 | Hai nhãn email có kết quả và lý do | [Phản hồi hiển thị trên Chromium](rebuild/browser.json) | Đạt |
| SRS 4.1-4 | Chặn số định danh giả lập | [ID_NUMBER, số dòng trước và sau đều là 1](audit/results/storage.json) | Đạt |
| Chung | Dựng lại từ README | [Hướng dẫn](../README.md), [phiên bản](rebuild/requirements-linux.txt), [68 ca Linux](rebuild/tests_linux.txt), [67 ca Windows trước sửa FR-07](integrated/tests_windows.txt) | Đạt trong môi trường ảo mới trên Linux |
| Chung | Truy vết 8 FR và 4 NFR | [12 dòng truy vết](../docs/truy_vet.csv) | Đạt |
| Chung | Không có bí mật, dữ liệu thật hoặc địa chỉ đang vận hành | [Bộ lọc](../storage.py), [cấu hình](../config.yaml), [nguồn URL](../data/url_mau.csv) | Chưa xác nhận toàn kho. Không truy cập địa chỉ để thử hoạt động. |

## Căn cứ đối chiếu

E1 dùng seed 42, học trên 323 thư thuộc 59 khuôn và kiểm tra trên 95 thư thuộc 15 khuôn khác. Hai tệp dự đoán có cùng SHA-256 `3e1c80b557c5b5aa11fc9687a4aa926c93d9a265a7eeafeeb151945e1757a64e`. Precision bằng 35/44 và Recall bằng 35/35. Có 9 cảnh báo nhầm, không bỏ sót thư lừa đảo trong lần thử này.

[Hai cột nhãn](audit/pairs.csv) được ghép theo mã sau khi so khớp tiêu đề và nội dung của 298 cặp. [Kappa](audit/results/agreement.json) bằng 1. Chỉ số đo sự trùng khớp giữa phiếu. Nó không xác minh tính độc lập hay độ chính xác của nhãn. Kho chỉ lưu mã và nhãn.

[24 URL giả lập](../fixtures/url_scenarios.csv) do ChatGPT hỗ trợ tạo sau khi cố định mô hình. Mỗi chủ đề có một địa chỉ tra cứu và một địa chỉ giả định thuộc thư mạo danh. Hai lớp dùng hậu tố khác nhau nên có thể có thiên lệch. Mô hình chỉ nhận chuỗi URL. Không trùng hostname với 80 mẫu trong kho. Chưa đủ dữ liệu để kiểm tra giao với tập huấn luyện gốc hoặc cấp phép phân phối lại 80 mẫu. [Các dự đoán](audit/results/predictions.csv) và [kết quả](audit/results/url.json) cho thấy ngưỡng 0,2 cảnh báo tất cả mẫu ở cả hai tập. Không dùng riêng kết quả này để chặn URL.

[Độ trễ Flask](audit/results/timing.json) gồm 50 quan sát sau 5 lần khởi động cho từng tình huống, đo qua HTTP nội bộ. P95 là quan sát thứ 48 theo thứ tự tăng dần. [Mã chạy lại](../verify_m4.py) không truy cập URL mẫu và dùng kho tạm cho thử nghiệm ghi.
