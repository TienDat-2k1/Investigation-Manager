# Hướng dẫn Phase 4

Dùng dữ liệu giả lập với bản thử nghiệm. Chạy `python main.py` từ thư mục dự án hoặc mở `InvestigationManager.exe` và giữ thư mục `_internal` đi kèm. [Cách chạy từ mã nguồn](BUILD_GUIDE.md)

## Điều hướng và Tổng quan

- Sau khi mở workspace, dùng thanh bên để chuyển nhanh giữa các phân hệ. Ở cửa sổ hẹp, thanh bên hiện biểu tượng và tên khi đưa chuột lên.
- Dùng **Ctrl+K** để chọn ô tìm hồ sơ ở đầu cửa sổ. Nhập từ khóa rồi nhấn Enter. Dùng **+ Tạo hồ sơ** hoặc **Ctrl+N** để mở biểu mẫu.
- Bấm thẻ số liệu để mở danh sách tương ứng. **Sắp hết hạn** là các mốc đã xác nhận trong 7 ngày tới. Kích hoạt dòng thời hạn hoặc công việc để mở chi tiết.
- **Sao lưu và bảo mật** chứa thao tác sao lưu và xem khóa phục hồi. Có thể khóa nhanh từ cuối thanh bên.

## Workspace và nâng cấp

1. Chọn **Thiết lập workspace** và chọn thư mục NTFS cục bộ được duyệt, tách khỏi chương trình. Thư mục có thể chứa sẵn tệp hoặc thư mục con. Ứng dụng giữ nguyên nội dung đó và tạo thư mục con `vault`. Nếu tên `vault` đã được dùng, hãy mở workspace hiện có hoặc chọn vị trí khác. Nhập và xác nhận mật khẩu ít nhất 12 ký tự, rồi xác nhận nơi lưu trữ đã được bảo vệ. Ứng dụng tự tạo khóa sao lưu.
2. Chọn **Mở workspace**, trỏ đến thư mục đã thiết lập rồi nhập mật khẩu. Khi mở workspace Phase 1 đến Phase 3, ứng dụng tạo bản sao đã xác minh trước khi đổi schema và hiển thị tên tệp cùng mã SHA-256 sau khi nâng cấp.
3. Khi rời máy, chọn **Khóa ứng dụng**. Ứng dụng cũng khóa sau 5 phút không hoạt động.

Nếu ứng dụng báo thư mục chưa tồn tại, hãy tạo thư mục tại vị trí cục bộ được duyệt rồi chọn lại.

## Quản lý hồ sơ

1. Từ Tổng quan, chọn **Quản lý hồ sơ** → **Thêm hồ sơ**. Nhập mã quản lý, tên, loại và ngày tiếp nhận. Thêm ngày phân công, số thụ lý, người phụ trách, tóm tắt, hướng xử lý, ghi chú và thẻ theo nhu cầu. Nhập ngày theo định dạng ngày/tháng/năm.
2. Dùng **Danh mục loại** để bổ sung, sửa, đổi nhóm hoặc ngừng dùng loại. Hồ sơ đã gắn với loại ngừng dùng giữ nguyên liên kết.
3. Gõ từ khóa có dấu hoặc không dấu vào ô tìm kiếm. **Ctrl+K** mở hoặc đặt con trỏ vào ô tìm kiếm. Có thể kết hợp bộ lọc loại, trạng thái, ưu tiên và hiển thị.
4. Chọn một dòng và bấm **Mở chi tiết** để xem Tổng quan, Ghi chú và Lịch sử thay đổi. Trong chi tiết, có thể sửa, ghim hoặc chuyển trạng thái. Chuyển trạng thái cần ngày hiệu lực và lý do. Mở lại hồ sơ đã kết thúc cần xác nhận riêng.
5. Chọn **Lưu trữ** trong chi tiết để chuyển hồ sơ khỏi danh sách đang quản lý. Để đưa trở lại, lọc **Đã lưu trữ**, mở chi tiết và chọn **Khôi phục hiển thị**.

## Quản lý thời hạn

1. Chọn **Thời hạn tố tụng** trên thanh bên hoặc mở **Thời hạn…** từ chi tiết hồ sơ. Dùng **Thêm đề xuất…** để nhập mã hồ sơ, nhóm, căn cứ và mốc kết thúc. Nhập ngày giờ theo `dd/mm/yyyy HH:mm` theo UTC+07.
2. Chọn dòng, mở **Mở chi tiết** rồi đối chiếu mốc và căn cứ trước khi bấm **Xác nhận mốc**. Dùng **Đổi mốc…** cho gia hạn hoặc điều chỉnh, rồi xác nhận phiên bản mới. Danh sách hồ sơ có lựa chọn sắp xếp **Hạn gần nhất** theo mốc đang hiệu lực.
3. Nếu đã ghi nhận kiểm chứng trong **Quy tắc thời hạn**, có thể nhập thời điểm và sự kiện bắt đầu rồi để trống mốc kết thúc. Ứng dụng tìm quy tắc theo loại hồ sơ, nhóm, sự kiện và ngày hiệu lực. Khi không có đúng một quy tắc phù hợp, hãy nhập mốc kết thúc thủ công.
4. Mở **Thông báo thời hạn** để xem cảnh báo hoặc cập nhật ngưỡng nhắc theo phút. **Đã đọc**, **Hoãn…** và **Đã xử lý** áp dụng lên thông báo. Tùy chọn lịch sử cho xem cả các ngưỡng đã qua và mục đang hoãn. Nếu có cảnh báo giờ Windows thay đổi, đối chiếu giờ trên máy rồi chọn **Xác nhận giờ Windows…**.

## Công việc, lịch và nhật ký

Chọn **Công việc**, **Theo dõi kết quả**, **Lịch công tác** hoặc **Nhật ký hoạt động** trên thanh bên. Bạn cũng có thể mở **Công việc…** trong chi tiết hồ sơ. Ngày nhập theo `dd/mm/yyyy`, giờ lịch theo UTC+07.

- **Công việc.** Chọn Bảng, Danh sách hoặc Kanban và lọc theo hạn công việc. Mở chi tiết để cập nhật trạng thái, checklist và mục phụ thuộc. Mã việc của mục phụ thuộc lấy từ bảng trong cùng hồ sơ. Khi áp dụng mẫu, chọn các mục cần tạo. Tiến độ đếm việc hoàn thành trên số việc chưa hủy.
- **Chờ kết quả.** Nhập riêng hạn bắt buộc, ngày dự kiến và ngày đôn đốc. Mã thời hạn tham chiếu là trường tùy chọn, xem trong chi tiết thời hạn. Khi đến ngày đôn đốc, yêu cầu được đánh dấu trong danh sách và được đếm trên Tổng quan. Mở chi tiết để ghi đôn đốc hoặc ghi nhận kết quả.
- **Lịch công tác.** Chọn Ngày, Tuần, Tháng hoặc Agenda 30 ngày, rồi lọc theo mã hồ sơ hoặc nguồn. Sự kiện tự tạo hỗ trợ lặp hằng ngày, tuần hoặc tháng. Lặp tháng dùng ngày cuối tháng nếu thiếu ngày tương ứng. Mở chi tiết để chọn sửa một lần xuất hiện hoặc cả chuỗi. Sửa công việc hoặc thời hạn tại phân hệ nguồn.
- **Nhật ký.** Lọc theo hồ sơ và ngày diễn ra. Nhật ký hiển thị riêng ngày nghiệp vụ và giờ ghi UTC. Có thể ghi sự kiện thủ công hoặc thêm đính chính. **Xuất CSV…** yêu cầu mã hồ sơ và khoảng ngày, lưu bản xuất trong `vault/exports` của workspace.

## Sao lưu

Chọn **Sao lưu và bảo mật → Tạo bản sao lưu**. Tệp age nằm trong `vault/backups/`. Lưu tên tệp và SHA-256 vào danh mục tin cậy. Dùng **Xem khóa phục hồi…**, xác nhận lại mật khẩu và lưu khóa riêng ở nơi bảo mật tách khỏi máy và bản sao lưu. Khi cần khôi phục, chọn **Phục hồi bản sao lưu** và nhập tệp age, SHA-256, khóa riêng tương ứng với bản sao, thư mục trống và mật khẩu mới. Workspace phục hồi sẽ có khóa mới cho các bản sao lưu sau đó. [Quy trình sao lưu và phục hồi](BACKUP_RESTORE.md)

Khi thay gói thử nghiệm, khóa và thoát, giữ bản sao đã xác minh rồi thay toàn bộ thư mục chương trình. Workspace nằm ở vị trí riêng.
