# Lịch sử thay đổi

## Chưa phát hành

### 2026-11-30 — Phase 4

- Đồng bộ kiểu chữ tiếng Việt, màu nền, màu nút và màu cảnh báo trên toàn bộ giao diện desktop.
- Cập nhật giao diện workspace với thanh bên cố định, tìm và tạo nhanh, Tổng quan tương tác và bố cục thu gọn.
- Thêm công việc, checklist, phụ thuộc, mẫu, bảng và Kanban.
- Thêm theo dõi kết quả và đôn đốc, lịch công tác nhiều khoảng xem và ngoại lệ lịch lặp.
- Thêm nhật ký hợp nhất, đính chính và xuất CSV theo hồ sơ.
- Nâng schema lên `0004_work_management` qua checkpoint đã xác minh.

### 2026-11-30 — Phase 3

- Thêm quản lý nhiều thời hạn mỗi hồ sơ, xác nhận, gia hạn, điều chỉnh và lưu lịch sử.
- Thêm phiên bản quy tắc, kiểm chứng và thu hồi, cùng cảnh báo theo ngưỡng, hoãn và quét bù.
- Nâng schema lên `0003_deadline_management` với bản sao lưu đã xác minh trước migration.

### 2026-11-30 — Phase 2

- Bỏ ô nhập khóa công khai khi thiết lập workspace. Ứng dụng tự tạo khóa và cho xem khóa phục hồi sau khi xác nhận lại mật khẩu.
- Cho phép thiết lập workspace trong thư mục đã có tệp. Chặn tạo khi trùng tên `vault` và giữ nguyên các tệp hiện có.
- Hiển thị lỗi cụ thể khi khóa phục hồi sai định dạng, thư mục chưa tồn tại hoặc Windows từ chối truy cập.
- Thêm danh mục hồ sơ, tạo và chỉnh sửa, tìm tiếng Việt có dấu hoặc không dấu, lọc và phân trang.
- Thêm chi tiết, ghi chú, lịch sử, chuyển trạng thái, ghim, lưu trữ và khôi phục.
- Thêm migration `0002_case_management` có bản sao lưu đã xác minh trước khi nâng cấp workspace Phase 1.

### 2026-11-30 — Phase 1

- Thêm ứng dụng desktop Phase 1, xác thực và khóa phiên, SQLCipher, migration khởi tạo, audit và log cục bộ.
- Thêm sao lưu age có kiểm tra SHA-256 và phục hồi đổi khóa vào thư mục mới.
- Thêm kiểm thử giả lập và đóng gói Windows one-folder.

### 2026-11-30 — Phase 0

- Khảo sát repository mới, đề xuất phạm vi MVP và thiết kế kiến trúc desktop offline.
- Thiết kế ERD, luồng hồ sơ, quản lý thời hạn, giao diện, bảo mật và sao lưu.
- Thiết lập kế hoạch kiểm thử và tiêu chí nghiệm thu cho Phase 0–7.
