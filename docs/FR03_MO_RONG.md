# FR-03 | Đối chiếu 298 email tuần 6

Chạy ở thư mục có review_fr03.py bằng Python 3.11. Bản mở rộng dùng thư viện chuẩn và giữ nguyên quy trình SQLite cũ. Dùng bản đề xuất v1.0 cho lần kiểm tra này. Khi nhóm duyệt bản chính thức, thêm tham số --rules docs/QUY_UOC_NHAN.md và kiểm tra lại cả hai phiếu theo cùng quy ước.

## Kiểm tra phiếu Linh

Từ gói tuần 6, chép email_ung_vien_mo_rong.csv vào gan_nhan và QUY_UOC_NHAN_DE_XUAT_v1.0.md vào docs. Đặt phiếu Linh đã điền ở gan_nhan/phieu_Linh_mo_rong.csv. Tránh giải nén đè phiếu đã điền bằng phiếu trống.

~~~powershell
python -m unittest discover -s tests -p "test*fr03*.py" -v
python -X utf8 fr03_mo_rong.py --out evidence/FR03_Linh
~~~

Đọc ket_qua.json trong thư mục đầu ra. Chọn thư mục mới cho mỗi lần chạy để giữ kết quả trước đó. Lệnh này không đọc phiếu Hậu.

## Đối chiếu khi đã nhận phiếu Hậu

Đặt phiếu đã điền của Hậu ở gan_nhan/phieu_Hau_mo_rong.csv. Giữ nguyên tiêu đề cột và nội dung email. Mỗi dòng khong_chac cần lý do.

~~~powershell
python -X utf8 fr03_mo_rong.py --doi-chieu --out evidence/FR03_doi_chieu
~~~

Lưu ket_qua.json trước khi chốt. Cohen’s Kappa tính trên ba nhãn, gồm khong_chac. Giá trị null nghĩa là Kappa không xác định khi cả hai cùng dùng một nhãn duy nhất. Phiếu Linh có AI hỗ trợ, cần ghi rõ khi báo cáo mức đồng thuận.

Mở doi_chieu_mo_rong.csv trong thư mục đầu ra. Hai người điền nhan_chot cho các dòng bất đồng. Giữ bản trước và sau khi chốt riêng. Không dùng lại bước tạo đối chiếu của tuần 6 trên tệp đã chốt vì có thể ghi đè. Khi hợp nhất, kiểm tra dòng gán nguoi_gan trong hop_nhat_nhan.py để phản ánh đúng việc AI hỗ trợ. Loại khong_chac khỏi train/test. Cần có data/mau_goc/email_mau.csv chứa 120 email ban đầu.

Chỉ đưa mã nguồn, kiểm thử và hướng dẫn lên Git. Không đưa phiếu cá nhân hoặc kho SQLite vào commit này.
