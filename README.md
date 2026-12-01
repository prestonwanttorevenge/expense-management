# Alikaka — Phần mềm Quản lý Thu Chi Cá Nhân (REST API v2 & Web Ledger)

Alikaka là ứng dụng quản lý thu nhập và chi tiêu cá nhân đơn vị **VND** (số nguyên dương). Backend xây dựng trên **FastAPI** theo kiến trúc phân tầng và chuẩn **REST API (`/api/v1`)**, lưu trữ bằng **SQLite (WAL mode)**, kèm giao diện sổ thu chi tối giản tiếng Việt viết bằng **HTML/CSS/JavaScript thuần**.

---

## Mục lục

1. [Ảnh giao diện Demo](#1-ảnh-giao-diện-demo)
2. [Tính năng chính](#2-tính-năng-chính)
3. [Sơ đồ khối kiến trúc hệ thống](#3-sơ-đồ-khối-kiến-trúc-hệ-thống)
4. [Sơ đồ cơ sở dữ liệu (ERD)](#4-sơ-đồ-cơ-sở-dữ-liệu-erd)
5. [Sơ đồ luồng nghiệp vụ](#5-sơ-đồ-luồng-nghiệp-vụ)
6. [Cấu trúc thư mục dự án](#6-cấu-trúc-thư-mục-dự-án)
7. [Đặc tả REST API (`/api/v1`)](#7-đặc-tả-rest-api-apiv1)
8. [Cài đặt, nạp dữ liệu mẫu & khởi chạy](#8-cài-đặt-nạp-dữ-liệu-mẫu--khởi-chạy)
9. [Kiểm thử tự động](#9-kiểm-thử-tự-động)
10. [Lưu ý bảo mật & định hướng mở rộng](#10-lưu-ý-bảo-mật--định-hướng-mở-rộng)

---

## 1. Ảnh giao diện Demo

### Giao diện Sổ Thu Chi — Chế độ Sáng (Light Mode)
Hiển thị dải tổng quan số dư, biểu đồ cột chi tiêu theo ngày/tháng, bộ lọc tìm kiếm tức thì, sổ giao dịch kèm sửa/xóa và cơ cấu theo danh mục:

![Alikaka Dashboard Light Mode](docs/screenshots/dashboard-light.png)

### Giao diện Sổ Thu Chi — Chế độ Tối (Dark Mode)
Hỗ trợ chuyển Sáng/Tối đồng bộ `color-scheme` và lưu trạng thái vào `localStorage`:

![Alikaka Dashboard Dark Mode](docs/screenshots/dashboard-dark.png)

### Tài liệu OpenAPI / Swagger UI (`/docs`)
Toàn bộ 14 endpoint chuẩn `/api/v1` được mô tả và thử nghiệm trực tiếp trên Swagger UI:

![Alikaka Swagger API Docs](docs/screenshots/swagger-api.png)

---

## 2. Tính năng chính

### Backend (`FastAPI` + `SQLite`)
- **Kiến trúc 4 tầng rõ ràng:** `API Routers` → `Services` → `Repositories` → `SQLite DB`.
- **Chuẩn REST `/api/v1`:** Tách biệt namespace API với giao diện tĩnh; đầy đủ `GET`, `POST` (`201 Created` + header `Location`), `PUT` (thay thế toàn phần), `PATCH` (cập nhật một phần), `DELETE` (`204 No Content`).
- **Chuẩn lỗi thống nhất RFC 7807 (`application/problem+json`):** Mọi lỗi `404`, `409`, `422`, `500` trả về cấu trúc đồng nhất kèm `code`, `detail`, `instance`, `request_id` và `errors` (nếu có).
- **Tìm kiếm, lọc, sắp xếp & phân trang:** Hỗ trợ lọc theo `start_date`, `end_date`, `category_id`, `type`, tìm kiếm tiếng Việt không phân biệt hoa/thường `q` (qua hàm `py_casefold`), sắp xếp `sort_by` (`date`, `amount`, `created_at`) + `order` (`asc`, `desc`) và phân trang `limit`/`offset` kèm metadata `pagination`.
- **SQLite an toàn & tối ưu:** Bật `WAL`, `foreign_keys = ON`, `busy_timeout = 5000`, tự nâng cấp cột `created_at`/`updated_at` từ schema v1, có chỉ mục ghép phục vụ truy vấn lọc và sắp xếp.

### Frontend (`HTML/CSS/JS` thuần — Swiss Minimalism)
- **Tổng quan trực quan:** Hiển thị số dư, thu nhập, chi tiêu, số lượng giao dịch và thanh tỷ lệ chi/thu (đổi màu cảnh báo khi chi ≥ 80% hoặc > 100% thu nhập).
- **Biểu đồ chi tiêu theo thời gian:** Biểu đồ cột SVG phẳng hỗ trợ chuyển chế độ **Chi tiêu** / **Thu & Chi**, nhóm theo **Ngày** hoặc **Tháng**, tương tác hover/bàn phím hiển thị số liệu chi tiết từng mốc.
- **Đầy đủ CRUD không tải lại trang:** Thêm, sửa, xóa giao dịch (tự tách hàng nghìn VND khi gõ); thêm, sửa, xóa danh mục (có đếm số giao dịch đang gắn và modal xác nhận riêng khi xóa).
- **Tiện ích thực tế:** Chọn nhanh kỳ (*Tháng này / Tháng trước / 7 ngày / Năm nay / Tất cả*), đồng bộ bộ lọc lên URL, chuyển **Light / Dark mode**, xuất dữ liệu đang lọc ra file **CSV (UTF-8 BOM)**.

---

## 3. Sơ đồ khối kiến trúc hệ thống

```mermaid
flowchart TB
    subgraph Client["Trình duyệt (Frontend - HTML / CSS / Vanilla JS)"]
        UI["Giao diện Sổ Thu Chi & Biểu đồ SVG\n(index.html + app.css + app.js)"]
        URLState["Đồng bộ URL Query Params &\nLocalStorage (Theme)"]
        UI <--> URLState
    end

    subgraph FastAPI["Backend FastAPI (app/main.py)"]
        MW["Middleware X-Request-ID &\nRFC 7807 Exception Handlers"]
        Static["StaticFiles (/static)\n& Trang chủ (/)"]
        subgraph V1["API v1 Routers (/api/v1)"]
            RHealth["health.py\nGET /health"]
            RCat["categories.py\nCRUD /categories"]
            RTx["transactions.py\nCRUD /transactions"]
            RSum["summary.py\nGET /summary"]
        end
        Schemas["Pydantic v2 Schemas\n(app/schemas/*)"]
    end

    subgraph Domain["Tầng Nghiệp vụ & Truy xuất Dữ liệu"]
        SCat["CategoryService\n(app/services/categories.py)"]
        STx["TransactionService\n(app/services/transactions.py)"]
        RCatRepo["CategoryRepository\n(app/repositories/categories.py)"]
        RTxRepo["TransactionRepository\n(app/repositories/transactions.py)"]
    end

    subgraph Storage["Lưu trữ cục bộ"]
        DB[("SQLite WAL\ndata/expenses.db\nPRAGMA foreign_keys = ON\npy_casefold()")]
    end

    UI -->|"HTTP/JSON (/api/v1/*)"| MW
    UI -->|"GET /, /static/*"| Static
    MW --> RHealth
    MW --> RCat
    MW --> RTx
    MW --> RSum
    RCat --> Schemas
    RTx --> Schemas
    RSum --> Schemas
    RCat --> SCat
    RTx --> STx
    RSum --> STx
    SCat --> RCatRepo
    STx --> RTxRepo
    STx --> RCatRepo
    RCatRepo -->|"SQL tham số hóa (?)"| DB
    RTxRepo -->|"SQL tham số hóa (?)"| DB
```

---

## 4. Sơ đồ cơ sở dữ liệu (ERD)

```mermaid
erDiagram
    CATEGORIES {
        INTEGER id PK "AUTOINCREMENT"
        TEXT name UK "NOT NULL, COLLATE NOCASE UNIQUE"
        TEXT description "Nullable, max 255 ký tự"
        TEXT created_at "ISO-8601 UTC (Z)"
        TEXT updated_at "ISO-8601 UTC (Z)"
    }

    TRANSACTIONS {
        INTEGER id PK "AUTOINCREMENT"
        INTEGER amount "NOT NULL, CHECK (amount > 0)"
        TEXT type "NOT NULL, CHECK (type IN ('income', 'expense'))"
        INTEGER category_id FK "REFERENCES categories(id) ON DELETE RESTRICT"
        TEXT date "NOT NULL, ISO YYYY-MM-DD"
        TEXT note "Nullable, max 500 ký tự"
        TEXT created_at "ISO-8601 UTC (Z)"
        TEXT updated_at "ISO-8601 UTC (Z)"
    }

    CATEGORIES ||--o{ TRANSACTIONS : "phân loại (ON DELETE RESTRICT)"
```

**Chỉ mục tối ưu truy vấn trên `transactions`:**
- `idx_transactions_date_id (date DESC, id DESC)` — tăng tốc truy vấn sổ giao dịch theo khoảng ngày và sắp xếp mặc định mới nhất.
- `idx_transactions_type_date (type, date DESC)` — tối ưu lọc theo `income`/`expense` kèm ngày.
- `idx_transactions_category_date (category_id, date DESC)` — tối ưu lọc theo danh mục và tổng hợp nhóm.

---

## 5. Sơ đồ luồng nghiệp vụ

### 5.1. Luồng tạo & cập nhật giao dịch (`POST` / `PATCH` `/api/v1/transactions`)

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Frontend (app.js)
    participant API as Router & Pydantic
    participant Svc as TransactionService
    participant Repo as Repositories
    participant DB as SQLite

    User->>UI: Nhập loại, số tiền VND, danh mục, ngày, ghi chú
    UI->>UI: Chuẩn hóa số nguyên dương & khóa nút gửi
    UI->>API: POST /api/v1/transactions (JSON)
    API->>API: Validate schema (amount > 0, date hợp lệ, strip note)
    alt Dữ liệu sai định dạng
        API-->>UI: 422 application/problem+json (VALIDATION_ERROR)
        UI-->>User: Hiển thị lỗi inline trên modal
    else Hợp lệ
        API->>Svc: create_transaction(payload)
        Svc->>Repo: cat_repo.exists(category_id)
        Repo->>DB: SELECT 1 FROM categories WHERE id = ?
        alt Danh mục không tồn tại
            DB-->>Repo: None
            Svc-->>API: NotFoundError (CATEGORY_NOT_FOUND)
            API-->>UI: 404 application/problem+json
        else Danh mục hợp lệ
            Svc->>Repo: tx_repo.create(...)
            Repo->>DB: INSERT INTO transactions (...)
            DB-->>Repo: lastrowid + SELECT JOIN category_name
            API-->>UI: 201 Created + Location: /api/v1/transactions/{id}
            UI->>UI: Đóng modal, hiện Toast & gọi lại refresh()
        end
    end
```

### 5.2. Luồng xóa danh mục & bảo vệ toàn vẹn dữ liệu (`DELETE /api/v1/categories/{id}`)

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Frontend (confirm-dialog)
    participant API as Categories Router
    participant Svc as CategoryService
    participant DB as SQLite (FK RESTRICT)

    User->>UI: Nhấn Xóa danh mục -> Xác nhận trên modal
    UI->>API: DELETE /api/v1/categories/{id}
    API->>Svc: delete_category(id)
    Svc->>DB: DELETE FROM categories WHERE id = ?
    alt Danh mục đang có giao dịch tham chiếu
        DB-->>Svc: sqlite3.IntegrityError (FOREIGN KEY constraint failed)
        Svc-->>API: ConflictError (409, CATEGORY_IN_USE)
        API-->>UI: 409 application/problem+json
        UI-->>User: Toast báo lỗi bảo toàn dữ liệu
    else Không tồn tại ID
        DB-->>Svc: rowcount == 0
        Svc-->>API: NotFoundError (404, CATEGORY_NOT_FOUND)
    else Xóa thành công
        DB-->>Svc: rowcount == 1
        API-->>UI: 204 No Content
        UI->>UI: Tải lại danh sách danh mục
    end
```

### 5.3. Luồng tải Dashboard: lọc, biểu đồ, phân trang & thống kê song song

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Frontend (app.js)
    participant API as FastAPI (/api/v1)
    participant DB as SQLite (WAL)

    User->>UI: Chọn kỳ / đổi Ngày-Tháng / nhập từ khóa q / đổi trang
    UI->>UI: Kiểm tra start_date <= end_date & cập nhật URL query
    par Tải song song
        UI->>API: GET /api/v1/summary?start_date&end_date&category_id&type&q&group_by
        API->>DB: Tổng thu/chi, cơ cấu danh mục & nhóm timeline theo ngày/tháng
        DB-->>API: Summary + TimelinePoint[]
        API-->>UI: 200 SummaryOut
    and
        UI->>API: GET /api/v1/transactions?...&sort_by&order&limit=15&offset
        API->>DB: SELECT COUNT(*) + SELECT ... LIMIT ? OFFSET ?
        DB-->>API: Danh sách trang hiện tại + tổng số bản ghi
        API-->>UI: 200 TransactionListOut (items + pagination)
    end
    UI-->>User: Render dải số dư, biểu đồ cột SVG, sổ giao dịch & bảng danh mục
```

---

## 6. Cấu trúc thư mục dự án

```text
.
├── app/
│   ├── __init__.py
│   ├── main.py                  # App factory create_app(), middleware X-Request-ID, mount static & /api/v1
│   ├── database.py              # Re-export connect_db/init_db giữ tương thích ngược
│   ├── core/
│   │   ├── config.py            # Hằng số cấu hình & đọc DATABASE_PATH
│   │   └── exceptions.py        # Domain exceptions & RFC 7807 Problem Details handlers
│   ├── db/
│   │   └── sqlite.py            # Kết nối SQLite WAL, py_casefold(), init_db & nâng cấp cột an toàn
│   ├── schemas/
│   │   ├── common.py            # PaginationMeta, HealthOut, ProblemDetail, helpers chuẩn hóa chuỗi
│   │   ├── category.py          # CategoryCreate, CategoryReplace, CategoryUpdate, CategoryOut
│   │   ├── transaction.py       # TransactionCreate, TransactionReplace, TransactionUpdate, TransactionListOut
│   │   └── summary.py           # CategoryBreakdown, TimelinePoint, SummaryOut
│   ├── repositories/
│   │   ├── categories.py        # Truy vấn SQLite thuần cho danh mục
│   │   └── transactions.py      # Truy vấn lọc, tìm kiếm, sắp xếp, phân trang & tổng hợp summary/timeline
│   ├── services/
│   │   ├── categories.py        # Logic nghiệp vụ danh mục & xử lý Conflict/NotFound
│   │   └── transactions.py      # Logic nghiệp vụ giao dịch, kiểm tra khoảng ngày & tính tỷ lệ
│   ├── api/
│   │   ├── deps.py              # Dependency Injection (Annotated[..., Depends(...)])
│   │   └── v1/
│   │       ├── health.py        # GET /api/v1/health
│   │       ├── categories.py    # /api/v1/categories
│   │       ├── transactions.py  # /api/v1/transactions
│   │       └── summary.py       # /api/v1/summary
│   └── static/
│       ├── index.html           # Giao diện HTML ngữ nghĩa
│       ├── app.css              # Design system Swiss Minimalism (Light/Dark, tabular-nums, responsive)
│       ├── app.js               # State, đồng bộ URL, biểu đồ cột SVG, modal CRUD, xuất CSV
│       └── alikaka-logo.svg     # Logo vector đơn sắc
├── docs/
│   └── screenshots/             # Ảnh chụp giao diện demo Light/Dark & Swagger UI
│       ├── dashboard-light.png
│       ├── dashboard-dark.png
│       └── swagger-api.png
├── scripts/
│   └── seed_demo.py             # Script nạp dữ liệu mẫu tiếng Việt (hỗ trợ --reset)
├── tests/
│   ├── test_api.py              # Kiểm thử REST API, validation, RFC 7807, phân trang, timeline & UI
│   └── test_database.py         # Kiểm thử SQLite WAL, đa luồng, nâng cấp schema v1 & query plan
├── data/                        # Thư mục chứa expenses.db cục bộ (Git ignore)
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

---

## 7. Đặc tả REST API (`/api/v1`)

### Quy ước chung
- **Base prefix:** `/api/v1` (riêng `GET /` phục vụ giao diện web và `GET /health` kiểm tra nhanh ở root).
- **Tracing header:** Mọi response đều đính kèm `X-Request-ID` (tái sử dụng từ request nếu client gửi lên, hoặc tự sinh UUID hex).
- **Location header:** Mọi thao tác tạo mới (`201 Created`) đều trả kèm header `Location` trỏ tới URI tài nguyên vừa tạo.
- **Định dạng lỗi RFC 7807 (`Content-Type: application/problem+json`):**

```json
{
  "type": "https://alikaka.local/errors/category-in-use",
  "title": "Resource Conflict",
  "status": 409,
  "code": "CATEGORY_IN_USE",
  "detail": "Không thể xóa danh mục đang được sử dụng bởi giao dịch.",
  "instance": "/api/v1/categories/1",
  "request_id": "a1b2c3d4e5f6..."
}
```

### Danh sách Endpoint

| Nhóm | Phương thức | Endpoint | Mô tả | Mã trả về chính |
| :--- | :--- | :--- | :--- | :--- |
| Health | `GET` | `/api/v1/health` | Kiểm tra trạng thái API và kết nối SQLite (`SELECT 1`) | `200` |
| Categories | `GET` | `/api/v1/categories` | Danh sách danh mục kèm `transaction_count` | `200` |
| Categories | `POST` | `/api/v1/categories` | Tạo danh mục mới (chống trùng tên Unicode không phân biệt hoa/thường) | `201`, `409`, `422` |
| Categories | `GET` | `/api/v1/categories/{category_id}` | Chi tiết một danh mục | `200`, `404`, `422` |
| Categories | `PUT` | `/api/v1/categories/{category_id}` | Thay thế toàn phần danh mục (`name` bắt buộc, `description` tùy chọn) | `200`, `404`, `409`, `422` |
| Categories | `PATCH` | `/api/v1/categories/{category_id}` | Cập nhật một phần danh mục (ít nhất 1 trường) | `200`, `404`, `409`, `422` |
| Categories | `DELETE` | `/api/v1/categories/{category_id}` | Xóa danh mục (từ chối `409` nếu đang có giao dịch) | `204`, `404`, `409`, `422` |
| Transactions | `GET` | `/api/v1/transactions` | Lọc (`category_id`, `type`, `start_date`, `end_date`, `q`), sắp xếp (`sort_by`, `order`) & phân trang (`limit`, `offset`) | `200`, `422` |
| Transactions | `POST` | `/api/v1/transactions` | Tạo giao dịch mới (`amount > 0`, `type` là `income` hoặc `expense`, `date` `YYYY-MM-DD`) | `201`, `404`, `422` |
| Transactions | `GET` | `/api/v1/transactions/{transaction_id}` | Chi tiết một giao dịch | `200`, `404`, `422` |
| Transactions | `PUT` | `/api/v1/transactions/{transaction_id}` | Thay thế toàn phần giao dịch | `200`, `404`, `422` |
| Transactions | `PATCH` | `/api/v1/transactions/{transaction_id}` | Cập nhật một phần giao dịch (ít nhất 1 trường) | `200`, `404`, `422` |
| Transactions | `DELETE` | `/api/v1/transactions/{transaction_id}` | Xóa giao dịch | `204`, `404`, `422` |
| Summary | `GET` | `/api/v1/summary` | Tổng thu, tổng chi, số dư, tỷ lệ chi/thu, cơ cấu danh mục và chuỗi thời gian `timeline` (`group_by=day\|month`) | `200`, `422` |

### Ví dụ Payload thực tế

**1. Tạo giao dịch (`POST /api/v1/transactions`)**

Request:
```json
{
  "amount": 150000,
  "type": "expense",
  "category_id": 1,
  "date": "2026-12-01",
  "note": "Cơm trưa văn phòng"
}
```

Response (`201 Created`, kèm header `Location: /api/v1/transactions/19`):
```json
{
  "id": 19,
  "amount": 150000,
  "type": "expense",
  "category_id": 1,
  "category_name": "Ăn uống",
  "date": "2026-12-01",
  "note": "Cơm trưa văn phòng",
  "created_at": "2026-12-01T06:00:00Z",
  "updated_at": "2026-12-01T06:00:00Z"
}
```

**2. Danh sách phân trang (`GET /api/v1/transactions?limit=2&offset=0&sort_by=date&order=desc`)**

```json
{
  "items": [
    {
      "id": 19,
      "amount": 150000,
      "type": "expense",
      "category_id": 1,
      "category_name": "Ăn uống",
      "date": "2026-12-01",
      "note": "Cơm trưa văn phòng",
      "created_at": "2026-12-01T06:00:00Z",
      "updated_at": "2026-12-01T06:00:00Z"
    }
  ],
  "pagination": {
    "total": 19,
    "limit": 2,
    "offset": 0,
    "has_more": true
  }
}
```

**3. Thống kê dòng tiền & chuỗi thời gian (`GET /api/v1/summary?start_date=2026-11-01&end_date=2026-12-01&group_by=day`)**

```json
{
  "income_total": 50700000,
  "expense_total": 16670000,
  "balance": 34030000,
  "transaction_count": 18,
  "expense_ratio": 32.9,
  "by_category": [
    {
      "category_id": 2,
      "category_name": "Nhà ở & Điện nước",
      "amount": 12000000,
      "count": 3,
      "percentage": 72.0
    }
  ],
  "expense_by_category": [...],
  "income_by_category": [...],
  "timeline": [
    {
      "period": "2026-12-01",
      "income": 22000000,
      "expense": 5865000,
      "balance": 16135000,
      "count": 3
    }
  ]
}
```

---

## 8. Cài đặt, nạp dữ liệu mẫu & khởi chạy

Yêu cầu: **Python 3.10 trở lên**. Các lệnh dưới đây chạy trên **Windows PowerShell**:

```powershell
# 1. Tạo và kích hoạt môi trường ảo
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Cài thư viện chạy ứng dụng
python -m pip install -r requirements.txt

# 3. (Tùy chọn) Nạp dữ liệu mẫu tiếng Việt để xem demo ngay
python scripts/seed_demo.py
# Hoặc xóa sạch và tạo lại bộ demo:
python scripts/seed_demo.py --reset

# 4. Khởi chạy server
python -m uvicorn app.main:app --reload
```

Sau khi server chạy, truy cập:
- **Giao diện Sổ Thu Chi:** http://127.0.0.1:8000/
- **OpenAPI / Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc
- **Kiểm tra trạng thái:** http://127.0.0.1:8000/api/v1/health

Có thể chỉ định đường dẫn file SQLite tùy chọn qua biến môi trường `DATABASE_PATH` (mặc định là `data/expenses.db`).

### Thử nhanh bằng PowerShell

```powershell
# Tạo danh mục
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/categories" `
  -ContentType "application/json" `
  -Body '{"name":"Ăn uống","description":"Chi phí ăn uống hằng ngày"}'

# Lấy thống kê & chuỗi thời gian theo tháng
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/summary?group_by=month"
```

---

## 9. Kiểm thử tự động

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

Bộ test gồm `22` test cases:
- `tests/test_api.py`: kiểm thử vòng đời CRUD đầy đủ (`GET`/`POST`/`PUT`/`PATCH`/`DELETE`), header `Location` & `X-Request-ID`, xung đột `409` Unicode, lỗi RFC 7807 `404`/`422`, phân trang, tìm kiếm tiếng Việt, sắp xếp, tổng hợp `summary` & `timeline` (`day`/`month`), và phục vụ tài nguyên frontend.
- `tests/test_database.py`: kiểm thử SQLite `WAL` & truy cập đa luồng, nâng cấp an toàn từ schema v1 sang v2, script `seed_demo.py` idempotent, và kiểm tra `EXPLAIN QUERY PLAN` sử dụng index.

---

## 10. Lưu ý bảo mật & định hướng mở rộng

- **Phạm vi hiện tại:** Ứng dụng thiết kế cho một người dùng chạy cục bộ, chưa tích hợp xác thực (JWT/Session) và phân quyền. Không đưa trực tiếp lên Internet công khai khi chưa bổ sung lớp auth, HTTPS, rate limiting và sao lưu DB tự động.
- **Định hướng mở rộng:** Tầng `services/` và `repositories/` đã tách rời khỏi FastAPI và SQLite nên dễ dàng bổ sung bảng `users`, chuyển sang PostgreSQL/Alembic hoặc đóng gói Docker khi cần triển khai nhiều người dùng.
