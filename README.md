# Website quản lý dự án nhóm (Kanban)

Đồ án môn Kiến trúc phần mềm: website giúp một nhóm tạo dự án, chia nhỏ công việc, giao cho thành viên,
theo dõi tiến độ trên bảng Kanban, nhận thông báo realtime và xem thống kê.
Trọng tâm của đồ án là **kiến trúc MVC** (kèm tầng Service / Repository) và **9 Design Pattern**, mỗi pattern gắn với một tính năng thật.

| Tài liệu | Nội dung |
|---|---|
| [docs/PATTERNS.md](docs/PATTERNS.md) | Bảng ánh xạ Pattern → Tính năng → Lý do chọn; sơ đồ lớp (Mermaid) cho từng pattern |
| [docs/SEQUENCES.md](docs/SEQUENCES.md) | Sơ đồ tuần tự: kéo task sang cột khác, giao việc kèm thông báo, hoàn tác |
| [docs/ERD.md](docs/ERD.md) | Sơ đồ cơ sở dữ liệu và quy tắc xóa |

---

## Mục lục

1. [Tính năng](#1-tính-năng)
2. [Công nghệ](#2-công-nghệ)
3. [Kiến trúc](#3-kiến-trúc)
4. [Cấu trúc thư mục](#4-cấu-trúc-thư-mục)
5. [Cài đặt và chạy](#5-cài-đặt-và-chạy)
6. [Biến môi trường](#6-biến-môi-trường)
7. [Kiểm thử](#7-kiểm-thử)
8. [Kịch bản demo](#8-kịch-bản-demo)
9. [API](#9-api)
10. [Xử lý sự cố thường gặp](#10-xử-lý-sự-cố-thường-gặp)
11. [Giới hạn hiện tại](#11-giới-hạn-hiện-tại)

---

## 1. Tính năng

| Nhóm | Chức năng | Pattern |
|---|---|---|
| Xác thực, phân quyền | Đăng ký, đăng nhập JWT; vai trò Owner / Manager / Member trong từng dự án | Proxy |
| Dự án | CRUD dự án, mời / xóa thành viên, đổi vai trò; tạo dự án tự có Board + 4 cột | Facade, Repository |
| Task | CRUD, loại Feature / Bug / Story, độ ưu tiên, deadline, người phụ trách, bình luận, task con, % tiến độ | Factory, Composite |
| Kanban | Kéo thả, sắp xếp, hoàn tác / làm lại theo từng người dùng | Command |
| Vòng đời task | To Do → In Progress → Review → Done, cho phép quay lui hợp lý, chặn nhảy cóc | State |
| Thông báo | Giao việc, đổi trạng thái, bình luận, được thêm vào dự án, **sắp đến hạn** (tác vụ nền); đẩy realtime qua WebSocket; email (giả lập hoặc SMTP) | Observer, Strategy |
| Nhật ký | Ghi lại ai làm gì, lúc nào | Observer |
| Thống kê | Theo trạng thái, theo thành viên, tỉ lệ hoàn thành, trễ hạn, tiến độ theo thời gian | Strategy |
| Gợi ý phân công | Round-robin, người ít việc nhất; tự động giao | Strategy |

## 2. Công nghệ

| Phần | Công nghệ |
|---|---|
| Backend | Python 3.11+, FastAPI (async, WebSocket), SQLAlchemy 2.0 (async) + Alembic, Pydantic v2 |
| CSDL | SQLite (dev / test) hoặc PostgreSQL (asyncpg) |
| Bảo mật | JWT (PyJWT), băm mật khẩu bcrypt (passlib) |
| Frontend | React 18 + TypeScript, Tailwind CSS, dnd-kit (kéo thả), Recharts (biểu đồ), lucide-react (icon), font Inter tự host, Vite |
| Kiểm thử | pytest + pytest-asyncio + httpx (220 test); Playwright cho E2E giao diện (tùy chọn) |

## 3. Kiến trúc

Hệ thống theo mô hình **MVC kèm tầng Service** (MVC + Service):

| Thành phần | Vị trí | Vai trò |
|---|---|---|
| **Model** | `app/model/` — gồm `entities/`, `services/`, `repositories/`, `patterns/`, `events/` | Entity SQLAlchemy, nghiệp vụ (Service), truy cập DB (Repository), 9 Design Pattern, domain event |
| **View** | `app/views/` (+ giao diện React trong `frontend/`) | Schema Pydantic định dạng dữ liệu vào / ra và presenter dựng view model; React hiển thị các View này cho người dùng |
| **Controller** | `app/controllers/*_controller.py` | Endpoint FastAPI: nhận request, gọi Model qua Dependency Injection, trả View |

Luồng một request: **Controller → (Proxy) → Service → Repository → Database**, kết quả được Controller trả về dưới dạng **View**.
Service phát **Domain Event** qua `EventBus`; các handler (thông báo, nhật ký) tự lắng nghe, nên các module không gọi trực tiếp nhau.

```mermaid
flowchart TB
    UI["<b>Giao diện React</b> — frontend/<br/>Board, Chi tiết task, Thống kê, Thông báo"]
    C["<b>CONTROLLER</b> — app/controllers/<br/>*_controller.py (REST), realtime_controller.py (WebSocket)<br/>dependencies.py lắp ráp Service qua DI"]
    V["<b>VIEW</b> — app/views/<br/>Schema Pydantic request / response<br/>task_presenter.py dựng view model"]
    PX["<b>MODEL</b> — Proxy kiểm tra quyền<br/>app/model/patterns/proxy/"]
    SV["<b>MODEL</b> — Services + ProjectFacade<br/>app/model/services/ · dùng Factory, Composite, State, Command, Strategy"]
    BUS["<b>MODEL</b> — EventBus + handlers<br/>app/model/events/ · thông báo, nhật ký"]
    RP["<b>MODEL</b> — Repositories + UnitOfWork<br/>app/model/repositories/ → Entity app/model/entities/"]
    DB[("PostgreSQL / SQLite")]

    UI -->|"HTTP JSON / WebSocket (JWT)"| C
    C -->|"kiểm tra đầu vào, định dạng kết quả"| V
    C -->|"gọi qua DI"| PX --> SV --> RP --> DB
    SV -->|"publish sau commit"| BUS
    BUS -.->|"đẩy thông báo realtime"| C
```

Vì sao vẫn giữ Service và Repository bên trong phần Model? MVC thuần dồn nghiệp vụ và truy vấn vào Model
(dễ thành "fat model"). Tách thêm Service (nghiệp vụ) và Repository (truy cập DB) giữ Controller mỏng, giữ đủ
9 Design Pattern và đúng yêu cầu "Service không truy vấn DB trực tiếp mà đi qua Repository".

Nguyên tắc:

- **Controller không chứa nghiệp vụ**: chỉ nhận request, gọi Service qua DI, trả View.
- **View chỉ định dạng dữ liệu**: không truy vấn DB, không chứa quy tắc nghiệp vụ.
- **Service không truy vấn DB trực tiếp**: đi qua Repository; commit qua `UnitOfWork`.
- **Phân quyền ở Proxy** (cùng interface với service thật); ràng buộc dữ liệu ở Service.
- **Event phát sau khi commit**; handler lỗi không làm hỏng request.
- **Lỗi nghiệp vụ** là exception tùy chỉnh (`app/core/exceptions.py`), trả JSON `{"error": {code, message, details}}` với mã 400/401/403/404/409.
- **Không hardcode secret**: mọi cấu hình đọc từ `.env`.

## 4. Cấu trúc thư mục

```text
KTPM/
├── app/
│   ├── main.py                  # create_app(): middleware, router, EventBus, lịch sử command
│   ├── controllers/             # CONTROLLER: *_controller.py (REST + WebSocket), dependencies.py (DI),
│   │                            #   router.py, error_handlers.py
│   ├── views/                   # VIEW: schema Pydantic (request / response) + task_presenter.py
│   ├── model/                   # MODEL
│   │   ├── entities/            #   SQLAlchemy entities + enums
│   │   ├── services/            #   nghiệp vụ: auth, project, task, notification, statistics,
│   │   │                        #     assignment, deadline_reminder
│   │   ├── repositories/        #   truy cập DB: Repository từng entity + UnitOfWork + thống kê
│   │   ├── events/              #   domain events, handlers (thông báo, nhật ký), lắp ráp EventBus
│   │   └── patterns/
│   │       ├── observer/        #   EventBus
│   │       ├── state/           #   TaskLifecycle + 4 State
│   │       ├── composite/       #   TaskComponent, TaskLeaf, TaskComposite
│   │       ├── command/         #   MoveTaskCommand, CommandHistory
│   │       ├── strategy/        #   Kênh thông báo, thống kê, gợi ý phân công
│   │       ├── factory/         #   TaskFactory + Creator theo loại
│   │       ├── proxy/           #   Bảng quyền, ProjectAccessProxy, TaskAccessProxy...
│   │       └── facade/          #   ProjectFacade
│   └── core/                    # Hạ tầng dùng chung: config, database, security, exceptions,
│                                #   connection_manager
├── alembic/                     # Migration (async, chạy trên cả SQLite và PostgreSQL)
├── tests/                       # 220 test pytest
├── frontend/                    # React + Tailwind + dnd-kit + Recharts (Vite)
├── e2e/                         # Kịch bản kiểm thử giao diện bằng Playwright (tùy chọn)
├── docs/                        # PATTERNS.md, SEQUENCES.md, ERD.md
├── requirements.txt
└── .env.example
```

## 5. Cài đặt và chạy

### Yêu cầu

- **Python 3.11 trở lên** (đã kiểm tra trên 3.12)
- **Node.js 18 trở lên** (đã kiểm tra trên 24)
- (Tùy chọn) Docker, nếu muốn dùng PostgreSQL

### Bước 1 — Backend

**Windows (PowerShell)**

```powershell
cd KTPM
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**Linux / macOS**

```bash
cd KTPM
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Mở `.env` và **đổi `JWT_SECRET_KEY`** thành một chuỗi ngẫu nhiên:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Tạo bảng và chạy server:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Kiểm tra:

- Health check: <http://127.0.0.1:8000/api/health> → `{"status": "ok", ..., "database": "ok"}`
- Swagger UI: <http://127.0.0.1:8000/docs> (bấm **Authorize**, nhập email vào ô *username*)

### Bước 2 — Frontend

Mở terminal thứ hai (backend vẫn đang chạy ở cổng 8000):

```bash
cd frontend
npm install
npm run dev
```

Mở <http://localhost:5173>. Vite dev server tự chuyển tiếp (proxy) `/api` và WebSocket `/api/ws` sang backend,
nên không cần cấu hình CORS. Nếu backend chạy ở địa chỉ khác, tạo `frontend/.env`:

```text
VITE_BACKEND_URL=http://127.0.0.1:8000
```

Build bản production (kèm type-check TypeScript strict):

```bash
npm run build      # kết quả ở frontend/dist
```

### (Tùy chọn) Dùng PostgreSQL

```bash
docker run -d --name kanban-pg -e POSTGRES_USER=kanban -e POSTGRES_PASSWORD=kanban \
  -e POSTGRES_DB=kanban -p 5432:5432 postgres:16
```

Sửa `.env`:

```text
DATABASE_URL=postgresql+asyncpg://kanban:kanban@localhost:5432/kanban
```

rồi chạy lại `alembic upgrade head`.

### (Tùy chọn) Gửi email thật

Mặc định thông báo email chỉ được **ghi ra log** (kênh `ConsoleEmailChannel`). Để gửi thật, điền nhóm biến `SMTP_*`
trong `.env` (xem mục 6); hệ thống tự chuyển sang `SmtpEmailChannel`.

## 6. Biến môi trường

Xem đầy đủ trong [.env.example](.env.example).

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `JWT_SECRET_KEY` | — (**bắt buộc**, ≥ 16 ký tự) | Khóa ký JWT |
| `DATABASE_URL` | `sqlite+aiosqlite:///./kanban.db` | Chuỗi kết nối DB (SQLite hoặc `postgresql+asyncpg://...`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Thời hạn token |
| `BCRYPT_ROUNDS` | `12` | Số vòng băm mật khẩu (test dùng 4) |
| `CORS_ORIGINS` | `http://localhost:5173` | Danh sách origin, phân tách bằng dấu phẩy |
| `UNDO_HISTORY_LIMIT` | `50` | Số thao tác tối đa trong lịch sử hoàn tác của mỗi người |
| `DEADLINE_REMINDER_INTERVAL_SECONDS` | `300` | Chu kỳ quét task sắp đến hạn (quét ngay khi khởi động, rồi lặp lại); `0` để tắt |
| `DEADLINE_REMINDER_WINDOW_HOURS` | `24` | Nhắc khi còn ít hơn hoặc bằng số giờ này tới deadline |
| `SMTP_HOST` | trống | Có giá trị → gửi email thật; trống → ghi log |
| `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS` | | Cấu hình SMTP |
| `DB_ECHO` | `false` | In câu SQL ra log |

## 7. Kiểm thử

### Backend (pytest)

```bash
pytest -v                                   # 220 test, mỗi test dùng một DB SQLite tạm riêng
pytest -v tests/test_task_state.py          # chỉ chạy test của một pattern
```

| Nhóm | File test |
|---|---|
| State | `test_task_state.py` (25) |
| Command | `test_command.py` (13) |
| Observer | `test_event_bus.py` (8), `test_event_handlers.py` (7), `test_deadline_reminder.py` (9) |
| Strategy | `test_notification_channels.py` (6), `test_statistics_strategies.py` (11), `test_assignment_strategies.py` (13) |
| Composite | `test_task_composite.py` (9) |
| Factory | `test_task_factory.py` (15) |
| Proxy | `test_project_access_proxy.py` (41) |
| Facade | `test_project_facade.py` (3) |
| API end-to-end | `test_auth.py`, `test_projects_api.py`, `test_tasks_api.py`, `test_realtime_api.py`, `test_statistics_api.py`, `test_websocket.py` |
| Hạ tầng | `test_models.py`, `test_migrations.py` (migration khớp models, upgrade/downgrade), `test_health.py` |

### Giao diện (E2E, tùy chọn)

Khi cả backend và frontend đang chạy:

```bash
pip install -r e2e/requirements.txt
python -m playwright install chromium
python e2e/ui_flow.py e2e/screenshots
```

Kịch bản mở **hai trình duyệt** (hai người dùng) và đi qua 16 bước: đăng ký, tạo dự án, tạo task, kéo thả hợp lệ
và bị chặn, hoàn tác / làm lại, task con, bình luận, mời thành viên, nhận thông báo realtime, nhật ký, thống kê.
Ảnh chụp từng màn hình được lưu vào `e2e/screenshots/`.

## 8. Kịch bản demo

### Tài khoản và dữ liệu mẫu

Khi backend đang chạy, tạo 3 tài khoản demo và một dự án mẫu (task ở đủ 4 cột, task con, bình luận, 2 task trễ hạn):

```bash
python scripts/seed_demo.py
```

| Vai trò trong dự án mẫu | Email | Mật khẩu |
|---|---|---|
| Owner | `an@example.com` | `demo1234` |
| Manager | `binh@example.com` | `demo1234` |
| Member | `chi@example.com` | `demo1234` |

Chạy lại script nhiều lần không tạo trùng. Đây là tài khoản cho môi trường dev — không dùng trên máy chủ thật.

### Trình tự gợi ý

Gợi ý trình tự khi trình bày (mở 2 trình duyệt hoặc 1 cửa sổ thường + 1 cửa sổ ẩn danh):

1. **A** đăng ký, tạo dự án → board có sẵn 4 cột (**Facade**).
2. **A** tạo một Story, một Feature, một Bug (Bug bắt buộc mô tả) (**Factory**).
3. **B** đăng ký; **A** mời B ở tab *Thành viên* → chuông của B báo "được thêm vào dự án" (**Observer**).
4. **A** giao Feature cho B → B nhận toast realtime ngay (**Observer + Strategy kênh gửi**).
5. **A** kéo một task từ To Do sang Done → bị chặn, toast nêu bước hợp lệ (**State**).
6. **A** kéo task sang In Progress rồi nhấn **Ctrl+Z** / **Ctrl+Y** (**Command**).
7. Mở Story, thêm 2 task con, đưa một task con sang Done → thẻ Story hiện 50% (**Composite**).
   Thử chuyển Story sang Done khi còn task con chưa xong → bị chặn.
8. **B** (Member) mở một task: không thấy nút *Xóa task*; gọi API xóa sẽ nhận 403 (**Proxy**).
9. Trong popup task, bấm *Người ít việc nhất* / *Xoay vòng* (**Strategy phân công**).
10. Mở tab *Nhật ký* và *Thống kê* (**Observer**, **Strategy thống kê**).

## 9. API

Tài liệu tương tác đầy đủ tại <http://127.0.0.1:8000/docs>.

| Method | Path | Quyền |
|---|---|---|
| GET | `/api/health` | công khai |
| POST | `/api/auth/register` | công khai |
| POST | `/api/auth/login` (JSON) · `/api/auth/token` (form, cho Swagger) | công khai |
| GET | `/api/auth/me` | đăng nhập |
| POST / GET | `/api/projects` | đăng nhập (tạo qua ProjectFacade) |
| GET | `/api/projects/{id}` | Owner, Manager, Member |
| PATCH | `/api/projects/{id}` | Owner, Manager |
| DELETE | `/api/projects/{id}` | Owner |
| GET | `/api/projects/{id}/members` | mọi thành viên |
| POST | `/api/projects/{id}/members` | Owner; Manager (chỉ mời vai trò Member) |
| PATCH | `/api/projects/{id}/members/{user_id}` | Owner |
| DELETE | `/api/projects/{id}/members/{user_id}` | Owner; Manager (chỉ xóa Member); ai cũng tự rời được (trừ Owner) |
| GET | `/api/projects/{id}/activity` | mọi thành viên |
| GET | `/api/projects/{id}/board` | mọi thành viên |
| POST | `/api/projects/{id}/tasks` | mọi thành viên (TaskFactory; `parent_id` để tạo task con) |
| GET / PATCH | `/api/tasks/{task_id}` | mọi thành viên |
| DELETE | `/api/tasks/{task_id}` | Owner, Manager |
| POST | `/api/tasks/{task_id}/move` `{column_id, position}` | mọi thành viên (State kiểm tra, hoàn tác được) |
| POST | `/api/tasks/{task_id}/status` `{status}` | mọi thành viên (State kiểm tra, hoàn tác được) |
| GET / POST | `/api/tasks/{task_id}/comments` | mọi thành viên |
| POST | `/api/commands/undo` · `/api/commands/redo` · GET `/api/commands/history` | đăng nhập (lịch sử riêng từng người) |
| GET | `/api/notifications?unread_only=&limit=` | đăng nhập (của chính mình) |
| POST | `/api/notifications/{id}/read` · `/api/notifications/read-all` | đăng nhập |
| GET | `/api/statistics/strategies` · `/api/assignment/strategies` | đăng nhập |
| GET | `/api/projects/{id}/statistics?days=14` | mọi thành viên (toàn bộ biểu đồ) |
| GET | `/api/projects/{id}/statistics/{key}` — `by_status`, `by_member`, `completion`, `overdue`, `timeline` | mọi thành viên |
| GET | `/api/projects/{id}/assignment-suggestion?strategy=least_busy\|round_robin` | mọi thành viên |
| POST | `/api/tasks/{task_id}/auto-assign` `{strategy}` | quyền sửa task |
| WS | `/api/ws?token=<JWT>` | nhận `{"type": "notification", "data": {...}}`; gửi `ping` nhận `pong` |

## 10. Xử lý sự cố thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `Activate.ps1 cannot be loaded because running scripts is disabled` | Chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` rồi kích hoạt lại venv. |
| Khởi động báo thiếu `jwt_secret_key` | Chưa tạo `.env` hoặc chưa điền `JWT_SECRET_KEY` (bắt buộc, ≥ 16 ký tự). |
| `alembic` báo `UnicodeDecodeError` trên Windows | `alembic.ini` phải chỉ chứa ký tự ASCII (Alembic đọc bằng bảng mã hệ thống) — đừng thêm chú thích tiếng Việt vào file này. |
| Cảnh báo / lỗi liên quan `bcrypt` | Giữ đúng `bcrypt==4.0.1` như trong `requirements.txt` (passlib 1.7.4 chưa tương thích bcrypt ≥ 4.1). |
| Frontend báo "Lỗi 500" hoặc "Không kết nối được tới máy chủ" ngay từ trang đăng nhập | Backend chưa chạy ở cổng 8000 (proxy của Vite không tới được backend), hoặc cần đặt `VITE_BACKEND_URL` trong `frontend/.env`. |
| Chấm trên chuông màu xám (mất realtime) | WebSocket mất kết nối; frontend tự kết nối lại sau 1 → 2 → 4… giây (tối đa 30 giây). |
| Cổng 8000 / 5173 đã bị chiếm | `uvicorn app.main:app --port 8001` và đặt `VITE_BACKEND_URL=http://127.0.0.1:8001`; hoặc `npm run dev -- --port 5174`. |

## 11. Giới hạn hiện tại

- Lịch sử hoàn tác và danh sách kết nối WebSocket nằm **trong bộ nhớ một tiến trình**: mất khi khởi động lại,
  và chỉ đúng khi chạy một instance. Muốn chạy nhiều instance cần chuyển `ConnectionManager` sang Redis Pub/Sub.
- Lịch sử hoàn tác tính **theo người dùng** (không theo dự án).
- Nhắc việc sắp đến hạn chạy **trong tiến trình web** (tác vụ nền `asyncio`). Chạy nhiều instance thì nên tách thành
  một worker riêng (hoặc dùng khóa trong DB) để không quét song song; task đã quá hạn không được nhắc thêm.
- Thống kê *tiến độ theo thời gian* dựa trên trạng thái hiện tại của task (task mở lại hoặc đã xóa không còn trong lịch sử).
- Bản build production cần một reverse proxy (vd: Nginx) phục vụ `frontend/dist` và chuyển tiếp `/api` + WebSocket sang backend.
