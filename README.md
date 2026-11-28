# Sổ Chi — REST API quản lý chi tiêu cá nhân

Ứng dụng ghi nhận thu nhập và chi tiêu cá nhân. Backend dùng FastAPI và SQLite;
giao diện tiếng Việt được viết bằng HTML, CSS và JavaScript thuần, được FastAPI
phục vụ tại trang chủ.

## Chức năng

- Tạo, xem, sửa và xóa giao dịch thu nhập hoặc chi tiêu.
- Tạo và quản lý danh mục.
- Lọc giao dịch theo khoảng ngày, danh mục và loại giao dịch.
- Xem tổng thu, tổng chi, chênh lệch thu chi và khoản chi theo danh mục.
- Dùng tiền Việt Nam đồng (VND); số tiền là số nguyên dương.

## Yêu cầu

- Python 3.10 trở lên.

## Cài đặt và chạy

Các lệnh sau dành cho Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Mở các địa chỉ sau khi server khởi động:

- Giao diện: http://127.0.0.1:8000/
- Tài liệu API tương tác: http://127.0.0.1:8000/docs
- Kiểm tra trạng thái: http://127.0.0.1:8000/health

SQLite tự tạo cơ sở dữ liệu tại `data/expenses.db`. Có thể đặt biến môi trường
`DATABASE_PATH` để dùng vị trí khác. File database và dữ liệu cục bộ được Git
bỏ qua, không đưa lên repository.

## Endpoint chính

| Phương thức | Endpoint | Mô tả |
| --- | --- | --- |
| `GET` | `/categories` | Danh sách danh mục |
| `POST` | `/categories` | Tạo danh mục |
| `GET`, `PATCH`, `DELETE` | `/categories/{category_id}` | Xem, sửa hoặc xóa danh mục |
| `GET`, `POST` | `/transactions` | Lọc danh sách hoặc tạo giao dịch |
| `GET`, `PATCH`, `DELETE` | `/transactions/{transaction_id}` | Xem, sửa hoặc xóa giao dịch |
| `GET` | `/summary` | Tổng thu, tổng chi và chi tiêu theo danh mục |
| `GET` | `/health` | Kiểm tra trạng thái API |

Giao dịch dùng `type` là `income` hoặc `expense`, ngày theo định dạng
`YYYY-MM-DD`. Danh sách và thống kê hỗ trợ lọc theo `start_date`, `end_date`,
`category_id` và `type`. Danh mục đang được giao dịch sử dụng không thể bị xóa.

## Kiểm thử

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Lưu ý triển khai

Đây là ứng dụng một người dùng và chưa có xác thực. Không đưa API lên Internet
công khai hoặc lưu dữ liệu chi tiêu thật trước khi bổ sung đăng nhập, phân quyền
và cơ chế lưu trữ/backup phù hợp. GitHub Pages chỉ phục vụ file tĩnh, không chạy
FastAPI; muốn dùng trực tuyến cần host backend và cơ sở dữ liệu riêng.
