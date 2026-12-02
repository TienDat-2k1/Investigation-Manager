# Sao lưu và phục hồi

Phase 1 triển khai snapshot DB và cấu hình bên trong DB. Gói age chứa manifest và snapshot SQLCipher trong ZIP lưu trữ, được mã hóa trước khi ghi xuống đĩa. Bản đọc/xác minh dùng bộ nhớ và giới hạn DB 64 MiB. Phục hồi yêu cầu SHA-256 từ danh mục tin cậy và workspace đích trống. Phiên bản backup và giới hạn đọc sẽ được rà soát khi thêm tài liệu.

Phase 4 đọc cả bản sao từ các revision Phase 1 đến Phase 4. Khi mở workspace Phase 1 đến Phase 3, ứng dụng tạo và xác minh bản sao trước khi đổi schema, rồi hiển thị tên tệp và SHA-256. Nếu migration lỗi, giao dịch được hoàn tác và bản sao đã xác minh được giữ lại. Khi phục hồi bản sao cũ, migration chạy trên workspace đích đang chuẩn bị.

## Phạm vi và định dạng

Phase 1 sao lưu DB nhất quán và cấu hình cần phục hồi. Phase 5 trở đi thêm phiên bản tài liệu do ứng dụng quản lý. Tài liệu liên kết bên ngoài chỉ giữ tham chiếu và trạng thái, không tự sao chép. Workspace mới tự tạo khóa age và lưu dưới lớp bảo vệ của vault. Khóa này dùng để xác minh bản sao và có thể được người dùng lưu riêng để phục hồi khi mất máy. Thao tác xem khóa yêu cầu nhập lại mật khẩu. Workspace đã cấu hình khóa công khai phục hồi từ phiên bản trước tiếp tục dùng khóa đó làm recipient bổ sung. Không chuyển khóa riêng hoặc mật khẩu bằng tham số dòng lệnh. Ưu tiên stream gói và giữ staging mã hóa. [age](https://age-encryption.org/v1)

Manifest trong gói gồm ID workspace và backup, giờ tạo UTC, schema và phiên bản định dạng, danh mục tệp, kích thước, hash và tham chiếu tài liệu. Gói chứa snapshot SQLCipher dùng khóa snapshot ngẫu nhiên cùng khóa đó bên trong lớp mã hóa age. Khi có tài liệu quản lý, kèm vật liệu khóa cần thiết để đọc các object mã hóa. Bản sao bootstrap DPAPI nguồn không phải điều kiện để phục hồi máy mới. Cơ quan giữ khóa phục hồi, bản sao tách thiết bị và danh mục hash/nguồn gốc tin cậy ở nơi được duyệt. Mã hóa theo recipient bảo vệ nội dung, người có khóa công khai vẫn có thể tạo một gói khác gửi cùng recipient.

## Tạo và xác minh

1. Kiểm tra quyền, dung lượng, thư mục và cấu hình recipient. Chốt trạng thái nhất quán theo phiên bản metadata, pin các object bất biến trong snapshot. Dùng API snapshot đã kiểm chứng với driver mã hóa hoặc sqlcipher_export trong cửa sổ khóa ghi, tạo đích mã hóa trực tiếp. Sao chép cấu hình và phiên bản tệp tương ứng. [SQLite Backup API](https://sqlite.org/backup.html) · [SQLCipher API](https://www.zetetic.net/sqlcipher/sqlcipher-api/index.html)
2. Ghi một file tạm mã hóa có tên ngẫu nhiên. Dùng recipient cục bộ để đọc lại đầy đủ, so manifest/hash, kiểm tra mã hóa và mở DB staging để kiểm tra integrity, FK và revision. Đổi tên sang bản cuối trên cùng volume sau khi xác minh hoàn tất. Bản dở không tham gia retention. Ghi kết quả trong backup_history và cập nhật trạng thái trên toolbar.
3. Sao lưu thủ công trong Phase 1. Lịch tự động khi ứng dụng mở khóa và retention cấu hình được ở Phase 6. Checkpoint trước migration hoặc cập nhật schema là điều kiện bắt buộc. Giữ tối thiểu bản tốt gần nhất và checkpoint cần thiết. RPO/RTO và số bản lưu do đơn vị chốt sau diễn tập.

## Phục hồi có kiểm soát

1. Khóa workspace nguồn và chọn đích staging bảo vệ. Xác nhận quyền, nguồn gốc gói, hash tin cậy, khóa, phiên bản và dung lượng. Giải mã luồng, kiểm tra từng mục theo allowlist nội dung, đường dẫn và giới hạn. Giữ chế độ staging cho tới khi nhận toàn bộ stream hợp lệ.
2. Kiểm tra integrity/FK/schema, hash tài liệu và đối chiếu danh mục. Nếu cần migration, làm trên bản staging sau khi xác minh. Tạo thông tin xác thực mới, đổi khóa DB và bọc lại khóa tài liệu theo tài khoản Windows đích. Đăng nhập thử và kiểm tra dữ liệu mẫu.
3. Chuyển con trỏ workspace sang bản đã xác minh và ghi audit. Giữ bản cũ để quay lại khi lỗi, kể cả khi mất điện giữa chừng. Phục hồi tại chỗ cần xác nhận rõ hành động và checkpoint của workspace hiện tại. Diễn tập sang tài khoản hoặc máy khác bằng dữ liệu giả lập, với khóa phục hồi độc lập.
