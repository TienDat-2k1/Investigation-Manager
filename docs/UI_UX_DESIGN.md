# Thiết kế giao diện

## Giao diện đã triển khai

Khung workspace dùng thanh bên navy, thanh công cụ cố định và vùng nội dung thay theo phân hệ. Thanh bên tự rút gọn ở chiều rộng dưới 940 điểm Qt. Nút điều hướng có nhãn hỗ trợ trợ năng và chú giải khi thu gọn. Thanh trên có tìm hồ sơ và tạo hồ sơ, dùng lại các luồng nghiệp vụ đang có. Nút khóa nằm ở cuối thanh bên.

Tổng quan tải dữ liệu từ workspace ở luồng nền. Bốn thẻ mở danh sách hồ sơ đang giải quyết, mốc trong 7 ngày, mốc quá hạn và công việc đến hạn hôm nay. Bảng ưu tiên dùng mốc đã xác nhận và biểu đồ dùng trạng thái của hồ sơ chưa lưu trữ. Ở vùng nội dung hẹp, thẻ chuyển thành hai cột và các khối bên dưới xếp dọc. Sao lưu và khóa phục hồi có trang riêng. Các mục điều hướng được thêm khi phân hệ tương ứng đã dùng được.

Khung điều hướng, bảng màu và truy vấn Tổng quan nằm ở các module riêng. Phân hệ mới có thể dùng lại vùng nội dung và luồng mở trang hiện tại. Dark mode và kiểm tra toàn bộ ma trận Full HD, 1366 × 768 ở scaling 100%, 125%, 150% nằm trong định hướng giao diện. [Qt High DPI](https://doc.qt.io/qtforpython-6/overviews/qtdoc-highdpi.html)

## Kiểu chữ và màu

Ưu tiên Segoe UI Variable Text có sẵn trên Windows và dùng Segoe UI hoặc phông phù hợp khác nếu cần. Văn bản, bảng và ô nhập dùng 14 px logic. Tiêu đề trang 28 px, tiêu đề khối 17 px và số liệu Tổng quan 34 px. Hộp thoại dùng chung kiểu chữ và độ tương phản của workspace.

Nền xanh xám nhạt và thẻ trắng phân tách các vùng làm việc. Navy dành cho thanh điều hướng và xanh cobalt dành cho thao tác chính, liên kết và viền focus. Trạng thái trong hạn, sắp đến hạn, cần ưu tiên và quá hạn có nhãn văn bản cùng tông xanh ngọc, vàng, cam và đỏ. Nhãn và mọi màu trạng thái trong bảng thời hạn và Tổng quan được lấy từ cùng bảng màu.

## Điều hướng và công cụ

| Khu vực | Thiết kế |
| --- | --- |
| Thanh bên | Tổng quan, Quản lý hồ sơ, Thời hạn tố tụng, Công việc, Lịch công tác, Theo dõi kết quả, Nhật ký hoạt động, Kho tài liệu, Thống kê và báo cáo, Cài đặt và bảo mật. Mỗi mục xuất hiện khi phân hệ đã dùng được. |
| Thanh trên | Ctrl+K tìm kiếm, tạo nhanh hồ sơ/công việc, thông báo có số mục chưa đọc, tình trạng backup và khóa. Bản đầu tìm trong hồ sơ. Mở rộng phạm vi tìm kiếm ở Phase 5. |
| Danh sách | Bộ lọc, sắp xếp, phân trang, cột đổi kích thước, menu chuột phải theo quyền. Nhớ bộ lọc và bố cục. |
| Vùng trạng thái | Loading cho truy vấn nền, trạng thái trống có hành động phù hợp, lỗi có thông điệp và thử lại khi an toàn. Hộp xác nhận cho phục hồi, đổi trạng thái đặc biệt và thao tác nhạy cảm. |

## Dashboard

Bố cục theo thứ tự đọc. Thanh lọc thời gian/loại, hàng KPI, hai cột cảnh báo ưu tiên và công việc hôm nay, sau đó lịch sắp tới, hoạt động và hồ sơ gần đây. Biểu đồ theo trạng thái/loại và xu hướng trong kỳ được bổ sung khi có dữ liệu đầy đủ. Cờ hồ sơ lâu chưa cập nhật theo ngưỡng cấu hình. Khi thiếu dữ liệu, hiển thị trạng thái trống thật.

KPI gồm tổng hồ sơ, đang giải quyết, nguồn tin, vụ án đang điều tra, tạm đình chỉ, kết thúc, mốc sắp đến và quá hạn, việc hôm nay, 7 ngày tới và đang chờ. Mỗi thẻ mở danh sách đúng bộ lọc và quy ước khoảng thời gian. Chỉ số hiện thời hiển thị thời điểm chụp. KPI đếm hồ sơ hoặc mốc tùy đơn vị hiển thị. Cảnh báo sắp theo mức ưu tiên và mốc gần nhất. Hoạt động gần đây lấy từ sự kiện, hồ sơ truy cập gần đây lấy từ thao tác mở thành công.

## Chi tiết hồ sơ và thời hạn

Tiêu đề hiển thị mã, tên, loại, trạng thái, ưu tiên và thao tác ghim/lưu trữ phù hợp. Tab Tổng quan, Thời hạn, Công việc, Nhật ký xử lý, Tài liệu, Theo dõi kết quả, Ghi chú, Lịch sử thay đổi được nạp khi mở. Tiến độ công việc có mẫu số gồm các việc chưa hủy. Khi chưa có việc hiện trạng thái trống. Trạng thái hồ sơ luôn hiển thị riêng.

Màn hình thời hạn đặt mốc đang hiệu lực cạnh mốc đề xuất, kèm múi giờ, nguồn căn cứ, cảnh báo và thao tác xác nhận/gia hạn tùy trạng thái. Trung tâm thông báo có bộ lọc chưa đọc, đang hoãn, đã xử lý, lịch sử và nút mở bản ghi nguồn. Một sự kiện lịch dẫn về bản ghi gốc nếu muốn thay đổi thời hạn đã xác nhận.
