# Yêu cầu sản phẩm

Ứng dụng giúp một cán bộ nhận biết hồ sơ cần xử lý, theo dõi mốc đã xác nhận và tìm lại bối cảnh của từng quyết định. Giao diện tiếng Việt. Đăng nhập, tra cứu, cảnh báo nội bộ và sao lưu thuộc phạm vi ngoại tuyến.

| Nhu cầu | MVP đến hết Phase 3 | Giai đoạn mở rộng |
| --- | --- | --- |
| Nền tảng | Đăng nhập cục bộ, khóa phiên, lưu trữ mã hóa, migration, audit, sao lưu và phục hồi DB/cấu hình | Tự động hóa lưu giữ và diễn tập toàn bộ dữ liệu |
| Hồ sơ | Định danh, mã, số thụ lý, tên, loại, ngày tiếp nhận/phân công, người/đơn vị, trạng thái, ưu tiên, tóm tắt, hướng xử lý, ghi chú, thẻ, ngày cập nhật/kết thúc. Ghim, lọc, sắp xếp, lưu trữ/khôi phục và lịch sử | Xuất danh sách và tiến độ công việc |
| Thời hạn | Nhiều mốc/hồ sơ, nhóm pháp lý/nội bộ/nhắc việc, nhập thủ công, xác nhận, gia hạn, lịch sử, quy tắc phiên bản hóa và thông báo nội bộ | Thông báo Windows chung chung, lịch nghỉ và tạm dừng/phục hồi đã được thẩm định |
| Dashboard | KPI hồ sơ và thời hạn, hoạt động và hồ sơ gần đây, lọc và mở danh sách nguồn | KPI công việc, lịch, chờ kết quả, hồ sơ lâu chưa cập nhật và biểu đồ đầy đủ |
| Công việc, lịch, chờ kết quả | Mô hình và ranh giới module | Phase 4. Checklist, phụ thuộc, mẫu, Kanban, lịch đa chế độ và lặp lại, đôn đốc và nhật ký thủ công |
| Tài liệu, tìm kiếm, báo cáo | Tìm hồ sơ theo mã, số, tên, loại, trạng thái và thẻ | Phase 5. Metadata tài liệu, liên kết/bản sao, phiên bản, tìm kiếm toàn cục, xem trước và xuất Excel/Word, CSV theo quyền |
| Tích hợp và phát hành | Phòng vệ và kiểm thử cốt lõi từ Phase 1 | Phase 6–7. Củng cố bảo mật/hiệu năng, hợp đồng adapter Word và đóng gói Windows sạch |

## Luồng hồ sơ

1. Tạo hồ sơ và chọn loại. Tố giác, tin báo và kiến nghị khởi tố thuộc nhóm báo cáo nguồn tin. Các loại còn lại gồm vụ án hình sự, vụ việc xác minh và nhiệm vụ khác. Người dùng bổ sung danh mục. Tạm đình chỉ và kết thúc là trạng thái lọc được. Báo lỗi nếu mã bị trùng.
2. Lưu hồ sơ, ghi sự kiện tiếp nhận và phân công theo các mốc đã nhập. Thêm từng thời hạn độc lập và xác nhận. Mở chi tiết để xem thông tin, mục liên quan và lịch sử.
3. Chuyển trạng thái kèm lý do và thời điểm nghiệp vụ. Luồng quản lý đề xuất là Tiếp nhận → Đang giải quyết → Tạm đình chỉ hoặc Đã kết thúc. Phục hồi đưa hồ sơ về Đang giải quyết và tạo sự kiện riêng. Mở lại hồ sơ đã kết thúc cần lý do và xác nhận.
4. Lưu trữ độc lập với trạng thái. Cảnh báo về mốc đang hoạt động vẫn xuất hiện. Khôi phục hiển thị giữ nguyên lịch sử. MVP chưa hỗ trợ xóa vĩnh viễn.

## Quy tắc vận hành cho các phân hệ mở rộng

- **Công việc.** Trạng thái gồm Chưa thực hiện, Đang thực hiện, Đang chờ, Tạm hoãn, Hoàn thành và Hủy bỏ. Checklist, người phụ trách, kế hoạch thời gian, kết quả và liên kết phụ thuộc đi cùng công việc. Khi áp dụng mẫu, người dùng xem và chọn mục trước khi tạo.
- **Chờ kết quả.** Theo dõi yêu cầu giám định, định giá, cung cấp tài liệu, xác minh, phản hồi, phê duyệt hoặc chỉ đạo. Hiển thị riêng hạn bắt buộc, ngày dự kiến và ngày đôn đốc. Lần đôn đốc tạo sự kiện, còn khi nhận kết quả có thể liên kết tài liệu cùng hồ sơ.
- **Lịch.** Gộp sự kiện do người dùng tạo với thời hạn, công việc và đôn đốc. Lọc theo hồ sơ và loại sự kiện. Khi sửa lịch lặp, xác định rõ một lần hay cả chuỗi. Đồng bộ lịch trực tuyến nằm ngoài phạm vi.
- **Nhật ký.** Ghi nhận tự động các chuyển trạng thái, gửi yêu cầu, nhận kết quả, gia hạn và hoàn thành khi thao tác tương ứng thành công. Cho nhập sự kiện ban hành văn bản và ghi chú với ngày xảy ra và ngày nhập riêng. Đính chính tạo sự kiện mới và giữ bản gốc. Xuất theo khoảng thời gian và quyền.
- **Tài liệu.** Tìm theo tên, loại, số và ngày văn bản. Phân biệt tệp liên kết với bản sao quản lý. Phát hiện mất đường dẫn hoặc nội dung đổi và cho thêm phiên bản. Chức năng quản lý tài liệu phục vụ tham chiếu nội bộ.
- **Tìm kiếm.** Ctrl+K mở tìm nhanh, kết quả có loại bản ghi và hồ sơ nguồn. Cho lọc nâng cao, lưu bộ lọc và chỉ tìm trên các trường được phép.

## Báo cáo

Dùng khoảng nửa mở [từ, đến) theo múi giờ workspace. Tiếp nhận lấy ngày tiếp nhận. Kết thúc, tạm đình chỉ, phục hồi và gia hạn trong kỳ dựa trên sự kiện, đếm mỗi hồ sơ tối đa một lần mỗi chỉ tiêu. Đang giải quyết và tồn đọng lấy trạng thái tại thời điểm chụp có hiển thị rõ. Sắp đến và quá hạn dựa trên mốc đang hiệu lực đã xác nhận. Công việc hoàn thành lấy ngày hoàn thành. Kết quả đang chờ loại mục đã nhận hoặc hủy. Preview hiện bộ lọc, đơn vị đếm và trường xuất. Chế độ rút gọn loại trường nhạy cảm theo mẫu. Chế độ ẩn danh thay định danh theo lần xuất và bỏ văn bản tự do, số hồ sơ, đường dẫn, người và đơn vị.

## Giả định cần xác nhận

Một người vận hành mỗi workspace. Múi giờ mặc định đề xuất Asia/Ho_Chi_Minh. Cơ quan quyết định vị trí, định dạng tệp hợp lệ, quyền xuất, lưu giữ dữ liệu, người kiểm chứng quy tắc và nơi giữ khóa phục hồi.
