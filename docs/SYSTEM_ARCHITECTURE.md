# Kiến trúc hệ thống

Một ứng dụng Qt Widgets và một workspace hoạt động trong Windows desktop session. Các phân hệ dùng ID hồ sơ chung. Package dự kiến là src/investigation_manager, chia lớp bên dưới. Từng lớp có module khi phát sinh use case. Vận hành không dùng cổng mạng, API ngoài, cloud, CDN, telemetry, AI trực tuyến hay cập nhật trực tuyến.

| Lớp | Trách nhiệm |
| --- | --- |
| Presentation | Qt, model/view, biểu mẫu, trạng thái chờ/lỗi, điều hướng, nhãn và thông báo |
| Application | Use case, phân quyền, DTO, unit of work và port cho DB, tệp, đồng hồ, khóa, sao lưu |
| Domain | Quy tắc trạng thái, thời hạn và tính toán thuần Python |
| Persistence | SQLAlchemy, Alembic, repository và projection phân trang |
| Infrastructure | SQLCipher, DPAPI, Argon2id, backup, tệp, xuất báo cáo, thông báo Windows và adapter cục bộ |

Presentation gọi Application. Application điều phối Domain và các port. Adapter triển khai port và được gắn lúc khởi động. Domain độc lập với Qt, SQLAlchemy và Windows. Các module trao đổi qua use case hoặc projection công khai.

## Vòng đời và giao dịch

1. Kiểm tra thư mục, mở khóa sau xác thực, kiểm tra schema, tạo checkpoint trước migration và mở Tổng quan sau khi thành công.
2. Ghi dữ liệu nghiệp vụ, lịch sử, timeline và audit liên quan trong cùng transaction. Lịch và Dashboard liên kết tới bản ghi nguồn.
3. Mỗi worker có session và connection riêng. Trả kết quả qua signal, bỏ kết quả cũ nếu bộ lọc thay đổi hoặc phiên đã khóa. Giữ transaction ghi ngắn, khóa liên tiến trình theo workspace và điều phối lock/exit/restore với worker.
4. Tài nguyên ngoài DB có phiên bản bất biến. Staging mã hóa và nhật ký thao tác cho phép phát hiện ghi dở. Backup ghép snapshot DB với phiên bản tệp đúng thời điểm.

## Hiệu năng và tìm kiếm

Phân trang keyset theo khóa thứ tự ổn định và ID. Áp dụng lazy loading tại tab chi tiết, debounce tìm kiếm và batch cho xuất báo cáo. Chuẩn hóa Unicode, tạo trường tìm không dấu có ánh xạ đ/Đ. Ưu tiên mã và số chính xác, sau đó tên theo token hoặc tiền tố. Phase 5 thử FTS5 và xếp hạng gần đúng trên tập ứng viên giới hạn. Lập chỉ mục trường được phép và metadata, lưu bộ lọc trong DB mã hóa. [SQLite FTS5](https://sqlite.org/fts5.html)

## Tích hợp Word

Port đề xuất nhận bộ trường được duyệt, phiên bản ánh xạ và ID yêu cầu chống lặp. Adapter tương lai trả mã kết quả và tham chiếu tài liệu để use case kiểm tra trước khi liên kết. JSON cục bộ đi qua kênh được bảo vệ, như luồng cục bộ có ACL hoặc gói mã hóa. Không truyền payload qua tham số dòng lệnh, đọc DB ứng dụng khác hay tạo JSON nghiệp vụ plaintext. Chỉ triển khai adapter khi có đặc tả phần mềm Word.
