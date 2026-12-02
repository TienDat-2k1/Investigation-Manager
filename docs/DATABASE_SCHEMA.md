# Lược đồ cơ sở dữ liệu

Thiết kế logic đề xuất. Tất cả bảng nghiệp vụ sống trong SQLCipher. Kho xác thực tối thiểu ngoài DB chỉ giữ verifier Argon2id, trạng thái chống thử sai và vật liệu khóa đã bọc. Bảng users trong DB lưu danh tính dùng cho quyền và audit.

Revision `0004_work_management` triển khai `tasks`, `task_checklists`, `task_dependencies`, `task_templates`, `pending_results`, `follow_up_history`, `calendar_events` và `calendar_overrides`. `timeline_events.corrects_id` liên kết một đính chính với mục gốc. Kết quả chờ có các cột riêng cho hạn bắt buộc, ngày dự kiến và ngày đôn đốc. Ngoại lệ lịch khóa theo chuỗi và ngày gốc.

Revision `0003_deadline_management` triển khai `deadlines`, `deadline_versions`, `legal_rule_versions`, `deadline_events` và `deadline_alerts`. Gia hạn và điều chỉnh là bản ghi phiên bản với `kind` và khóa phiên bản gốc. Chỉ có một đề xuất chưa xử lý trên mỗi thời hạn. Khóa ghép giữ con trỏ mốc hiệu lực trong đúng thời hạn. Cảnh báo có khóa chống trùng theo phiên bản và ngưỡng.

Revision `0002_case_management` triển khai `case_types`, `cases`, `tags`, `case_tags`, `timeline_events` và `case_status_history`. Hồ sơ và danh mục dùng ID ổn định. Lịch sử dùng số thứ tự tăng khi ghi, ngày nghiệp vụ và thời điểm ghi UTC riêng. Mã quản lý có khóa so sánh không phân biệt hoa thường. Dữ liệu tìm kiếm bỏ dấu được cập nhật trong cùng giao dịch. Lưu trữ được biểu diễn bằng `archived_at` độc lập với trạng thái.

| Bảng | Khóa và dữ liệu chính |
| --- | --- |
| users, settings | ID người dùng ổn định. Quyền theo use case, cài đặt có kiểu và phạm vi workspace/người dùng. |
| case_types, cases | Mã loại duy nhất, nhóm báo cáo, trạng thái hiệu lực. Hồ sơ có UUID, mã chuẩn hóa duy nhất, số thụ lý, tên, khóa loại, ngày nhận/phân công, người và đơn vị, trạng thái, ưu tiên, tóm tắt, hướng xử lý, ghi chú tổng quan, cờ ghim, thời điểm lưu trữ/cập nhật/kết thúc, row_version. |
| case_status_history, tags, case_tags | Lịch sử trước/sau kèm lý do, người và thời điểm. Tên thẻ chuẩn hóa duy nhất. Khóa ghép cho liên kết thẻ. |
| deadline_types, deadlines | Danh mục loại, FK hồ sơ, nhóm pháp lý/nội bộ/nhắc việc, tên, phiên bản đang hiệu lực, trạng thái theo dõi và row_version. |
| deadline_versions | FK thời hạn, số phiên bản duy nhất trong thời hạn, FK quy tắc có thể trống, phiên bản tiền nhiệm, nguồn và căn cứ, văn bản tham chiếu, start_at/end_at, múi giờ, đơn vị/lượng hoặc mốc thủ công, ghi chú, dấu vết tính. |
| deadline_extensions, deadline_history | Gia hạn gắn cặp phiên bản trước/sau cùng thời hạn, số văn bản và lý do. Lịch sử ghi đề xuất, xác nhận, bác bỏ, gia hạn, điều chỉnh, tạm dừng, phục hồi, hoàn thành và hủy, kèm người và hai thời điểm nếu có. Số lần gia hạn tính từ gia hạn đã xác nhận. |
| legal_rules, legal_rule_versions | Mã duy nhất. Phiên bản giữ điều kiện, điểm bắt đầu, phép tính, căn cứ, hiệu lực, phạm vi và người/giờ kiểm chứng. Phiên bản nội dung bất biến, quyết định kiểm chứng hoặc thu hồi lưu qua sự kiện và audit. |
| notifications | FK thời hạn hoặc kết quả chờ, revision_key, quy tắc nhắc và occurrence_at. Khóa chống trùng theo nguồn, phiên bản và ngưỡng. Lưu thời điểm đọc, xử lý, hoãn, tạo và trạng thái thay thế. |
| tasks, task_checklists, task_dependencies, task_templates | Công việc gắn hồ sơ, ngày, trạng thái, ưu tiên, người làm, kết quả và ghi chú. Checklist có thứ tự. Khóa ghép các cạnh phụ thuộc, loại tự phụ thuộc và kiểm tra chu trình trong transaction. Mẫu theo loại hồ sơ tạo bản sao công việc. |
| pending_results, follow_up_history | Hồ sơ, yêu cầu, đơn vị, ngày/số công văn, hạn bắt buộc hoặc tham chiếu thời hạn liên quan, ngày dự kiến, ngày đôn đốc, trạng thái, ngày nhận, nội dung kết quả. Lịch sử từng lần đôn đốc và số lần suy ra. |
| calendar_events, timeline_events, notes | Lịch tạo thủ công có loại, thời gian, TZ, quy tắc lặp, ngoại lệ và FK hồ sơ tùy chọn. Projection lịch đọc mốc từ nguồn. Timeline/note có FK hồ sơ, tác giả, occurred_at và recorded_at. Phiên bản hoặc sự kiện đính chính giữ lịch sử. |
| documents, document_versions, pending_result_documents | Tài liệu gắn hồ sơ, loại, tên, số/ngày văn bản, ghi chú. Phiên bản có loại lưu trữ, đường dẫn hoặc object ID, thời gian thêm, kích thước và SHA-256 theo chính sách. Khóa ghép kết quả–tài liệu giới hạn trong cùng hồ sơ. |
| audit_logs, backup_history, saved_filters | Mã thao tác, actor, tài nguyên, outcome và thời gian. Lịch sử backup giữ ID, phiên bản định dạng và trạng thái xác minh. Bộ lọc đã lưu giữ module và tham số kiểm chứng. |
| alembic_version | Revision hiện tại do Alembic quản lý. Manifest backup có revision riêng để kiểm tra tương thích. |

## Toàn vẹn và truy vấn

- UUID ổn định cho thực thể, FK bật trên mọi kết nối và RESTRICT trên liên kết lịch sử. UNIQUE cho mã chuẩn hóa và phiên bản. CHECK cho enum, số không âm và khoảng thời gian hợp lệ. Kiểm tra ngữ nghĩa và quyền ở use case.
- FK ghép bảo đảm phiên bản hiện hành thuộc đúng deadline. Áp dụng tương tự cho cặp phiên bản gia hạn. Một transaction chốt xác nhận, cập nhật con trỏ và projection, ghi actor/audit và tạo timeline. So row_version hoặc phiên bản gốc trước khi chốt.
- Thời điểm tuyệt đối lưu dưới dạng số nguyên epoch UTC với một đơn vị thống nhất khi triển khai. Ngày nghiệp vụ lưu ISO date. Quy tắc giữ TZ IANA, độ chính xác và cách diễn giải ngày. Lưu UTC cho máy và hiển thị theo múi giờ workspace.
- Index dự kiến trên (archived_at, status, type_id), (case_id, status, id), projection thời hạn đang hiệu lực (state, effective_end_at, id), (case_id, occurred_at, id) và (status, follow_up_on, id). Dùng EXPLAIN QUERY PLAN trên dữ liệu giả lập trước khi giữ chỉ mục sản xuất.
- Phân kỳ migration theo [lộ trình](DEVELOPMENT_ROADMAP.md), không tạo bảng chưa có use case. Thực thi với khóa bảo trì và checkpoint đã xác minh. Nếu revision mới hơn ứng dụng thì từ chối mở ghi.
