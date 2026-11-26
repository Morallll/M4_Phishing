# Hợp đồng ghép FR-01 đến FR-03 với teammate

## Phạm vi

Đây là gói Python chạy terminal, không có giao diện web, máy chủ HTTP hoặc yêu cầu kết nối mạng. Kho SQLite và bộ lọc do phần FR-01/FR-02 quản lý; quy ước cùng truy vết tệp do FR-03 quản lý. Teammate tiếp tục FR-04 đến FR-08 trong cùng project khi nhận bản xuất cố định từ kho.

## Schema dữ liệu bàn giao

Các cột chung: `ma`, `loai`, `tieu_de`, `noi_dung`, `url`, `nhan`, `nguoi_gan`, `nguon`, `ma_khuon_mau`, `ma_nhom`, `ngay_gan`.

- `ma` là mã ổn định, duy nhất; `loai` là `email` hoặc `url`.
- Email có tiêu đề và nội dung; URL có trường URL riêng. Không đưa lý do nhãn hoặc người gán vào đặc trưng mô hình.
- `lua_dao` tương ứng 1, `thuong` tương ứng 0. `khong_chac` chờ xác minh, không tự coi là âm.
- Email cùng khuôn giữ cùng nhóm; URL cùng tên miền đăng ký hoặc chiến dịch đã biết cần cùng nhóm.
- Giữ người gán và nguồn ban đầu. Không tự điền lùi ngày gán nếu chưa biết.

Bản bàn giao phải có danh sách ID, phân bố nhãn/nhóm, tên quy ước, phiên bản, hash và nhật ký thay đổi. Ca kiểm thử nhạy cảm được giữ riêng, không trộn vào dữ liệu huấn luyện.

## Dùng FR-03 trong lệnh đánh giá của teammate

`evaluate.py` cung cấp hai hàm có thể tái sử dụng:

```python
from pathlib import Path
from evaluate import load_rules, provenance

rules_path = Path("docs/QUY_UOC_NHAN.md")
contract, rule_info = load_rules(rules_path)
label_mapping = contract["label_mapping"]
data_path = Path("du_lieu_da_khoa.csv")
data_info = provenance(data_path, data_path.read_bytes())
```

Lệnh huấn luyện/đánh giá thật của teammate dùng `label_mapping` để đọc nhãn và ghi `rule_info` cùng `data_info` vào kết quả của chính lần chạy. Phải tính hash trên byte của đúng tệp đã dùng, không ghi cứng tên quy ước hoặc lấy hash của bản khác.

Lệnh demo có sẵn:

```powershell
python evaluate.py --email "DUONG_DAN/email_mau.csv" --url "DUONG_DAN/url_mau.csv" --rules docs/QUY_UOC_NHAN.md --models-dir models --output reports/metrics_demo.json
```

Lệnh này đọc mô hình thật đã xuất trong `models`, không huấn luyện lại, không tạo phép chia mới. Chạy tất cả bản ghi chỉ chứng minh đọc quy ước và ghi truy vết đúng. Không dùng kết quả đó để nghiệm thu FR-04, FR-06 hoặc FR-08.

## Điều kiện để teammate hoàn thiện FR-04 đến FR-08

1. Tách theo nhóm bằng seed đã cấu hình, in số mẫu và nhãn từng phía, kiểm tra không giao nhóm. Bộ URL mẫu hiện chưa đủ điều kiện vì 40 mẫu thường cùng một nhóm; cần bổ sung nhóm độc lập, không đổi mã giả.
2. Huấn luyện HistGradientBoosting cho URL và TF-IDF + Logistic Regression cho email chỉ trên train. TF-IDF không được học từ toàn bộ dữ liệu trước khi chia. Nếu chọn ngưỡng, dùng validation, giữ test cho đánh giá cuối.
3. Kiểm tra dự đoán trên mã mẫu chưa có trong train, tính precision/recall nhãn `lua_dao` trên tập giữ lại và cung cấp tối đa ba dấu hiệu quan sát được kèm kết quả.
4. Chạy lại cùng snapshot, seed, cấu hình và môi trường; so danh sách chia tập và precision/recall. Các thời điểm sinh báo cáo có thể đổi nhưng độ đo phải như cũ.

Hai mô hình JSON hiện có giữ nguyên pipeline của bản đã huấn luyện trước. Nếu teammate đổi schema đặc trưng, TF-IDF hoặc tái huấn luyện thì phải xuất mô hình mới và ghi hash/phiên bản mới; không ghép trọng số cũ với tiền xử lý mới.
