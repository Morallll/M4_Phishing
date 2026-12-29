# Quy ước nhãn email và URL M4

Phiên bản: 1.0
Ngày soạn: 26/11/2026
Trạng thái: bản kỹ thuật có hỗ trợ AI; chưa có xác nhận rà soát độc lập của nhóm hoặc giảng viên.

## Nhãn và trường hợp chưa rõ

`lua_dao` là nhãn dương: nội dung giả mạo hoặc dẫn dụ nhằm chiếm tiền, thông tin đăng nhập hoặc dữ liệu cá nhân. `thuong` là nhãn âm: thông báo hay liên kết có căn cứ nguồn và ngữ cảnh hợp lệ. Không có từ khóa lừa đảo không đồng nghĩa với an toàn.

`khong_chac` là trạng thái chờ xác minh. Kho có thể lưu trạng thái này nhưng không được tự chuyển thành `thuong`. Lệnh đánh giá trong gói từ chối các bản ghi chưa rõ để người dùng xử lý trước; hai mô hình chỉ có hai lớp đầu ra.

Từ khẩn, địa chỉ IP, punycode hay tên miền giống thương hiệu chỉ là dấu hiệu. Email cảnh báo không cung cấp mật khẩu không tự thành lừa đảo. Thư nhắc học phí thật có hạn chót có thể là thông thường khi có căn cứ. Liên kết rút gọn chưa rõ đích để trạng thái chờ; không mở URL mẫu để suy nhãn.

## Nguồn và nhóm

Giữ mã ổn định, nhãn gốc, người gán, nguồn, mã khuôn hoặc nhóm. Không tự thay tác giả nhãn bằng người nhập lại. Ngày nhập không thay ngày gán chưa biết. Email biến thể cùng khuôn giữ cùng `ma_khuon_mau`; URL cùng tên miền đăng ký hoặc chiến dịch đã biết giữ cùng `ma_nhom` khi đánh giá theo mục tiêu đó.

Bộ `email_mau.csv` và `url_mau.csv` do người dùng cung cấp là dữ liệu giả lập. Nhãn của chúng không chứng minh đã xác minh người, tổ chức hoặc hệ thống thật. Các ca kiểm thử dữ liệu nhạy cảm dùng giá trị giả và giữ riêng khỏi tập học máy. Bộ lọc chạy trước mọi đường ghi và không ghi nguyên giá trị bị chặn vào thông báo lỗi.

## Hợp đồng được lệnh đánh giá đọc

Khối JSON sau được `evaluate.py` đọc thật để lấy phiên bản và ánh xạ nhãn. Nhãn ngoài bảng ánh xạ gây lỗi, không tự đổi thành lớp âm.

```json
{
  "version": "1.0",
  "label_mapping": {
    "lua_dao": 1,
    "thuong": 0,
    "phishing": 1,
    "benign": 0
  },
  "unknown_label_policy": "reject"
}
```

## Truy vết và phạm vi nghiệm thu

Lệnh đánh giá ghi tên tệp, đường dẫn, phiên bản và SHA256 từ đúng byte của quy ước đã nạp. Đồng thời ghi tệp dữ liệu, mô hình và hash tương ứng. Thay đổi quy ước hoặc dữ liệu cần có phiên bản hoặc nhật ký, không sửa âm thầm bản đã bàn giao.

Gói terminal này tập trung FR-01 đến FR-03. `evaluate.py` dùng hai mô hình JSON đã có để tính kết quả demo trên tất cả bản ghi được cung cấp, không chia tập hoặc huấn luyện lại. Đây là minh chứng tích hợp FR-03, không phải điểm test độc lập. FR-04 đến FR-08 cần teammate triển khai và kiểm thử riêng; không được xem các độ đo demo là đã hoàn thành các yêu cầu đó.

Bộ mẫu email còn lặp khuôn và URL thường chỉ có một nhóm. Mô hình email có hạn chế dữ liệu mô phỏng và nguồn tạo trùng với nhãn trong bộ huấn luyện cũ; phải ghi rõ giới hạn khi trình bày kết quả.
