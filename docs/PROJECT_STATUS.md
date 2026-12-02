# Trạng thái dự án

Cập nhật ngày **2026-11-30**.

| Hạng mục | Trạng thái |
| --- | --- |
| Phase 0 | Kiến trúc, lưu trữ, bảo mật và phạm vi MVP đã được người dùng xác nhận. |
| Phase 1 | Nền tảng offline, xác thực, mã hóa và sao lưu/khôi phục đã triển khai và kiểm thử. |
| Phase 2 | Đã triển khai và kiểm thử quản lý hồ sơ, migration và gói EXE trên Windows 11 x64. |
| Phase 3 | Đã triển khai quản lý và cảnh báo thời hạn trong bản thử nghiệm. |
| Phase 4 | Đã triển khai công việc, chờ kết quả, lịch và nhật ký trong bản thử nghiệm. |
| Phase 5–7 | Chưa bắt đầu. |
| Dữ liệu | Kiểm thử chỉ dùng hồ sơ, workspace và khóa giả lập. |

## Phase 2

- Tạo, sửa và xem chi tiết hồ sơ, gồm ghi chú và thẻ. Thêm, sửa, nhóm và ngừng dùng loại hồ sơ.
- Tìm kiếm tiếng Việt có dấu hoặc không dấu theo mã, số thụ lý, tên, loại, trạng thái và thẻ. Lọc theo loại, trạng thái, ưu tiên, lưu trữ. Danh sách phân trang 50 hồ sơ, ưu tiên ghim.
- Ghi lại tiếp nhận, phân công, chỉnh sửa, chuyển trạng thái, lý do, ghim, lưu trữ và khôi phục. Lưu trữ độc lập với trạng thái. Bản ghi có kiểm soát phiên bản để phát hiện chỉnh sửa trên dữ liệu cũ.
- Workspace Phase 1 được tạo bản sao đã xác minh trước migration. Phục hồi bản sao Phase 1 nâng schema trên workspace đích. Nhật ký và cấu hình Phase 1 được giữ qua nâng cấp.
- Thiết lập tự tạo khóa age trong vault. Trang Sao lưu và bảo mật cho xem khóa riêng sau khi xác nhận lại mật khẩu. Hộp thoại phục hồi kiểm tra khóa riêng của bản sao trước khi gửi tác vụ. Lỗi thư mục chưa tồn tại và lỗi quyền truy cập có thông báo riêng.
- Thiết lập workspace chấp nhận thư mục đã có nội dung. Dữ liệu ứng dụng đi vào thư mục con `vault`. Nếu tên đó đã được dùng hoặc tệp `workspace.lock` đã có nội dung, ứng dụng báo xung đột.

## Phase 3

- Mỗi hồ sơ có nhiều thời hạn. Mốc nhập thủ công hoặc tính từ quy tắc là đề xuất cho đến khi xác nhận. Gia hạn và điều chỉnh thêm phiên bản, lưu căn cứ và lịch sử. Quy tắc bị thu hồi được đánh dấu để rà soát.
- Tổng quan đếm mốc quá hạn, trong 7 ngày tới và đề xuất chờ xác nhận. Thông báo quét bù, chống trùng, có hoãn và nhận diện sai lệch đồng hồ. Có sắp xếp hồ sơ theo hạn gần nhất.
- Phép tính dùng giờ, ngày lịch giữ giờ, tháng và năm. Giao diện dùng UTC+07. Quy tắc chỉ áp dụng theo loại hồ sơ, nhóm, sự kiện đã nhập và khoảng hiệu lực, với căn cứ kiểm chứng do cơ quan cung cấp. Lịch nghỉ, điều kiện chuyên biệt và tạm dừng tự động được xử lý thủ công trong bản này.
- Nâng schema từ Phase 1 hoặc Phase 2 qua checkpoint đã xác minh, giữ hồ sơ trước nâng cấp.

## Phase 4

- Công việc có sáu trạng thái, checklist, phụ thuộc cùng hồ sơ, mẫu theo loại hồ sơ và tiến độ. Bảng, danh sách và Kanban dùng bộ lọc hạn hôm nay, sắp tới và quá hạn.
- Kết quả chờ có các mốc riêng, lịch sử đôn đốc và thao tác nhận hoặc hủy. Có thể tham chiếu một thời hạn cùng hồ sơ. Lịch và thao tác đôn đốc chỉ đọc các mốc thời hạn.
- Lịch gộp mốc đã xác nhận, hạn công việc, kết quả chờ và sự kiện riêng. Hỗ trợ các khoảng ngày, tuần, tháng và Agenda 30 ngày dưới dạng danh sách theo ngày. Lịch riêng có chuỗi lặp và ngoại lệ.
- Nhật ký hợp nhất các sự kiện, cho ghi tay và đính chính bằng bản ghi mới. CSV theo hồ sơ và khoảng ngày có audit và xử lý nội dung bắt đầu bằng ký tự công thức. Liên kết tài liệu kết quả và bộ báo cáo tổng hợp thuộc Phase 5.
- Schema `0004_work_management` tạo checkpoint trước khi nâng từ Phase 1 đến Phase 3.

## Cập nhật giao diện Phase 4

- Khung workspace có thanh bên thu gọn, tìm hồ sơ bằng Ctrl+K, tạo hồ sơ bằng Ctrl+N và trang Sao lưu và bảo mật.
- Tổng quan dùng số liệu thật từ workspace, thẻ chuyển vào danh sách lọc, bảng mốc ưu tiên, việc hôm nay và biểu đồ trạng thái. Giao diện đã được xem ở hai độ rộng trên Qt Windows với dữ liệu giả lập.
- Đồng bộ kiểu chữ Windows và bảng màu navy, cobalt, xanh xám trên thanh điều hướng, Tổng quan, bảng và hộp thoại. Dùng chung màu cho các mức cảnh báo và giữ nhãn trạng thái.
- Xác nhận Qt Windows nhận Segoe UI Variable Text 14 px trong các điều khiển chính và có glyph tiếng Việt được kiểm tra. Đo các cặp màu chữ và nền đại diện, mức thấp nhất 5,76:1. Kiểm tra bố cục 1180 và 738 điểm logic với ảnh giả lập.
- Sửa nền vùng cuộn của hộp thoại hồ sơ khi Windows dùng bảng màu tối. Biểu mẫu thêm hồ sơ mở tại ô Mã quản lý ở đầu trang.

## Kiểm thử và giới hạn

Bộ pytest đạt **35/35 ca** trên Windows 11 x64 với Python 3.12.10, SQLCipher 4.20.0 Community và Qt 6.11.3. Ca hồi quy vùng cuộn xác minh nền sáng dưới bảng màu Windows tối ở đầu và cuối biểu mẫu. Các ca giao diện khác kiểm tra số liệu, điều hướng, tìm và tạo nhanh, thanh bên thu gọn và dọn dữ liệu khi khóa.

Bản one-folder trước bản sửa vùng cuộn đã vượt qua smoke test EXE. Bản sửa vùng cuộn được kiểm tra khi chạy từ mã nguồn.

Workspace dùng ổ NTFS cục bộ được duyệt. Backup vẫn giới hạn DB 64 MiB và phục hồi vào thư mục mới. Chưa diễn tập phục hồi trên máy/tài khoản Windows khác, khóa phiên Windows thực tế, mất điện hoặc ma trận Windows 10/11 sạch ngoại tuyến.

## Công việc tiếp theo

Phase 5 bổ sung tài liệu, tìm kiếm toàn cục và báo cáo. [Lộ trình](DEVELOPMENT_ROADMAP.md) · [Kế hoạch kiểm thử](TEST_PLAN.md) · [Build và chạy](BUILD_GUIDE.md)
