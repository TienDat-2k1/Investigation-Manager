# Quyết định kiến trúc

Người dùng đã xác nhận kiến trúc, lưu trữ, bảo mật và phạm vi MVP ngày 2026-11-30.

| Mã | Lựa chọn | Lý do và đánh đổi |
| --- | --- | --- |
| ADR-01 | Python 3.12 x64, PySide6 Widgets, modular monolith | Giao diện native, một tiến trình ứng dụng và worker cục bộ. Qt tăng dung lượng gói. |
| ADR-02 | SQLAlchemy 2.x với DBAPI SQLCipher chỉ định rõ, Alembic, Pydantic tại biên nhập | Hỗ trợ toàn vẹn quan hệ và migration. Binding Windows x64 cần kiểm chứng. So sánh wheel đáng tin cậy với bản build có thể tái lập. Ứng dụng dừng an toàn nếu thiếu driver mã hóa. |
| ADR-03 | Một workspace đang mở, một tài khoản ứng dụng gắn với người dùng Windows được phép | Phù hợp quản lý cá nhân. Duy trì phân quyền theo use case để bổ sung vai trò sau. |
| ADR-04 | NTFS cục bộ, ACL, mã hóa ổ được duyệt, SQLCipher, DPAPI theo người dùng và backup age có khóa phục hồi ngoại tuyến | Bảo vệ nhiều lớp. Cần nơi giữ khóa và diễn tập phục hồi độc lập với máy gốc. |
| ADR-05 | Phiên bản thời hạn bất biến và xác nhận thủ công trước khi hiệu lực | Bảo toàn lịch sử. Quy tắc đã kiểm chứng tạo đề xuất để người dùng duyệt. |
| ADR-06 | Windows 10/11 x64 theo ma trận được cơ quan cho phép, PyInstaller one-folder, Inno Setup tùy đánh giá | Dễ kiểm tra DLL và plugin Qt. Khả năng đóng gói cần được kiểm chứng trên máy sạch. |
| ADR-07 | MVP sau Phase 3, kiểm thử bằng dữ liệu giả lập | Ưu tiên nền tảng, hồ sơ và thời hạn. Quyết định triển khai thực tế tại Phase 7. |
| ADR-08 | Phase 3 nhập và hiển thị theo UTC+07, lưu thời điểm UTC | Quy tắc cần khớp duy nhất theo loại hồ sơ, nhóm, sự kiện và ngày hiệu lực. Các trường hợp ngoài mô hình dùng mốc thủ công đã xác nhận. |
| ADR-09 | Lịch Phase 4 hiển thị theo ngày và nguồn. Ngày lặp tháng được giới hạn về ngày cuối tháng. | Ngoại lệ khóa theo ngày xuất hiện gốc. Sự kiện nguồn từ thời hạn, công việc và kết quả chờ chỉ được hiển thị trong lịch. |

Khả năng hoạt động của tổ hợp thư viện cụ thể sẽ được kiểm tra ở Phase 1. [Qt for Python](https://doc.qt.io/qtforpython-6/deployment/index.html) · [SQLAlchemy và SQLCipher](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#pysqlcipher) · [SQLCipher API](https://www.zetetic.net/sqlcipher/sqlcipher-api/index.html) · [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) · [Định dạng age](https://age-encryption.org/v1)
