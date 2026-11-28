# Sơ đồ ERD — Website quản lý dự án nhóm (Kanban)

```mermaid
erDiagram
    USERS ||--o{ PROJECT_MEMBERS : "tham gia"
    PROJECTS ||--o{ PROJECT_MEMBERS : "có thành viên"
    USERS ||--o{ PROJECTS : "sở hữu (owner_id)"
    PROJECTS ||--|| BOARDS : "có 1 board"
    BOARDS ||--o{ BOARD_COLUMNS : "gồm các cột"
    PROJECTS ||--o{ TASKS : "chứa"
    BOARD_COLUMNS |o--o{ TASKS : "đang nằm ở"
    TASKS |o--o{ TASKS : "task cha - task con (parent_id)"
    USERS |o--o{ TASKS : "phụ trách (assignee_id)"
    USERS |o--o{ TASKS : "tạo (creator_id)"
    PROJECTS ||--o{ LABELS : "định nghĩa"
    TASKS ||--o{ TASK_LABELS : ""
    LABELS ||--o{ TASK_LABELS : ""
    TASKS ||--o{ COMMENTS : "có"
    USERS |o--o{ COMMENTS : "viết"
    USERS ||--o{ NOTIFICATIONS : "nhận"
    TASKS |o--o{ NOTIFICATIONS : "liên quan"
    PROJECTS |o--o{ NOTIFICATIONS : "liên quan"
    PROJECTS ||--o{ ACTIVITY_LOGS : "ghi nhận"
    USERS |o--o{ ACTIVITY_LOGS : "thực hiện (actor_id)"

    USERS {
        int id PK
        string email UK
        string full_name
        string hashed_password
        bool is_active
        datetime created_at
        datetime updated_at
    }
    PROJECTS {
        int id PK
        string name
        text description
        int owner_id FK
        datetime created_at
        datetime updated_at
    }
    PROJECT_MEMBERS {
        int id PK
        int project_id FK
        int user_id FK
        enum role "owner | manager | member"
        datetime joined_at
    }
    BOARDS {
        int id PK
        int project_id FK,UK
        string name
    }
    BOARD_COLUMNS {
        int id PK
        int board_id FK
        string name
        int position
        enum status "todo | in_progress | review | done"
    }
    TASKS {
        int id PK
        int project_id FK
        int column_id FK
        int parent_id FK "NULL = task gốc"
        int assignee_id FK
        int creator_id FK
        string title
        text description
        enum task_type "feature | bug | story"
        enum priority "low | medium | high | urgent"
        enum status "todo | in_progress | review | done"
        datetime deadline
        int position "thứ tự trong cột"
        datetime completed_at
    }
    LABELS {
        int id PK
        int project_id FK
        string name "UK cùng project_id"
        string color
    }
    TASK_LABELS {
        int task_id PK,FK
        int label_id PK,FK
    }
    COMMENTS {
        int id PK
        int task_id FK
        int author_id FK
        text content
        datetime created_at
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        int project_id FK
        int task_id FK
        enum type
        string title
        text message
        bool is_read
        datetime created_at
    }
    ACTIVITY_LOGS {
        int id PK
        int project_id FK
        int actor_id FK
        string action
        string entity_type
        int entity_id
        json details
        datetime created_at
    }
```

## Quy tắc xóa (ON DELETE)

| Quan hệ | Hành vi | Lý do |
|---|---|---|
| Project → Board, Column, Task, Label, Member, ActivityLog | CASCADE | Xóa dự án thì xóa toàn bộ dữ liệu bên trong |
| Task cha → Task con | CASCADE | Task con không tồn tại độc lập (Composite) |
| Task → Comment, TaskLabel, Notification | CASCADE | Dữ liệu phụ thuộc task |
| User → Task.assignee / creator, Comment.author, ActivityLog.actor | SET NULL | Giữ lại lịch sử công việc khi user bị xóa |
| User → Project.owner | RESTRICT | Phải chuyển quyền sở hữu trước khi xóa user |
| Column → Task.column_id | SET NULL | Không mất task khi xóa cột |

## Ghi chú thiết kế
- **Thực thể Column** được đặt tên lớp `BoardColumn`, bảng `board_columns`, để tránh trùng `sqlalchemy.Column` và từ khóa SQL `COLUMN`.
- **`board_columns.status`** ánh xạ cột sang trạng thái. Khi kéo task sang cột khác, `MoveTaskCommand` lấy `status` của cột đích và hỏi **State** xem có được chuyển trạng thái không.
- **`tasks.status`** được lưu riêng, không suy ra từ cột, để State pattern kiểm soát vòng đời và thống kê truy vấn nhanh.
- **`tasks.position`** không đặt unique để việc sắp xếp lại (đổi chỗ) không vi phạm ràng buộc giữa chừng.
- **Enum** lưu dạng `VARCHAR(32)` theo *value* (`native_enum=False`), chạy giống nhau trên SQLite và PostgreSQL và dễ thêm giá trị mới.
