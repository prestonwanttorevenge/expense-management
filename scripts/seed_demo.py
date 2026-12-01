"""Seed realistic Vietnamese personal finance demo data into SQLite."""

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import get_default_db_path
from app.db.sqlite import UTC_NOW_EXPR, connect_db, init_db

DEMO_CATEGORIES = [
    ("Ăn uống", "Bữa chính, cà phê, ăn vặt hằng ngày"),
    ("Nhà ở & Điện nước", "Tiền thuê nhà, điện, nước, internet"),
    ("Di chuyển", "Xăng xe, gửi xe, Grab"),
    ("Mua sắm", "Quần áo, đồ gia dụng, thiết bị"),
    ("Giải trí", "Xem phim, sách, du lịch"),
    ("Lương chính", "Thu nhập lương cố định hằng tháng"),
    ("Freelance", "Dự án ngoài và thưởng hiệu suất"),
]


def _build_demo_transactions(today: date) -> list[tuple[int, str, str, str, str]]:
    """Build (amount, type, category_name, iso_date, note) entries spread across days."""
    first_of_month = today.replace(day=1)
    prev_month_end = first_of_month - timedelta(days=1)

    def days_ago(n: int) -> str:
        return (today - timedelta(days=n)).isoformat()

    def prev_month_day(day_num: int) -> str:
        return prev_month_end.replace(day=min(day_num, prev_month_end.day)).isoformat()

    return [
        # 12 giao dịch gần đây (rải đều để biểu đồ ngày hiển thị nhiều cột rõ nét)
        (22_000_000, "income", "Lương chính", days_ago(0), "Lương tháng hiện tại"),
        (4_500_000, "income", "Freelance", days_ago(3), "Thiết kế API cho khách hàng"),
        (5_800_000, "expense", "Nhà ở & Điện nước", days_ago(0), "Tiền thuê phòng và điện nước"),
        (450_000, "expense", "Nhà ở & Điện nước", days_ago(2), "Cước Internet cáp quang"),
        (65_000, "expense", "Ăn uống", days_ago(0), "Cơm trưa văn phòng"),
        (55_000, "expense", "Ăn uống", days_ago(1), "Cà phê làm việc buổi sáng"),
        (320_000, "expense", "Ăn uống", days_ago(4), "Đi ăn lẩu cuối tuần"),
        (145_000, "expense", "Ăn uống", days_ago(5), "Mua đồ ăn sáng và trái cây"),
        (120_000, "expense", "Di chuyển", days_ago(1), "Đổ xăng xe máy"),
        (85_000, "expense", "Di chuyển", days_ago(6), "Đặt xe đi gặp đối tác"),
        (790_000, "expense", "Mua sắm", days_ago(3), "Mua bàn phím cơ văn phòng"),
        (240_000, "expense", "Giải trí", days_ago(5), "Vé xem phim cuối tuần"),
        # 6 giao dịch tháng trước (phục vụ lọc Tháng trước & biểu đồ nhiều tháng)
        (21_000_000, "income", "Lương chính", prev_month_day(1), "Lương tháng trước"),
        (3_200_000, "income", "Freelance", prev_month_day(14), "Bảo trì hệ thống web"),
        (5_750_000, "expense", "Nhà ở & Điện nước", prev_month_day(5), "Tiền nhà & phí dịch vụ"),
        (1_850_000, "expense", "Ăn uống", prev_month_day(16), "Chi phí ăn uống nửa tháng trước"),
        (620_000, "expense", "Mua sắm", prev_month_day(21), "Mua đồ gia dụng"),
        (380_000, "expense", "Giải trí", prev_month_day(24), "Mua sách kỹ thuật"),
    ]


def seed_database(db_path: Path, reset: bool = False) -> tuple[int, int]:
    init_db(db_path)
    conn = connect_db(db_path)
    try:
        if reset:
            conn.execute("DELETE FROM transactions")
            conn.execute("DELETE FROM categories")
            conn.commit()

        existing_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        if existing_count > 0 and not reset:
            cat_count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
            return cat_count, existing_count

        category_ids: dict[str, int] = {}
        for name, description in DEMO_CATEGORIES:
            row = conn.execute(
                "SELECT id FROM categories WHERE name = ?", (name,)
            ).fetchone()
            if row is None:
                cur = conn.execute(
                    f"""
                    INSERT INTO categories (name, description, created_at, updated_at)
                    VALUES (?, ?, {UTC_NOW_EXPR}, {UTC_NOW_EXPR})
                    """,
                    (name, description),
                )
                category_ids[name] = int(cur.lastrowid)
            else:
                category_ids[name] = int(row["id"])

        for amount, tx_type, cat_name, tx_date, note in _build_demo_transactions(
            date.today()
        ):
            conn.execute(
                f"""
                INSERT INTO transactions (amount, type, category_id, date, note, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, {UTC_NOW_EXPR}, {UTC_NOW_EXPR})
                """,
                (amount, tx_type, category_ids[cat_name], tx_date, note),
            )
        conn.commit()
        total_cats = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        total_txs = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        return total_cats, total_txs
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo data for Alikaka.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Xóa dữ liệu cũ và nạp lại bộ dữ liệu mẫu.",
    )
    args = parser.parse_args()
    db_path = get_default_db_path()
    cats, txs = seed_database(db_path, reset=args.reset)
    print(f"Database ready at {db_path}: {cats} categories, {txs} transactions.")


if __name__ == "__main__":
    main()
