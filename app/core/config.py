import os
from pathlib import Path

API_V1_PREFIX = "/api/v1"
APP_TITLE = "Alikaka — Personal Expense Tracker API"
APP_VERSION = "2.0.0"
APP_DESCRIPTION = (
    "REST API quản lý thu nhập, chi tiêu cá nhân, danh mục và thống kê dòng tiền "
    "(chuẩn /api/v1, RFC 7807 Problem Details, SQLite WAL)."
)


def get_default_db_path() -> Path:
    """Resolve the database path from environment or fall back to data/expenses.db."""
    return Path(os.environ.get("DATABASE_PATH", "data/expenses.db"))
