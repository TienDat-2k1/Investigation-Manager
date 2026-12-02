# Deadline Engine

Phase 3 dùng UTC+07 để nhập và hiển thị và lưu mốc theo epoch UTC. Quy tắc hỗ trợ phép tính theo giờ, ngày lịch giữ giờ, tháng và năm với chính sách ngày cuối tháng rõ ràng. Điều kiện phức tạp, lịch nghỉ và tạm dừng hoặc phục hồi tự động thuộc các bước mở rộng. Những trường hợp đó dùng mốc thủ công đã đối chiếu.

Mỗi hồ sơ có nhiều thời hạn độc lập. Loại thời hạn cấu hình theo nhóm nguồn tin, điều tra, gia hạn, tạm giữ, tạm giam, giám định, định giá, giao/gửi/thông báo, phục hồi, nội bộ hoặc tùy chỉnh. Thời hạn pháp lý, thời hạn nội bộ và nhắc việc có nhãn riêng. Nhắc việc có thể trỏ mốc liên quan mà không đổi mốc đó.

## Hợp đồng tính toán

| Đầu vào | Kết quả |
| --- | --- |
| Mốc bắt đầu kèm múi giờ và độ chính xác, loại/sự kiện, số lượng và đơn vị, chính sách cuối kỳ, quy tắc đã kiểm chứng hoặc mốc nhập tay | Đề xuất gồm mốc UTC, múi giờ hiển thị, phiên bản quy tắc, dấu vết các bước làm tròn/dịch ngày, cảnh báo và lỗi xác thực |
| Phiên bản có hiệu lực và yêu cầu điều chỉnh/gia hạn | Đề xuất kèm ID phiên bản gốc, lý do, căn cứ/văn bản và mốc mới |
| Phiên bản đang hiệu lực, thời điểm hiện tại và cấu hình thông báo | Trạng thái hiển thị và các occurrence cần phát |

Giờ là thời lượng tuyệt đối khi chính sách yêu cầu. Ngày có thể là ngày lịch, với cách đếm và giờ chốt bắt buộc trong chính sách. Tháng/năm yêu cầu quy tắc xử lý ngày không tồn tại, ví dụ chặn ở ngày cuối tháng nếu chính sách chỉ định. Ngày nghỉ cần lịch phiên bản hóa, giới hạn phạm vi và phép dịch được duyệt. Thiếu lịch hoặc chính sách thì trả lý do và chuyển sang nhập thủ công. Từ chối thời gian local nhập mơ hồ hoặc không tồn tại cho đến khi người dùng chọn cách diễn giải. Kiểm thử năm nhuận, cuối tháng và so sánh sát biên. Các ví dụ kiểm thử dùng quy tắc giả lập.

## Vòng đời mốc

1. Lập đề xuất thủ công hoặc từ quy tắc. Hiện riêng mốc theo đề xuất và mốc đang hiệu lực.
2. Xác nhận sau khi người dùng xem giờ, ngày, căn cứ và cảnh báo. Ghi người/giờ xác nhận, dữ liệu đầu vào và phiên bản tính. Kiểm tra đầu vào và phiên bản gốc lại trong transaction.
3. Gia hạn hoặc điều chỉnh tạo phiên bản mới. Phiên bản đã xác nhận cũ tiếp tục hiệu lực cho đến khi bản mới được xác nhận. Tạm dừng/phục hồi chỉ thực hiện bằng use case riêng với căn cứ đã kiểm chứng hoặc mốc thay thế do người dùng xác nhận. Chờ kết quả và thay đổi trạng thái hồ sơ không làm đổi thời hạn.
4. Hoàn thành hoặc hủy giữ toàn bộ lịch sử. Nhắc việc của phiên bản cũ được đánh dấu đã thay thế khi mốc mới có hiệu lực.

## Nhắc việc và đồng hồ

Đề xuất mốc cấu hình 30/15/7/3/1 ngày, đến hạn và quá hạn, thêm giờ/phút cho mốc ngắn. Tại đúng mốc hiện Đến hạn. Sau mốc hiện Quá hạn. Dùng nhãn cùng màu xanh lá, xanh dương, vàng, cam, đỏ và xám. Ngưỡng đề xuất có thể thay đổi theo người dùng.

Tái quét lúc mở khóa, theo timer khi ứng dụng chạy, và sau resume. Khóa duy nhất theo nguồn, phiên bản, ngưỡng và lần xuất hiện. Tổng hợp các ngưỡng bị bỏ lỡ theo nguồn khi mở lại, giữ lịch sử. Đã đọc, đã xử lý và hoãn có trạng thái riêng. Hoãn chỉ đổi thời điểm nhắc, cảnh báo nghiệp vụ và mốc gốc giữ nguyên. Thông báo Windows giai đoạn sau chỉ dùng nội dung chung, tùy chọn bật/tắt, không chạy nền mặc định.

Dùng đồng hồ đơn điệu cho idle và phát hiện sai lệch giữa thời gian thực với thời gian trôi qua trong phiên. Giữ watermark UTC bảo vệ để nhận diện lùi đồng hồ giữa các phiên. Khi phát hiện bất thường, hiện cờ cần kiểm tra, tái xét nhắc việc có chống trùng và giữ nguyên các mốc đã lưu. Rà soát lại sau khi chỉnh đồng hồ. Màn hình thông báo giải thích việc rà soát bù khi ứng dụng mở lại.
