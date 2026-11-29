# Sơ đồ tuần tự

Hai luồng chính cho thấy nhiều pattern phối hợp trong một thao tác của người dùng:

1. [Kéo task sang cột khác](#1-kéo-task-sang-cột-khác) — Command, Proxy, State, Repository + Unit of Work, Observer.
2. [Giao việc kèm thông báo realtime](#2-giao-việc-kèm-thông-báo-realtime) — Proxy, Observer, Strategy (kênh gửi), WebSocket.

Kèm theo là [luồng hoàn tác](#3-hoàn-tác-lần-kéo-thả-gần-nhất) để minh họa `undo()` của Command.

> Tên participant khớp với lớp trong mã nguồn. Mũi tên nét đứt là kết quả trả về hoặc lỗi được ném ngược lên
> (lỗi nghiệp vụ được `app/controllers/error_handlers.py` chuyển thành JSON `{"error": {code, message, details}}`).

---

## 1. Kéo task sang cột khác

Người dùng kéo thẻ "API đăng nhập" từ **To Do** sang **In Progress** trên board.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as BoardPage<br/>(React + dnd-kit)
    participant R as Controller<br/>POST /tasks/{id}/move
    participant H as CommandHistory<br/>(Invoker, của user)
    participant C as MoveTaskCommand
    participant P as TaskAccessProxy
    participant AC as ProjectAccessChecker
    participant S as TaskService
    participant L as TaskLifecycle<br/>(State)
    participant DB as Repository<br/>+ UnitOfWork
    participant Bus as EventBus
    participant NH as NotificationHandler
    participant AL as ActivityLogHandler

    U->>FE: thả thẻ vào cột "In Progress"
    FE->>FE: onDragEnd: xác định cột và vị trí đích
    alt cột đích không nằm trong allowed_statuses của thẻ
        FE-->>U: toast "Không thể chuyển...", không gọi API
    else hợp lệ theo dữ liệu frontend
        FE->>FE: cập nhật lạc quan, khóa kéo thả trong lúc lưu
        FE->>R: POST /api/tasks/{id}/move {column_id, position}
        R->>H: execute(MoveTaskCommand.to_column(...), receiver)
        H->>C: execute(receiver = TaskAccessProxy)
        C->>P: move_task(task_id, TaskMove)
        P->>DB: TaskRepository.get_project_id(task_id)
        P->>AC: ensure(project_id, MOVE_TASK)
        opt không phải thành viên / không đủ quyền
            AC-->>FE: PermissionDeniedError → 403
        end
        P->>S: move_task(task_id, data)
        S->>DB: lấy task, lấy cột, kiểm tra cột thuộc board của dự án
        S->>DB: list_child_statuses(task_id)
        S->>L: transition_to(column.status)
        alt bước chuyển không hợp lệ (vd: To Do → Done)
            L-->>H: InvalidTransitionError
            Note over H: lệnh KHÔNG được ghi vào lịch sử
            H-->>FE: 409 invalid_transition + details.allowed
            FE-->>U: toast lỗi, tải lại board (hoàn nguyên)
        else hợp lệ
            L->>L: on_exit(cũ) → set_state → on_enter(mới)<br/>(vào Done thì ghi completed_at)
            S->>DB: list_by_column(cột nguồn, cột đích), đánh số lại vị trí
            S->>DB: UnitOfWork.commit()
            S->>Bus: publish(TaskStatusChanged)
            Bus->>NH: on_task_status_changed(event)
            Note over NH: lưu Notification cho assignee + creator (trừ người kéo)<br/>rồi đẩy qua WebSocket (xem luồng 2)
            Bus->>AL: handle(event) → ghi ActivityLog "task.status_changed"
            S-->>C: TaskMoveResult (from_* và to_*)
            C->>C: last_result = kết quả (dùng cho undo)
            H->>H: đẩy lệnh vào ngăn undo, xóa ngăn redo
            H-->>FE: 200 TaskMoveResult
            FE->>R: GET /projects/{id}/board và GET /commands/history
            FE-->>U: board cập nhật, nút "Hoàn tác" bật
        end
    end
```

**Các điểm cần lưu ý**

| Bước | Giải thích |
|---|---|
| 2–3 | Frontend kiểm tra sớm bằng `allowed_statuses` (do State ở backend tính sẵn cho từng thẻ) để phản hồi ngay, nhưng **backend vẫn là nơi quyết định** (bước 15–19). |
| 6–8 | Command không giữ service: receiver (Proxy) được truyền vào mỗi lần chạy. |
| 9–11 | Proxy tìm dự án của task rồi kiểm tra vai trò trước khi cho vào `TaskService`. |
| 15–19 | **State quyết định** có được chuyển không; **Command chỉ đóng gói** hành động. Lệnh bị từ chối không vào lịch sử. |
| 20–21 | Đánh số lại vị trí ở cả cột nguồn và cột đích rồi commit một lần (Unit of Work). |
| 22–24 | Event phát **sau** commit. Mỗi handler mở session riêng; handler lỗi chỉ ghi log, không làm hỏng request. |
| 25–27 | `TaskMoveResult` chứa vị trí cũ → `undo()` dùng để đưa task về đúng chỗ; lệnh vào ngăn undo. |

---

## 2. Giao việc kèm thông báo realtime

Owner A mở popup chi tiết task, chọn người phụ trách là Member B rồi bấm **Lưu thay đổi**.
B đang mở ứng dụng ở một trình duyệt khác.

```mermaid
sequenceDiagram
    autonumber
    actor A as Owner A
    participant FA as TaskDetailModal<br/>(trình duyệt A)
    participant R as Controller<br/>PATCH /tasks/{id}
    participant P as TaskAccessProxy
    participant S as TaskService
    participant DB as Repository<br/>+ UnitOfWork
    participant Bus as EventBus
    participant NH as NotificationHandler
    participant D as NotificationDispatcher
    participant IA as InAppChannel
    participant EM as Email channel<br/>(Console / SMTP)
    participant CM as ConnectionManager
    participant AL as ActivityLogHandler
    participant FB as NotificationContext<br/>(trình duyệt B)
    actor B as Member B

    Note over FB,CM: Khi đăng nhập, B mở WebSocket /api/ws?token=JWT<br/>→ ConnectionManager.connect(B)

    A->>FA: chọn người phụ trách = B, bấm "Lưu thay đổi"
    FA->>R: PATCH /api/tasks/{id} {"assignee_id": B}
    R->>P: update_task(task_id, data)
    P->>P: ensure(project_id, UPDATE_TASK)
    P->>S: update_task(task_id, data)
    S->>DB: lấy task, ghi nhớ assignee cũ
    S->>DB: get_membership(project_id, B)
    alt B không phải thành viên dự án
        S-->>FA: BusinessRuleError → 400
    else hợp lệ
        S->>DB: gán assignee_id = B, UnitOfWork.commit()
        S->>Bus: publish(TaskAssigned)
        Bus->>NH: on_task_assigned(event)
        NH->>DB: (session riêng) lấy tên A và thông tin B
        NH->>DB: NotificationRepository.add(...), commit
        NH->>D: dispatch(NotificationMessage)
        D->>IA: send(message)
        IA->>CM: send_to_user(B, {"type": "notification", "data": ...})
        CM-->>FB: WebSocket frame
        FB-->>B: toast "Bạn được giao việc", chuông +1<br/>(board của B tự tải lại nếu đang mở dự án)
        D->>EM: send(message) — TASK_ASSIGNED là loại cần gửi email
        EM-->>D: Console ghi log / SMTP gửi trong thread riêng
        Bus->>AL: handle(event) → ghi ActivityLog "task.assigned"
        S->>DB: get_task() → dựng TaskDetail (Composite tính progress)
        S-->>FA: 200 TaskDetail
        FA-->>A: toast "Đã lưu thay đổi"
    end

    B->>FB: bấm vào thông báo trong chuông
    FB->>R: POST /api/notifications/{id}/read
    FB-->>B: mở /projects/{project_id}?task={id} → popup chi tiết task
```

**Các điểm cần lưu ý**

| Bước | Giải thích |
|---|---|
| 4 | Proxy kiểm tra quyền `UPDATE_TASK` (Member cũng có quyền này). |
| 7–8 | Ràng buộc *dữ liệu* (người được giao phải là thành viên) nằm ở Service, không ở Proxy. |
| 9–10 | Commit xong mới phát `TaskAssigned` → handler đọc được dữ liệu đã lưu. |
| 11–14 | `NotificationHandler` (Observer) quyết định *gửi gì cho ai*: bỏ qua chính người thực hiện, lưu Notification trước khi gửi để client nhận realtime có thể gọi API đọc lại ngay. |
| 15–20 | `NotificationDispatcher` (Context của Strategy) gửi qua **mọi kênh hỗ trợ loại thông báo**: in-app cho mọi loại, email chỉ cho loại quan trọng. Một kênh lỗi không chặn kênh khác. |
| 21 | `ActivityLogHandler` đăng ký với lớp gốc `DomainEvent` nên nhận cả event này mà Service không cần biết. |
| 25–27 | Bấm thông báo: đánh dấu đã đọc rồi mở đúng task trên board. |

Nếu A tự giao việc cho chính mình thì không có thông báo nào (người thực hiện bị loại khỏi danh sách nhận).

**Biến thể – tự động phân công.** `POST /api/tasks/{id}/auto-assign {"strategy": "least_busy"}` đi qua
`AssignmentAccessProxy` → `AssignmentService` → `AssignmentAdvisor.suggest()` (Strategy chọn người) →
`TaskService.update_task()`; từ bước 5 trở đi giống hệt sơ đồ trên.

---

## 3. Hoàn tác lần kéo thả gần nhất

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as BoardPage
    participant R as Controller<br/>POST /commands/undo
    participant H as CommandHistory
    participant C as MoveTaskCommand
    participant P as TaskAccessProxy
    participant S as TaskService
    participant L as TaskLifecycle

    U->>FE: bấm "Hoàn tác" hoặc Ctrl+Z
    FE->>R: POST /api/commands/undo
    R->>H: undo(receiver = TaskAccessProxy mới của request này)
    alt ngăn undo rỗng
        H-->>FE: 409 nothing_to_undo
    else có lệnh
        H->>C: undo(receiver)
        C->>P: move_task(task_id, cột cũ, vị trí cũ từ last_result)
        P->>P: kiểm tra quyền MOVE_TASK (có thể đã bị xóa khỏi dự án → 403)
        P->>S: move_task(...)
        S->>L: transition_to(trạng thái cũ)
        alt bước lùi không hợp lệ (vd: hoàn tác "Done → In Progress")
            L-->>H: InvalidTransitionError → 409
            Note over H: lệnh VẪN nằm trong ngăn undo
        else hợp lệ
            S-->>C: TaskMoveResult
            H->>H: chuyển lệnh sang ngăn redo
            H-->>FE: 200 {description, can_undo, can_redo}
            FE-->>U: toast "Đã hoàn tác", tải lại board
        end
    end
```

Hoàn tác **cũng là một lần chuyển trạng thái**, nên vẫn đi qua Proxy và State, và vẫn phát `TaskStatusChanged`
(người liên quan nhận thông báo, nhật ký ghi lại) giống một thao tác bình thường.
