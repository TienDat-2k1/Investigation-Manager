# Thiết kế bảo mật và lưu trữ

## Ranh giới dữ liệu

| Vị trí | Nội dung và bảo vệ |
| --- | --- |
| Thư mục cài đặt | EXE, DLL, plugin Qt, tài nguyên cục bộ. Cập nhật gói ở đây. |
| Workspace được cơ quan duyệt | NTFS cục bộ, ACL theo tài khoản Windows được phép, ổ mã hóa theo chính sách cơ quan. Đề xuất LocalAppData làm điểm chọn ban đầu nếu được duyệt. |
| database | SQLCipher và journal đi kèm, cấu hình temp trong bộ nhớ khi driver hỗ trợ và đã kiểm thử. |
| config | Hồ sơ xác thực tối thiểu và khóa đã bọc. Cấu hình nhạy cảm ở DB mã hóa. |
| documents | Nội dung bản sao quản lý mã hóa theo phiên bản. Tên đối tượng ngẫu nhiên, metadata trong DB. Tài liệu liên kết giữ tại nguồn đã được phê duyệt. |
| backups | Gói mã hóa riêng. Cho phép bản sao trên thiết bị được duyệt và lưu khóa phục hồi riêng. |
| exports | Chỉ xuất theo quyền, đích cục bộ được duyệt có ACL và mã hóa ổ. Tệp Excel/Word/CSV chuẩn cần bảo vệ theo chính sách tại nơi nhận. |
| logs | Nhật ký kỹ thuật luân chuyển, có thời gian, mã lỗi và ID tương quan. Audit nghiệp vụ ở DB mã hóa. |

Kiểm tra quyền đọc/ghi, dung lượng, tên đường dẫn Unicode, điểm chuyển hướng/reparse, đích mạng, thư mục đồng bộ và ACL trước khi chấp nhận. Cần xác nhận quản trị nếu không thể chứng minh đích đáp ứng chính sách. Đường dẫn tài liệu quản lý là tương đối hoặc object ID, không chấp nhận thoát root. Kiểm tra lại ngay trước khi mở hoặc ghi. Di chuyển qua quy trình backup/restore đã xác minh với dữ liệu gốc giữ nguyên đến khi nghiệm thu.

## Xác thực và khóa

- Dùng verifier Argon2id có salt riêng. Hiệu chỉnh tham số bằng đo đạc trên thiết bị đích. Dẫn xuất khóa bọc từ mật khẩu bằng Argon2id với salt độc lập, bọc vật liệu vault bằng AEAD từ thư viện chuẩn rồi bọc envelope bằng DPAPI phạm vi người dùng. Ràng buộc metadata định dạng và workspace với envelope. Khóa dữ liệu ngẫu nhiên và độc lập với verifier.
- Hồ sơ bootstrap có trạng thái hạn chế thử sai bền vững. Throttle theo lũy tiến, sử dụng đồng hồ đơn điệu trong phiên và xử lý lùi giờ qua phiên. Đây là giới hạn của giao diện ứng dụng. Độ mạnh mật khẩu, KDF và bảo vệ Windows cần áp dụng cả khi file bootstrap bị sao chép.
- Sau khi khóa do idle, khi người dùng chọn Khóa hoặc khi nhận sự kiện khóa Windows, che nội dung, hủy hoặc thu hồi kết quả công việc nền, đóng session/connection khi đạt điểm an toàn và giải phóng khóa khỏi trạng thái ứng dụng ở mức runtime hỗ trợ. Ngoài DB không lưu khóa dạng rõ, kể cả tham số dòng lệnh, log, dump hoặc file tạm. Khôi phục mất máy hoặc quên mật khẩu dùng bản sao lưu đã kiểm tra và khóa phục hồi độc lập.
- Kiểm tra quyền phía use case với đọc/ghi, quy tắc, sao lưu, phục hồi và xuất. MVP một người vận hành. Ghi audit khi thành công hoặc thất bại phù hợp, không lưu payload nhạy cảm hay nguyên văn truy vấn. Audit hỗ trợ truy vết trong ứng dụng. Quản trị viên hệ điều hành và mã độc cùng tài khoản vẫn là rủi ro tồn dư.
- SQLCipher phải chạy đúng driver, khóa đúng và integrity check tương thích. Ứng dụng từ chối mở khi không xác minh được chế độ mã hóa. Kiểm tra mã hóa journal, staging, crash dump và Windows paging trong ma trận triển khai.

## Tài liệu và xuất

Cơ quan duyệt danh sách định dạng. Kiểm tra phần mở rộng và định dạng khai báo hoặc chữ ký tệp khi phù hợp. Không tự chạy macro hoặc nội dung đính kèm. Chỉ mở bằng phần mềm mặc định sau thao tác rõ ràng. Với bản sao quản lý, đề xuất mã hóa luồng bằng age với khóa kho tài liệu riêng. Nếu cần tệp đọc được cho ứng dụng ngoài, dùng staging trên thư mục mã hóa và ACL được duyệt, tên ngẫu nhiên, dọn khi có thể và rà soát ở lần mở tiếp theo. Phần mềm ngoài có thể tự tạo cache hoặc bản sao. Triển khai chỉ sau khi cơ quan chấp thuận luồng mở này. Xác minh SHA-256 và lỗi đường dẫn theo phiên bản. Xuất qua worker, kiểm tra quyền và đường dẫn, ghi audit, dữ liệu CSV/XLSX bắt đầu bằng ký tự công thức phải được xử lý như văn bản.

[Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) · [SQLCipher API](https://www.zetetic.net/sqlcipher/sqlcipher-api/index.html)
