# Lộ trình và tiêu chí nghiệm thu

Các mốc cần đạt theo thứ tự dưới đây. MVP kết thúc sau Phase 3. Phát hành để dùng nghiệp vụ chỉ được xem xét sau Phase 7.

| Giai đoạn | Phạm vi | Tiêu chí nghiệm thu |
| --- | --- | --- |
| 0 — Phân tích và kiến trúc | Khảo sát, phạm vi, mô hình, ERD, UI, thiết kế thời hạn, bảo mật, sao lưu và kiểm thử | Rà soát tài liệu và liên kết. Người dùng xác nhận kiến trúc, nơi lưu, bảo mật và MVP trước khi viết mã Phase 1. |
| 1 — Nền tảng | Khung Python/Qt, migration, repository, đăng nhập/khóa, lưu cục bộ, audit/log, backup/restore DB và cấu hình | Khởi động bằng tài khoản chuẩn, mở DB mã hóa với đúng driver, lỗi sai khóa an toàn, schema nâng cấp có checkpoint, phục hồi dữ liệu giả lập trên Windows đích. |
| 2 — Hồ sơ | Danh mục, CRUD giữ lịch sử, lưu trữ/khôi phục, chi tiết, lọc và tìm | Tạo/sửa/trùng mã/chuyển trạng thái/lưu trữ/khôi phục đúng qua UI. Tìm có dấu và không dấu. Audit và kết quả nhất quán sau khởi động lại. |
| 3 — Thời hạn | Mốc độc lập, engine, quy tắc phiên bản, mốc thủ công, gia hạn, Dashboard và thông báo nội bộ | Ca biên giờ/tháng/năm nhuận đạt, quy tắc chưa duyệt không tự áp dụng, thay phiên bản quy tắc giữ mốc cũ, gia hạn lưu lịch sử, khởi động lại rà soát bù và hoãn không đổi mốc. |
| 4 — Quản lý công việc | Table/list, Today/Upcoming/Overdue, Kanban, checklist, mẫu, phụ thuộc, kết quả chờ, lịch lặp và timeline | Kiểm thử công việc phụ thuộc và thứ tự, phân biệt các ngày kết quả, hỗ trợ lịch ngày/tuần/tháng/agenda và hiển thị timeline với hai mốc thời gian. |
| 5 — Tài liệu và báo cáo | Metadata, liên kết/bản sao, phiên bản, tìm kiếm, KPI/biểu đồ, xem trước và Excel/Word/CSV | Phát hiện tệp mất/đổi, bản sao mã hóa hoàn nguyên, báo cáo đếm đúng, quyền và chế độ ẩn danh, tìm toàn cục có giới hạn và responsive. |
| 6 — Bảo mật và tích hợp | Đo hiệu năng, rà soát bảo mật, retention, sao lưu tự động, thông báo Windows, adapter Word ở mức hợp đồng | Diễn tập khôi phục đa máy, thử bản sao lỗi, kiểm tra dữ liệu nhạy cảm trên log/lock screen, đo chỉ tiêu tải. Hợp đồng adapter qua dữ liệu giả lập. Tích hợp thực tế cần đặc tả. |
| 7 — Phát hành | EXE one-folder, tài nguyên, script build/test, bộ cài nếu phù hợp, tài liệu hoàn thiện | Toàn bộ ca trọng yếu đạt. Chạy Windows sạch offline không cần Python hoặc quyền admin khi vận hành. Cài/cập nhật/gỡ giữ dữ liệu. Bàn giao kết quả kiểm thử và thẩm định nội bộ. |

Ở mỗi giai đoạn, cập nhật PROJECT_STATUS, changelog và tài liệu theo thay đổi. Đóng giai đoạn bằng bằng chứng kiểm thử ở môi trường phù hợp.
