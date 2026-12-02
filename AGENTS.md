# Quy tắc làm việc

- Đọc README, PROJECT_STATUS và tài liệu module trước khi sửa mã hoặc tài liệu. Tôn trọng thay đổi hiện có. Không xóa hoặc di chuyển dữ liệu nếu chưa có xác nhận.
- Dừng ở Phase 0 cho đến khi người dùng xác nhận kiến trúc, phương án lưu trữ, bảo mật và phạm vi MVP. Ghi nhận quyết định và cập nhật trạng thái sau khi có xác nhận.
- Chỉ dùng dữ liệu giả lập. Không đọc, sao chép, tải lên hoặc phân tích hồ sơ thật. Không đưa dữ liệu, đường dẫn nhạy cảm, mật khẩu, khóa, log vận hành hay backup vào Git hoặc công cụ trực tuyến.
- Giữ ứng dụng Windows offline. Không thêm dịch vụ mạng, đồng bộ, telemetry, CDN hay cập nhật trực tuyến. Tách mã và chương trình khỏi dữ liệu người dùng.
- Kiểm soát quyền tại use case. Giữ lịch sử nhất quán trong giao dịch. Tạo checkpoint đã xác minh trước migration hoặc cập nhật dữ liệu.
- Không suy diễn pháp luật. Tạm đình chỉ hồ sơ và chờ kết quả không làm đổi mốc. Mọi mốc tính tự động cần xác nhận. Quy tắc chưa kiểm chứng chỉ dẫn đến chế độ nhập thủ công.
- Làm theo trình tự phân tích, lập kế hoạch, triển khai, kiểm thử, rà soát, tối ưu và cập nhật tài liệu. Chỉ báo cáo kiểm thử đã chạy. Ghi tệp thay đổi, quyết định, lỗi, rủi ro, bước tiếp theo và mức độ hoàn thành. Luôn cập nhật docs/PROJECT_STATUS.md.
- Dùng type hints, xử lý lỗi và ranh giới module rõ ràng. Giữ giao diện mặc định tiếng Việt và chỉ hiển thị thao tác đã triển khai.
