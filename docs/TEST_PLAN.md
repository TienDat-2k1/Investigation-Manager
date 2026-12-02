# Kế hoạch kiểm thử

## Cập nhật giao diện Phase 4

34/34 ca pytest đạt. Kiểm thử giao diện với workspace giả lập xác minh dữ liệu Tổng quan, đường dẫn từ KPI đến danh sách đã lọc, tìm và tạo hồ sơ, cùng việc dọn nội dung khi khóa ứng dụng. Bố cục của Qt Windows được đối chiếu bằng ảnh chụp ở chiều rộng 1180 và 738 điểm logic. [Trạng thái dự án](PROJECT_STATUS.md)

## Kết quả Phase 4

Trên Windows 11 x64, 33/33 ca pytest đạt. Các ca bổ sung dùng dữ liệu giả lập để xác minh phụ thuộc và checklist, tiến độ, mẫu, đôn đốc và thời hạn tham chiếu, ngoại lệ lịch, nhật ký có đính chính, CSV và nâng cấp Phase 3 có checkpoint. [Trạng thái dự án](PROJECT_STATUS.md)

## Kết quả Phase 3

Trên Windows 11 x64, 27/27 ca pytest đã đạt. Các ca mới dùng hồ sơ và quy tắc giả lập để kiểm tra tính giờ, ngày, tháng, năm, xác nhận trên giao diện, gia hạn, quy tắc chồng lấn và thu hồi, cảnh báo hoãn và chống trùng, watermark đồng hồ và checkpoint trước khi nâng schema. [Giới hạn đã ghi nhận](PROJECT_STATUS.md)

## Kết quả Phase 2

Trên Windows 11 x64, 18/18 ca pytest đạt. Đã thử luồng tạo hồ sơ qua Qt, tìm tiếng Việt, phân trang, chuyển trạng thái, lưu trữ, khôi phục và migration Phase 1. Ca mô phỏng lỗi xác minh backup ngăn migration. Ca mô phỏng lỗi sau khi tạo bảng hoàn tác schema và giữ checkpoint. Smoke test EXE tạo, sao lưu, phục hồi và tìm lại hồ sơ giả lập, trả mã 0. [Trạng thái và giới hạn](PROJECT_STATUS.md)

## Kết quả Phase 1

Trên Windows 11 x64 build 26200, 8/8 ca pytest đạt và smoke test của EXE PyInstaller trả mã 0. Kiểm thử dùng dữ liệu, đường dẫn và khóa giả lập. Kiểm tra máy sạch ngoại tuyến, phục hồi khác máy/tài khoản và khóa phiên Windows thực tế tiếp tục theo lộ trình. [Trạng thái và phiên bản môi trường](PROJECT_STATUS.md)

Dữ liệu, tài khoản, khóa, tài liệu và đường dẫn kiểm thử là giả lập. Dự kiến dùng pytest cho unit/integration, kiểm thử UI Qt và kiểm tra thủ công có checklist trên máy sạch. Ghi phiên bản Python, Qt, SQLCipher và Windows, kịch bản, ngày chạy, kết quả và cách tái hiện. Ưu tiên thời hạn và phục hồi.

| Phạm vi | Ca trọng yếu dự kiến |
| --- | --- |
| Hồ sơ/tìm kiếm | Tạo, sửa, trùng mã, ngày sai, trạng thái và lý do, archive/restore, lịch sử, đối chiếu có dấu/không dấu và đ/Đ, tìm nhóm/priority và sắp theo mốc. |
| Deadline Engine | Theo giờ, phút sát biên, ngày lịch và giờ chốt, 31/01 sang tháng ngắn, 29/02 sang năm thường, giờ mơ hồ, lịch nghỉ thiếu và phạm vi hiệu lực. |
| Mốc/quy tắc | Xác nhận, gia hạn, hai thao tác cùng phiên bản, điều chỉnh, thay đổi/thu hồi quy tắc, nhập tay, tạm dừng/phục hồi theo căn cứ, chờ kết quả giữ nguyên mốc. |
| Thông báo | Đến hạn/quá hạn, mở lại sau khi bỏ lỡ, đọc/xử lý/hoãn, chống trùng, mốc thay thế, resume và đổi đồng hồ tiến/lùi. Không hiện nội dung hồ sơ trên lock screen. |
| Bảo mật | Sai mật khẩu, giới hạn qua khởi động lại, lock khi worker hoạt động, từ chối quyền xuất, DPAPI khác người dùng, DB sai khóa, tệp đính kèm sai định dạng, kiểm tra đường dẫn và log. |
| Backup/migration | Snapshot khi có ghi, archive thiếu hoặc thay tệp, manifest/revision lỗi, thiếu dung lượng, sai khóa, lỗi giữa chừng, mở lại sau sự cố, restore sang máy mới, giữ checkpoint tốt sau khi migration lỗi. |
| Công việc/lịch | Phụ thuộc vòng, checklist và mẫu, chuyển trạng thái, ngày dự kiến/hạn bắt buộc/đôn đốc, lặp và ngoại lệ lịch, sự kiện lịch không ghi đè thời hạn. |
| Tài liệu/xuất | Mất đường dẫn, hash đổi, phiên bản, đính kèm quanh thời điểm backup, ẩn danh, tổng hợp không trùng, kiểm thử Excel/Word/CSV và ô có công thức từ dữ liệu người dùng. |
| Triển khai/UI | Offline sạch, no-Python, tài khoản chuẩn, Windows 10/11 đã chọn, Full HD/1366 × 768 ở 100/125/150%, phím tắt, chủ đề, installer nếu có, cập nhật và gỡ. |

## Đo hiệu năng

Dữ liệu sinh gồm 10.000 hồ sơ và tối thiểu 100.000 bản ghi ở mỗi nhóm công việc, thời hạn và timeline. Đo p50/p95 cho mở Dashboard, lọc, tìm và phân trang. Ghi thời gian backup/restore, RAM đỉnh, dung lượng và thời gian UI bị chặn. Mục tiêu đề xuất trên máy chuẩn cần xác nhận là p95 dưới 500 ms cho trang danh sách đã nạp và dưới 2 giây cho Dashboard sau xác thực. Chốt cấu hình tham chiếu, điều kiện nóng/lạnh và ngưỡng RPO/RTO trước nghiệm thu. Phase 0 chưa có số đo.
