# Design Pattern trong đồ án Kanban

Tài liệu này mô tả **9 pattern** được dùng trong backend, mỗi pattern gắn với một tính năng thật.
Mỗi mục gồm: vai trò các lớp, sơ đồ lớp (Mermaid), lý do chọn và test chứng minh.

> Tên lớp, phương thức trong sơ đồ khớp với mã nguồn. Đường dẫn file ghi ở cột "Vị trí".
> Sơ đồ chỉ giữ các thành phần cần để hiểu pattern, không liệt kê mọi thuộc tính.

## Mục lục

1. [Bảng ánh xạ Pattern → Tính năng → Lý do](#bảng-ánh-xạ-pattern--tính-năng--lý-do)
2. [Repository + Unit of Work](#1-repository--unit-of-work)
3. [Facade](#2-facade--projectfacade)
4. [Proxy](#3-proxy--projectaccessproxy-taskaccessproxy)
5. [Factory](#4-factory--taskfactory)
6. [Composite](#5-composite--task-chacon)
7. [State](#6-state--vòng-đời-task)
8. [Command](#7-command--kéo-thả-hoàn-tác-làm-lại)
9. [Observer](#8-observer--eventbus)
10. [Strategy (3 nhóm)](#9-strategy)
11. [Các pattern phối hợp với nhau](#10-các-pattern-phối-hợp-với-nhau)

---

## Bảng ánh xạ Pattern → Tính năng → Lý do

| # | Pattern | Lớp chính | Tính năng | Lý do chọn | Test chứng minh |
|---|---|---|---|---|---|
| 1 | **Repository** + Unit of Work | `BaseRepository[T]`, `TaskRepository`, `StatisticsRepository`…, `UnitOfWork` | Mọi truy cập DB | Service không viết truy vấn; đổi DB/cách truy vấn không ảnh hưởng nghiệp vụ; repository chỉ `flush`, service quyết định `commit` → một request là một transaction | `test_models.py`, `test_project_facade.py` |
| 2 | **Facade** | `ProjectFacade` | Tạo dự án kèm Board + 4 cột mặc định + Owner | Quy trình nhiều bước, nhiều bảng, phải nguyên tử; Controller chỉ gọi một hàm `create_project()` | `test_project_facade.py` (rollback khi lỗi giữa chừng) |
| 3 | **Proxy** (Protection) | `ProjectAccessProxy`, `TaskAccessProxy`, `StatisticsAccessProxy`, `AssignmentAccessProxy` | Phân quyền Owner / Manager / Member | Tách "ai được làm" khỏi "làm thế nào"; bảng quyền nằm một chỗ; Controller nhận interface nên không biết đang gọi Proxy | `test_project_access_proxy.py` (ma trận 4 vai trò × 9 hành động, RealSubject không được gọi khi bị từ chối) |
| 4 | **Factory** | `TaskFactory`, `FeatureTaskCreator`, `BugTaskCreator`, `StoryTaskCreator` | Tạo task theo loại Feature / Bug / Story | Mỗi loại có quy tắc riêng (ưu tiên mặc định, loại cha hợp lệ, mô tả bắt buộc); thêm loại mới không sửa Service (Open/Closed) | `test_task_factory.py` |
| 5 | **Composite** | `TaskComponent`, `TaskLeaf`, `TaskComposite` | Task cha/con, % tiến độ task cha | Cây nhiều cấp; client gọi `progress()` như nhau cho lá và cây | `test_task_composite.py` |
| 6 | **State** | `TaskLifecycle`, `TodoState`, `InProgressState`, `ReviewState`, `DoneState` | Vòng đời task, chặn chuyển trạng thái sai | Quy tắc nằm trong từng lớp trạng thái thay vì if/elif rải rác; thêm trạng thái = thêm lớp | `test_task_state.py` (đủ 12 cặp chuyển) |
| 7 | **Command** | `MoveTaskCommand`, `CommandHistory`, `CommandHistoryRegistry` | Kéo thả, hoàn tác / làm lại theo từng người dùng | Biến hành động thành đối tượng lưu được → undo/redo | `test_command.py`, `test_realtime_api.py` |
| 8 | **Observer** | `EventBus`, `NotificationHandler`, `ActivityLogHandler`, các `DomainEvent` | Thông báo realtime, nhắc việc sắp đến hạn, nhật ký hoạt động | Service chỉ phát "điều đã xảy ra"; các module không gọi trực tiếp nhau; thêm phản ứng mới = thêm handler, thêm nguồn sự kiện mới = thêm publisher | `test_event_bus.py`, `test_event_handlers.py`, `test_deadline_reminder.py` |
| 9a | **Strategy** – kênh gửi | `NotificationChannel`, `InAppChannel`, `ConsoleEmailChannel`, `SmtpEmailChannel`, `NotificationDispatcher` | Gửi thông báo in-app (WebSocket) / email | Handler quyết định "gửi gì cho ai", strategy quyết định "gửi bằng cách nào"; chọn email thật/giả lập theo `.env` | `test_notification_channels.py` |
| 9b | **Strategy** – thống kê | `StatisticStrategy` + 5 lớp, `StatisticsCalculator` | Theo trạng thái, theo thành viên, tỉ lệ hoàn thành, trễ hạn, tiến độ theo thời gian | Mỗi cách tính là một lớp, cùng định dạng `ChartData`; thêm biểu đồ = thêm lớp | `test_statistics_strategies.py` |
| 9c | **Strategy** – phân công | `AssignmentStrategy`, `RoundRobinStrategy`, `LeastBusyStrategy`, `AssignmentAdvisor` | Gợi ý / tự động giao việc | Thuật toán chọn người thay đổi theo nhu cầu nhóm; strategy là hàm thuần nên test không cần DB | `test_assignment_strategies.py` |

---

## 1. Repository + Unit of Work

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Repository tổng quát | `BaseRepository[ModelT]` | `app/model/repositories/base.py` |
| Repository cụ thể | `UserRepository`, `ProjectRepository`, `ProjectMemberRepository`, `BoardRepository`, `TaskRepository`, `CommentRepository`, `NotificationRepository`, `ActivityLogRepository` | `app/model/repositories/*.py` |
| Truy vấn tổng hợp | `StatisticsRepository` | `app/model/repositories/statistics_repository.py` |
| Ranh giới transaction | `UnitOfWork` | `app/model/repositories/unit_of_work.py` |

```mermaid
classDiagram
    class BaseRepository~ModelT~ {
        #session: AsyncSession
        +get(entity_id) ModelT
        +exists(entity_id) bool
        +add(entity) ModelT
        +delete(entity) None
    }
    class TaskRepository {
        +get_project_id(task_id) int
        +list_by_project(project_id) list~Task~
        +list_by_column(column_id) list~Task~
        +list_child_statuses(parent_id) list~TaskStatus~
        +next_position(column_id) int
    }
    class BoardRepository {
        +create_with_columns(project_id, name, columns) Board
        +get_by_project(project_id) Board
        +get_column(column_id) BoardColumn
        +first_column_with_status(board_id, status) BoardColumn
    }
    class ProjectRepository {
        +get_detail(project_id) Project
        +list_memberships_of_user(user_id) list~ProjectMember~
    }
    class UnitOfWork {
        -session: AsyncSession
        +commit() None
        +rollback() None
    }
    class TaskService {
        +create_task(project_id, data, creator_id)
        +move_task(task_id, data)
    }

    BaseRepository <|-- TaskRepository
    BaseRepository <|-- BoardRepository
    BaseRepository <|-- ProjectRepository
    TaskService --> TaskRepository : đọc / ghi
    TaskService --> BoardRepository
    TaskService --> UnitOfWork : commit sau khi xong
    note for UnitOfWork "Mọi repository trong một request dùng chung\nmột AsyncSession (FastAPI cache get_db),\nnên một commit lưu tất cả cùng lúc."
```

**Lý do chọn.** Kiến trúc yêu cầu *Service không truy vấn DB trực tiếp*. Repository gom truy vấn ORM vào một chỗ; Service chỉ thao tác với đối tượng. Repository **chỉ `flush`** (để có id), còn **quyết định `commit`** thuộc về Service/Facade thông qua `UnitOfWork` — nhờ vậy một nghiệp vụ nhiều bước là một transaction duy nhất.

---

## 2. Facade – `ProjectFacade`

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Facade | `ProjectFacade` | `app/model/patterns/facade/project_facade.py` |
| Hệ thống con | `ProjectRepository`, `ProjectMemberRepository`, `BoardRepository`, `UnitOfWork`, `EventBus` | |
| Client | Controller `POST /api/projects` | `app/controllers/project_controller.py` |

```mermaid
classDiagram
    class ProjectController {
        +create_project(data, current_user)
    }
    class ProjectFacade {
        -DEFAULT_COLUMNS
        +create_project(owner, data) Project
    }
    class ProjectRepository {
        +add(project)
        +get_detail(project_id)
    }
    class ProjectMemberRepository {
        +add(member)
    }
    class BoardRepository {
        +create_with_columns(project_id, name, columns)
    }
    class UnitOfWork {
        +commit()
        +rollback()
    }
    class EventBus {
        +publish(event)
    }

    ProjectController --> ProjectFacade : một lời gọi duy nhất
    ProjectFacade --> ProjectRepository : 1. tạo Project
    ProjectFacade --> ProjectMemberRepository : 2. thêm Owner
    ProjectFacade --> BoardRepository : 3. Board + 4 cột
    ProjectFacade --> UnitOfWork : 4. commit / rollback
    ProjectFacade --> EventBus : 5. phát ProjectCreated
```

**Lý do chọn.** Tạo dự án gồm 4 bước trên 4 bảng (`projects`, `project_members`, `boards`, `board_columns`) và phải **nguyên tử**: lỗi ở bước nào cũng phải hủy toàn bộ. Facade che giấu thứ tự, các thành phần và transaction; Controller chỉ gọi `create_project()`. Danh sách cột mặc định `To Do / In Progress / Review / Done` nằm trong Facade.

**Test.** `test_create_project_rolls_back_everything_on_failure` giả lập lỗi ở bước tạo board → không còn Project hay ProjectMember nào trong DB.

---

## 3. Proxy – `ProjectAccessProxy`, `TaskAccessProxy`

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Subject | `AbstractProjectService`, `AbstractTaskService` | `app/model/services/project_service.py`, `task_service.py` |
| RealSubject | `ProjectService`, `TaskService` | như trên |
| Proxy | `ProjectAccessProxy`, `TaskAccessProxy` (và `StatisticsAccessProxy`, `AssignmentAccessProxy`) | `app/model/patterns/proxy/` |
| Logic kiểm tra dùng chung | `ProjectAccessChecker` + bảng `ROLE_PERMISSIONS` | `access_checker.py`, `permissions.py` |

```mermaid
classDiagram
    class AbstractTaskService {
        <<abstract>>
        +get_board(project_id)
        +create_task(project_id, data, creator_id)
        +update_task(task_id, data)
        +delete_task(task_id)
        +move_task(task_id, data)
        +change_status(task_id, status)
        +add_comment(task_id, data, author_id)
    }
    class TaskService {
        +move_task(task_id, data)
    }
    class TaskAccessProxy {
        -real: AbstractTaskService
        -checker: ProjectAccessChecker
        -_ensure_on_task(task_id, permission)
        +move_task(task_id, data)
    }
    class ProjectAccessChecker {
        +get_role(project_id) ProjectRole
        +ensure(project_id, permission) ProjectRole
    }
    class ProjectPermission {
        <<enumeration>>
        VIEW_PROJECT
        UPDATE_PROJECT
        DELETE_PROJECT
        MANAGE_MEMBERS
        ASSIGN_ROLE
        CREATE_TASK
        UPDATE_TASK
        DELETE_TASK
        MOVE_TASK
        COMMENT_TASK
    }
    class TaskController {
        +move_task(task_id, data, service)
    }

    AbstractTaskService <|-- TaskService
    AbstractTaskService <|-- TaskAccessProxy
    TaskAccessProxy o-- TaskService : ủy quyền khi đủ quyền
    TaskAccessProxy --> ProjectAccessChecker
    ProjectAccessChecker ..> ProjectPermission : ROLE_PERMISSIONS
    TaskController --> AbstractTaskService : DI trả về Proxy
```

Bảng quyền (`app/model/patterns/proxy/permissions.py`):

| Quyền | Owner | Manager | Member |
|---|:-:|:-:|:-:|
| Xem dự án, board, task, thống kê | ✓ | ✓ | ✓ |
| Tạo / sửa / kéo thả / bình luận task | ✓ | ✓ | ✓ |
| Sửa dự án, mời / xóa thành viên thường, xóa task | ✓ | ✓ | |
| Đổi vai trò, mời Manager, xóa dự án | ✓ | | |

**Lý do chọn.** Proxy có **cùng interface** với service thật nên Controller không biết mình đang gọi Proxy — DI (`app/controllers/dependencies.py`) trả về kiểu `AbstractTaskService`. Phân chia trách nhiệm:
- **Proxy**: quy tắc theo *vai trò* → 403 (vd: Member không được xóa task).
- **Service**: ràng buộc *dữ liệu* đúng với mọi người gọi → 400/404/409 (vd: không xóa được Owner, không thêm trùng thành viên).

**Test.** `test_project_access_proxy.py` thay RealSubject bằng `SpyProjectService` và chạy ma trận vai trò × hành động: khi bị từ chối, RealSubject **không hề được gọi**.

---

## 4. Factory – `TaskFactory`

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Factory | `TaskFactory` | `app/model/patterns/factory/task_factory.py` |
| Creator trừu tượng | `TaskCreator` | như trên |
| Concrete Creator | `FeatureTaskCreator`, `BugTaskCreator`, `StoryTaskCreator` | như trên |
| Sản phẩm | `Task` (entity) | `app/model/entities/task.py` |

```mermaid
classDiagram
    class TaskFactory {
        -creators: dict
        +register(creator) None
        +supported_types() list~TaskType~
        +create(data, project_id, column_id, creator_id, position, parent) Task
    }
    class TaskCreator {
        <<abstract>>
        +task_type: TaskType
        +default_priority: TaskPriority
        +allowed_parent_types: frozenset
        +create(data, ...) Task
        #validate(data) None
        #prepare_description(description) str
    }
    class FeatureTaskCreator {
        default_priority = MEDIUM
        allowed_parent_types = STORY, FEATURE
    }
    class BugTaskCreator {
        default_priority = HIGH
        allowed_parent_types = STORY, FEATURE
        #validate(data) bắt buộc mô tả
    }
    class StoryTaskCreator {
        allowed_parent_types = rỗng
        #prepare_description(d) mẫu user story
    }
    class Task
    class TaskService

    TaskCreator <|-- FeatureTaskCreator
    TaskCreator <|-- BugTaskCreator
    TaskCreator <|-- StoryTaskCreator
    TaskFactory o-- TaskCreator : tra theo task_type
    TaskCreator ..> Task : tạo
    TaskService --> TaskFactory : factory.create(...)
```

| Loại | Ưu tiên mặc định | Được làm con của | Quy tắc riêng |
|---|---|---|---|
| Story | Trung bình | — (luôn là gốc) | Không có mô tả → điền mẫu "Là <vai trò>, tôi muốn…" |
| Feature | Trung bình | Story, Feature | |
| Bug | Cao | Story, Feature | Bắt buộc mô tả các bước tái hiện |

**Lý do chọn.** Service chỉ gọi `factory.create(...)`, không có `if/elif` theo loại. Thêm loại mới (vd: Epic) = viết thêm một Creator rồi `register()` — **không sửa** `TaskFactory` hay `TaskService` (Open/Closed). Test `test_factory_is_open_for_extension` minh họa việc này.

---

## 5. Composite – task cha/con

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Component | `TaskComponent` | `app/model/patterns/composite/task_component.py` |
| Leaf | `TaskLeaf` | như trên |
| Composite | `TaskComposite` | như trên |
| Dựng cây | `build_task_forest(tasks)` | như trên |

```mermaid
classDiagram
    class TaskComponent {
        <<abstract>>
        +task: Task
        +task_id: int
        +is_done: bool
        +progress() float*
        +children() list~TaskComponent~
        +is_composite() bool
        +completed_children() int
        +count_descendants() int
    }
    class TaskLeaf {
        +progress() float
    }
    class TaskComposite {
        -children: list~TaskComponent~
        +add(child) None
        +remove(child) None
        +children() list~TaskComponent~
        +progress() float
    }

    TaskComponent <|-- TaskLeaf
    TaskComponent <|-- TaskComposite
    TaskComposite o-- "0..*" TaskComponent : con
    note for TaskLeaf "100 nếu Done, ngược lại 0"
    note for TaskComposite "Trung bình progress() của các con trực tiếp,\ntính đệ quy xuống mọi cấp"
```

**Ví dụ.** Cha có con A (Done = 100%) và con B (2 cháu, 1 Done = 50%) → cha = (100 + 50) / 2 = **75%**.

**Lý do chọn.** Board, popup chi tiết và thống kê đều gọi `component.progress()` mà không cần biết task là lá hay cây nhiều cấp. `build_task_forest` dựng toàn bộ cây từ **một truy vấn** danh sách task phẳng (không lazy-load, không N+1).

---

## 6. State – vòng đời task

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Context | `TaskLifecycle` | `app/model/patterns/state/task_state.py` |
| State trừu tượng | `TaskState` | như trên |
| Concrete State | `TodoState`, `InProgressState`, `ReviewState`, `DoneState` | như trên |

```mermaid
classDiagram
    class TaskLifecycle {
        +task: Task
        +subtask_statuses: tuple
        +state: TaskState
        +set_state(state) None
        +can_transition_to(target) bool
        +allowed_next() list~TaskStatus~
        +transition_to(target) None
    }
    class TaskState {
        <<abstract>>
        +status: TaskStatus
        +allowed_targets: frozenset
        +can_transition_to(target) bool
        +transition_to(context, target) None
        #check_can_enter(context) None
        #on_enter(context) None
        #on_exit(context) None
    }
    class TodoState {
        allowed_targets = IN_PROGRESS
    }
    class InProgressState {
        allowed_targets = TODO, REVIEW
    }
    class ReviewState {
        allowed_targets = IN_PROGRESS, DONE
    }
    class DoneState {
        allowed_targets = REVIEW, IN_PROGRESS
        #check_can_enter() mọi task con phải Done
        #on_enter() ghi completed_at
        #on_exit() xóa completed_at
    }

    TaskLifecycle o-- TaskState : trạng thái hiện tại
    TaskState <|-- TodoState
    TaskState <|-- InProgressState
    TaskState <|-- ReviewState
    TaskState <|-- DoneState
```

Sơ đồ chuyển trạng thái được phép:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> ToDo
    ToDo --> InProgress
    InProgress --> ToDo
    InProgress --> Review
    Review --> InProgress
    Review --> Done : mọi task con đã Done
    Done --> Review : mở lại
    Done --> InProgress : mở lại
```

**Lý do chọn.** Quy tắc nằm trong từng lớp trạng thái thay vì một chuỗi `if/elif` rải rác. Bước chuyển không hợp lệ (vd: To Do → Done) ném `InvalidTransitionError` → HTTP **409** kèm danh sách bước hợp lệ. Mọi thay đổi trạng thái (kéo thả, nút đổi trạng thái, hoàn tác) **đều phải qua** `TaskLifecycle`. `PATCH /tasks/{id}` cố ý không nhận trường `status`.

**Test.** `test_transition_matrix` kiểm tra đủ 12 cặp chuyển (7 hợp lệ, 5 bị chặn); khi bị chặn, trạng thái giữ nguyên.

---

## 7. Command – kéo thả, hoàn tác, làm lại

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Command | `TaskCommand` | `app/model/patterns/command/base.py` |
| Concrete Command | `MoveTaskCommand` | `move_task_command.py` |
| Receiver | `AbstractTaskService` (thực tế: `TaskAccessProxy` → `TaskService`) | `app/model/services/task_service.py` |
| Invoker | `CommandHistory` (mỗi người dùng một bản), `CommandHistoryRegistry` | `history.py` |
| Client | Controller `POST /tasks/{id}/move`, `/status`, `/commands/undo`, `/commands/redo` | `app/controllers/task_controller.py`, `command_controller.py` |

```mermaid
classDiagram
    class TaskCommand {
        <<abstract>>
        +description: str
        +execute(receiver) TaskMoveResult*
        +undo(receiver) TaskMoveResult*
    }
    class MoveTaskCommand {
        +task_id: int
        +column_id: int
        +position: int
        +status: TaskStatus
        +last_result: TaskMoveResult
        +to_column(task_id, column_id, position) MoveTaskCommand$
        +to_status(task_id, status) MoveTaskCommand$
        +execute(receiver) TaskMoveResult
        +undo(receiver) TaskMoveResult
    }
    class CommandHistory {
        -undo_stack: deque
        -redo_stack: list
        -lock: asyncio.Lock
        +can_undo: bool
        +can_redo: bool
        +execute(command, receiver) TaskMoveResult
        +undo(receiver) tuple
        +redo(receiver) tuple
    }
    class CommandHistoryRegistry {
        +for_user(user_id) CommandHistory
    }
    class AbstractTaskService {
        <<abstract>>
        +move_task(task_id, data)
        +change_status(task_id, status)
    }
    class TaskMoveResult {
        from_column_id
        from_position
        from_status
        to_column_id
        to_position
        to_status
    }

    TaskCommand <|-- MoveTaskCommand
    CommandHistoryRegistry o-- "1 mỗi user" CommandHistory
    CommandHistory o-- "0..*" TaskCommand : ngăn undo / redo
    MoveTaskCommand ..> AbstractTaskService : receiver truyền vào mỗi lần chạy
    MoveTaskCommand --> TaskMoveResult : ghi lại vị trí cũ
```

**Lý do chọn.** Command biến "kéo task" thành đối tượng lưu được, nên hoàn tác / làm lại được.

Điểm thiết kế quan trọng: **command không giữ tham chiếu tới service**. Service sống theo request (session đóng khi request kết thúc), còn hoàn tác xảy ra ở một request sau — vì vậy receiver được truyền vào mỗi lần `execute` / `undo`. Nhờ đó lần hoàn tác vẫn đi qua **Proxy** (kiểm tra quyền) và **State** (kiểm tra vòng đời).

Quy tắc của `CommandHistory`:
- Thực thi lệnh mới → đẩy vào ngăn undo, **xóa ngăn redo**.
- Ngăn undo có giới hạn (`UNDO_HISTORY_LIMIT`), lệnh quá cũ tự bị bỏ.
- Lệnh bị từ chối (403/409) **vẫn nằm lại** trong lịch sử; task đã bị xóa (404) → bỏ lệnh.
- Lịch sử nằm trong bộ nhớ, riêng từng người dùng.

---

## 8. Observer – `EventBus`

| Vai trò | Lớp | Vị trí |
|---|---|---|
| Subject | `EventBus` | `app/model/patterns/observer/event_bus.py` |
| Event | `DomainEvent` và các lớp con | `app/model/events/domain_events.py` |
| Observer | `NotificationHandler`, `ActivityLogHandler` | `app/model/events/handlers/` |
| Publisher | `TaskService`, `ProjectService`, `ProjectFacade`, `DeadlineReminderService` | `app/model/services/` |
| Tác vụ nền nhắc hạn | `DeadlineReminderScheduler` | `app/model/services/deadline_reminder.py` |
| Lắp ráp | `build_event_bus()` | `app/model/events/setup.py` |

```mermaid
classDiagram
    class EventBus {
        -subscribers: dict
        +subscribe(event_type, handler) None
        +unsubscribe(event_type, handler) None
        +handlers_for(event) list
        +publish(event) None
        +publish_all(events) None
    }
    class DomainEvent {
        <<abstract>>
        +project_id: int
        +actor_id: int
        +occurred_at: datetime
        +action: str
        +entity_type: str
        +entity_id: int
        +details() dict
    }
    class TaskAssigned
    class TaskStatusChanged
    class CommentAdded
    class TaskCreated
    class TaskDeleted
    class MemberAdded
    class ProjectCreated
    class DeadlineApproaching {
        +task_id: int
        +assignee_id: int
        +deadline: datetime
        +hours_left: int
    }

    class NotificationHandler {
        +register(bus) None
        +on_task_assigned(event)
        +on_task_status_changed(event)
        +on_comment_added(event)
        +on_member_added(event)
        +on_deadline_approaching(event)
    }
    class ActivityLogHandler {
        +register(bus) None
        +handle(event)
    }
    class TaskService {
        -events: EventBus
    }
    class DeadlineReminderService {
        +run_once() int
    }
    class DeadlineReminderScheduler {
        +interval_seconds: float
        +start() None
        +stop() None
        +run_once() int
    }

    DomainEvent <|-- TaskAssigned
    DomainEvent <|-- TaskStatusChanged
    DomainEvent <|-- CommentAdded
    DomainEvent <|-- TaskCreated
    DomainEvent <|-- TaskDeleted
    DomainEvent <|-- MemberAdded
    DomainEvent <|-- ProjectCreated
    DomainEvent <|-- DeadlineApproaching
    TaskService --> EventBus : publish sau commit
    DeadlineReminderScheduler --> DeadlineReminderService : mỗi chu kỳ
    DeadlineReminderService --> EventBus : publish DeadlineApproaching
    EventBus o-- NotificationHandler : TaskAssigned, TaskStatusChanged, CommentAdded, MemberAdded, DeadlineApproaching
    EventBus o-- ActivityLogHandler : subscribe(DomainEvent) nhận mọi event
    EventBus ..> DomainEvent
```

**Lý do chọn.** Đúng yêu cầu kiến trúc *"Service phát Domain Event; các handler tự lắng nghe; module không gọi trực tiếp nhau"*. Service không biết module thông báo hay nhật ký tồn tại. Thêm phản ứng mới (gửi Slack, cập nhật cache thống kê…) = thêm handler, không sửa Service.

Ba quy ước:
1. **Phát sau khi commit**; mỗi handler mở session riêng.
2. **Đăng ký theo lớp cha nhận cả lớp con** (duyệt MRO) → `subscribe(DomainEvent, …)` nhận mọi event.
3. **Cô lập lỗi**: một handler lỗi chỉ bị ghi log, không làm hỏng request và không chặn handler khác (`test_failing_handler_does_not_break_request`).

**Ví dụ mở rộng: nhắc việc sắp đến hạn.** Tính năng này được thêm sau mà chỉ cần một *publisher* mới:
`DeadlineReminderScheduler` (tác vụ nền `asyncio`, khởi động cùng app) gọi `DeadlineReminderService.run_once()` theo chu kỳ.
Service tìm task chưa Done, có người phụ trách, deadline nằm trong cửa sổ (mặc định 24 giờ), đánh dấu
`deadline_reminded_for` rồi phát `DeadlineApproaching`. Phần còn lại **không phải sửa**: `NotificationHandler` thêm một
phương thức đăng ký, kênh email (Strategy) vốn đã gửi loại `DEADLINE_SOON`, `ActivityLogHandler` tự ghi nhật ký.
Không nhắc trùng: cột `deadline_reminded_for` lưu deadline đã nhắc — đổi deadline thì nhắc lại, đổi người phụ trách thì
đặt lại để người mới được nhắc (`test_deadline_reminder.py`).

---

## 9. Strategy

Strategy được dùng cho **ba họ thuật toán** độc lập, cùng một cấu trúc: interface Strategy + các lớp cụ thể + một Context tra strategy theo khóa.

### 9a. Kênh gửi thông báo

```mermaid
classDiagram
    class NotificationChannel {
        <<abstract>>
        +name: str
        +supports(notification_type) bool
        +send(message) None*
    }
    class InAppChannel {
        -connections: ConnectionManager
        +send(message) None
    }
    class EmailChannelBase {
        <<abstract>>
        +supports(notification_type) bool
        +build_email(message, sender) EmailMessage$
    }
    class ConsoleEmailChannel {
        +outbox: list
        +send(message) None
    }
    class SmtpEmailChannel {
        +send(message) None
    }
    class NotificationDispatcher {
        -channels: list~NotificationChannel~
        +dispatch(message) list~str~
    }
    class NotificationHandler
    class ConnectionManager {
        +send_to_user(user_id, message) int
    }

    NotificationChannel <|-- InAppChannel
    NotificationChannel <|-- EmailChannelBase
    EmailChannelBase <|-- ConsoleEmailChannel
    EmailChannelBase <|-- SmtpEmailChannel
    NotificationDispatcher o-- "1..*" NotificationChannel
    NotificationHandler --> NotificationDispatcher
    InAppChannel --> ConnectionManager : đẩy qua WebSocket
    note for EmailChannelBase "Trong mã nguồn tên là _EmailChannel.\nChỉ gửi email cho TASK_ASSIGNED,\nMEMBER_ADDED, DEADLINE_SOON"
```

**Lý do chọn.** `NotificationHandler` chỉ quyết định *gửi gì cho ai*; *gửi bằng cách nào* là strategy có thể thay hoặc thêm (Slack, push mobile…). `build_email_channel(settings)` chọn `SmtpEmailChannel` khi `.env` có `SMTP_HOST`, ngược lại dùng `ConsoleEmailChannel` (ghi log). Một kênh lỗi không chặn kênh khác.

### 9b. Cách tính thống kê

```mermaid
classDiagram
    class StatisticStrategy {
        <<abstract>>
        +key: str
        +title: str
        +chart_type: str
        +compute(source, context) ChartData*
        +info() StrategyInfo
    }
    class StatusDistributionStrategy {
        key = by_status
        chart_type = segmented_bar
    }
    class MemberWorkloadStrategy {
        key = by_member
        chart_type = stacked_bar
    }
    class CompletionRateStrategy {
        key = completion
        chart_type = meter_list
    }
    class OverdueStrategy {
        key = overdue
        chart_type = table
    }
    class ProgressTimelineStrategy {
        key = timeline
        chart_type = line
    }
    class StatisticsCalculator {
        +register(strategy) None
        +available() list~StrategyInfo~
        +compute(key, source, context) ChartData
        +compute_all(source, context) list~ChartData~
    }
    class StatisticsSource {
        <<Protocol>>
        +count_by_status(project_id)
        +count_by_assignee_and_status(project_id)
        +list_overdue(project_id, now)
        +count_created_per_day(project_id, since)
    }
    class StatisticsRepository
    class ChartData {
        key
        title
        chart_type
        x_key
        series
        data
        summary
    }

    StatisticStrategy <|-- StatusDistributionStrategy
    StatisticStrategy <|-- MemberWorkloadStrategy
    StatisticStrategy <|-- CompletionRateStrategy
    StatisticStrategy <|-- OverdueStrategy
    StatisticStrategy <|-- ProgressTimelineStrategy
    StatisticsCalculator o-- "1..*" StatisticStrategy
    StatisticStrategy ..> StatisticsSource : truy vấn tổng hợp
    StatisticsRepository ..|> StatisticsSource
    StatisticStrategy ..> ChartData : trả về
```

**Lý do chọn.** Mỗi cách tính là một lớp riêng; thêm biểu đồ = thêm lớp + `register()`. Tất cả trả về cùng định dạng `ChartData` (sẵn cho Recharts) nên frontend vẽ bằng một component theo `chart_type`.

Phân vai: phép tổng hợp (`GROUP BY`, `COUNT`, `CASE`, outer join, `date()`) chạy **trong DB** ở `StatisticsRepository`; strategy lo điền đủ hạng mục còn thiếu, tính tỉ lệ, cộng dồn theo ngày, định dạng cho biểu đồ. Strategy chỉ phụ thuộc Protocol `StatisticsSource`, nên test được bằng nguồn dữ liệu giả.

### 9c. Gợi ý phân công

```mermaid
classDiagram
    class AssignmentStrategy {
        <<abstract>>
        +key: str
        +rank(context) list~Candidate~*
        +explain(chosen, context) str*
        +suggest(context) Recommendation
    }
    class RoundRobinStrategy {
        key = round_robin
        +rank(context) list~Candidate~
    }
    class LeastBusyStrategy {
        key = least_busy
        +rank(context) list~Candidate~
    }
    class AssignmentAdvisor {
        +register(strategy) None
        +available() list~StrategyInfo~
        +suggest(key, context) Recommendation
    }
    class AssignmentContext {
        +candidates: list~Candidate~
        +last_assignee_id: int
    }
    class Candidate {
        +user_id: int
        +full_name: str
        +open_tasks: int
    }
    class AssignmentService {
        +suggest(project_id, strategy)
        +auto_assign(task_id, strategy)
    }

    AssignmentStrategy <|-- RoundRobinStrategy
    AssignmentStrategy <|-- LeastBusyStrategy
    AssignmentAdvisor o-- "1..*" AssignmentStrategy
    AssignmentStrategy ..> AssignmentContext
    AssignmentContext o-- Candidate
    AssignmentService --> AssignmentAdvisor
```

- **Round-robin**: người kế tiếp sau người được giao gần nhất, theo thứ tự vào dự án. Mốc xoay lấy từ DB (task có người giao được tạo gần nhất), **không giữ trạng thái trong bộ nhớ** → đúng cả sau khi khởi động lại server.
- **Người ít việc nhất**: ít task chưa Done nhất; hòa thì ưu tiên người vào dự án trước.

**Lý do chọn.** Strategy là **hàm thuần** trên `AssignmentContext` nên test không cần DB; cùng một dữ liệu, hai thuật toán chọn hai người khác nhau (`test_strategies_are_interchangeable_on_same_context`). `auto_assign` giao việc qua `TaskService`, nên vẫn kiểm tra thành viên và vẫn phát `TaskAssigned`.

---

## 10. Các pattern phối hợp với nhau

| Cặp | Cách phối hợp |
|---|---|
| **State + Command** | Command *đóng gói hành động* kéo thả; State *quyết định có được chuyển không*. `MoveTaskCommand.execute()` gọi service → service hỏi `TaskLifecycle`. Hoàn tác cũng là một lần chuyển trạng thái nên cũng phải hỏi State: hoàn tác bước "mở lại Done → In Progress" sẽ là "In Progress → Done" (nhảy cóc qua Review) → bị từ chối 409, lệnh vẫn nằm trong lịch sử. |
| **Composite + State** | `DoneState.check_can_enter()` chặn task cha vào Done khi còn task con chưa xong; % tiến độ của cha tính bằng Composite. |
| **Proxy + Command** | Receiver của command là Proxy → mỗi lần hoàn tác vẫn bị kiểm tra quyền (member bị xóa khỏi dự án thì hoàn tác nhận 403). |
| **Observer + Strategy** | `NotificationHandler` (Observer) tạo thông báo rồi giao cho `NotificationDispatcher` chọn kênh gửi (Strategy). |
| **Strategy + Proxy + Observer** | Tự động phân công: Proxy kiểm tra quyền → Strategy chọn người → `TaskService` giao việc → Observer gửi thông báo realtime. |
| **Facade + Observer** | `ProjectFacade` phát `ProjectCreated` sau khi commit; Controller không cần biết. |
