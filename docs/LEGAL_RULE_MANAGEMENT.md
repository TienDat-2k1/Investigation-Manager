# Quản lý quy tắc pháp lý

Không kèm quy tắc pháp lý sản xuất trong Phase 0 hoặc dữ liệu khởi tạo MVP. Có thể nhập mốc thủ công có lý do và người xác nhận khi thiếu căn cứ đã kiểm chứng.

Phase 3 quản lý các phiên bản theo mã, loại hồ sơ, nhóm, tên sự kiện và khoảng hiệu lực. Người vận hành ghi lại thông tin kiểm chứng hoặc thu hồi. Khoảng hiệu lực gồm ngày bắt đầu và kết thúc trước ngày hết hiệu lực. Khi hai phiên bản cùng khớp hoặc chưa có đúng một phiên bản đã kiểm chứng, dùng mốc thủ công. Phiên bản bị thu hồi được đánh dấu trong chi tiết mốc đã xác nhận để rà soát.

## Dữ liệu phiên bản

Mã, tên, loại thủ tục, điều kiện và sự kiện bắt đầu, đơn vị và lượng, chính sách tính mốc cuối, lịch nghỉ áp dụng, điều kiện gia hạn/phục hồi, văn bản và điều/khoản/điểm, khoảng hiệu lực, phiên bản, trạng thái kiểm chứng, người và thời điểm kiểm chứng. Điều kiện cấu trúc theo danh sách trường và toán tử cho phép. Không chạy script nhập từ quy tắc.

## Duyệt và áp dụng

1. Tạo bản nháp, đính kèm tham chiếu pháp lý và ví dụ kiểm thử. Người có trách nhiệm kiểm chứng nguồn, phạm vi, thời điểm áp dụng và các trường hợp chuyển tiếp.
2. Nhập quyết định đã kiểm chứng, hết hiệu lực hoặc thu hồi qua hành động có quyền và audit. MVP có thể để người vận hành ghi nhận bằng chứng duyệt từ bên ngoài. Tách thời điểm áp dụng cho hồ sơ và thời điểm nhập dữ liệu. Quy tắc có hiệu lực chồng lấn hoặc thiếu dữ liệu cần xử lý thủ công.
3. Chỉ phiên bản đã kiểm chứng, khớp duy nhất và nằm trong phạm vi được duyệt mới tính đề xuất. Nếu hồ sơ có ngoại lệ/chuyển tiếp chưa được mô hình hóa thì yêu cầu nhập tay.
4. Người dùng xem nguồn, dấu vết tính, cảnh báo, mốc đề xuất rồi xác nhận. Hệ thống lưu snapshot và khóa phiên bản quy tắc. Chỉnh quy tắc bằng phiên bản mới. Báo danh sách mốc có thể cần rà soát sau khi phiên bản bị thu hồi. Mỗi sửa đổi mốc cần xác nhận riêng.
