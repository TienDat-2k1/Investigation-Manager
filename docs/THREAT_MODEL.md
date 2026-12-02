# Threat model

Dữ liệu cần bảo vệ gồm hồ sơ, mốc, tài liệu, metadata, khóa, báo cáo, backup và audit. Ranh giới gồm người dùng ↔ ứng dụng, ứng dụng ↔ Windows và ổ cục bộ, workspace ↔ bản sao/đích xuất, ứng dụng ↔ trình mở tài liệu. Mô hình giả định cơ quan quản trị Windows và phần mềm trên thiết bị.

| Mối đe dọa | Kiểm soát thiết kế | Kiểm chứng và rủi ro tồn dư |
| --- | --- | --- |
| Mất thiết bị hoặc sao chép DB | Mã hóa ổ, ACL, SQLCipher và khóa bọc theo người dùng | Mở từ tài khoản/máy khác, thử sai khóa. Thiết bị đang mở khóa còn rủi ro. |
| Truy cập trái phép hoặc thử mật khẩu | Argon2id, throttle qua khởi động lại, khóa khi idle, khi Windows khóa và theo yêu cầu | Đổi đồng hồ, khởi động lại, worker đang chạy. Tài khoản Windows bị chiếm là rủi ro cao. |
| Lộ qua log, tệp tạm, báo cáo và lock screen | Giảm dữ liệu log, audit trong DB, staging bảo vệ, quyền xuất, banner Windows chung | Dò dữ liệu giả lập trong log, crash artifact, cache và file tạm. Phần mềm ngoài có thể giữ bản sao. |
| Hỏng DB, mất điện hoặc đầy đĩa | Transaction, staging bất biến, backup nhất quán, checkpoint và phục hồi cách ly | Giết tiến trình trong giao dịch/backup/migration, phục hồi snapshot kiểm tra FK. |
| Mất, sửa hoặc tráo backup và khóa | Mã hóa xác thực, hash đối chiếu qua danh mục được bảo vệ, lưu khóa ngoại tuyến, phiên bản trước còn nguyên | Thử bản bị sửa/sai khóa và restore sang máy mới. Mất khóa phục hồi có thể khiến bản sao không đọc được. |
| Mã độc, traversal, đường dẫn bị tráo | Kiểm tra loại và đích, ACL, reparse point, xác minh lúc dùng và hành động mở chủ động | Mô phỏng đường dẫn thoát root và tệp sai định dạng. Trình đọc tài liệu ngoài là bề mặt riêng. |
| Sửa đồng hồ và làm mất nhắc việc | Monotonic, watermark, rà soát bù và chống trùng | Dịch giờ tiến/lùi, resume, mở lại. Không có nguồn thời gian độc lập khi offline. |
| Thay đổi dữ liệu ngoài ứng dụng | Lịch sử append-only qua use case, ACL và kiểm tra toàn vẹn | Thử sửa trái quyền qua use case. Audit cục bộ không bảo đảm chống giả mạo với quản trị viên máy. |
| Thư viện hoặc gói cài thay đổi | Khóa phiên bản/hash, kiểm tra nguồn và giấy phép, build máy sạch, kiểm tra chữ ký nếu có | Kiểm tra phiên bản driver và DLL đóng gói, ghi nhận lỗ hổng trước phát hành. |

Phase 0 mô tả kiểm soát. Phase 6 đánh giá hiệu lực và Phase 7 quyết định triển khai dựa trên kiểm thử và quy trình thẩm định của cơ quan.
