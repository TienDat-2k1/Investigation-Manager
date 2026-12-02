# ERD logic

Trong schema Phase 3, `deadline_versions` chứa thông tin gia hạn và điều chỉnh, `deadline_events` chứa lịch sử thao tác, và `deadline_alerts` lưu cảnh báo. Sơ đồ bên dưới còn mô tả các thực thể logic cho những giai đoạn tiếp theo.

Tên thực thể tương ứng với [lược đồ](DATABASE_SCHEMA.md). Các đường quan hệ dưới đây thể hiện những khóa nghiệp vụ chính. Khóa tác giả và bảng cấu hình độc lập được mô tả trong lược đồ.

## Hồ sơ và thời hạn

```mermaid
erDiagram
    CASE_TYPES ||--o{ CASES : "loại"
    CASES ||--o{ CASE_STATUS_HISTORY : "chuyển trạng thái"
    CASES ||--o{ CASE_TAGS : "gắn thẻ"
    TAGS ||--o{ CASE_TAGS : "phân loại"
    CASES ||--o{ DEADLINES : "theo dõi"
    DEADLINE_TYPES ||--o{ DEADLINES : "phân nhóm"
    DEADLINES ||--o{ DEADLINE_VERSIONS : "tạo phiên bản"
    DEADLINES o|--o| DEADLINE_VERSIONS : "trỏ đến bản hiệu lực"
    DEADLINES ||--o{ DEADLINE_EXTENSIONS : "gia hạn"
    DEADLINES ||--o{ DEADLINE_HISTORY : "ghi sự kiện"
    LEGAL_RULES ||--o{ LEGAL_RULE_VERSIONS : "phiên bản hóa"
    LEGAL_RULE_VERSIONS o|--o{ DEADLINE_VERSIONS : "làm căn cứ"
    DEADLINES o|--o{ NOTIFICATIONS : "phát sinh"
    USERS ||--o{ AUDIT_LOGS : "thực hiện"
```

## Công việc, tài liệu và lịch

```mermaid
erDiagram
    CASES ||--o{ TASKS : "giao việc"
    TASKS ||--o{ TASK_CHECKLISTS : "chia đầu mục"
    TASKS ||--o{ TASK_DEPENDENCIES : "công việc"
    TASKS ||--o{ TASK_DEPENDENCIES : "điều kiện trước"
    CASE_TYPES ||--o{ TASK_TEMPLATES : "cung cấp mẫu"
    CASES ||--o{ PENDING_RESULTS : "đợi kết quả"
    PENDING_RESULTS ||--o{ FOLLOW_UP_HISTORY : "đôn đốc"
    PENDING_RESULTS o|--o{ NOTIFICATIONS : "nhắc việc"
    CASES o|--o{ CALENDAR_EVENTS : "lịch nhập tay"
    CASES ||--o{ TIMELINE_EVENTS : "diễn biến"
    CASES ||--o{ NOTES : "ghi chú"
    CASES ||--o{ DOCUMENTS : "liên kết"
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : "phiên bản"
    DOCUMENTS ||--o{ PENDING_RESULT_DOCUMENTS : "tài liệu"
    PENDING_RESULTS ||--o{ PENDING_RESULT_DOCUMENTS : "tham chiếu"
```

Mỗi thông báo phải có đúng một nguồn. Phiên bản đang hiệu lực có thể trống cho đến khi xác nhận. Sự kiện lịch sinh từ thời hạn, công việc và ngày đôn đốc là projection. Một tài liệu liên kết kết quả phải thuộc cùng hồ sơ.
