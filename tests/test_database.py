from concurrent.futures import ThreadPoolExecutor

from app.database import connect_db


def test_connection_can_be_used_by_a_worker_thread(tmp_path):
    connection = connect_db(tmp_path / "test.db")
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            result = worker.submit(
                lambda: connection.execute("SELECT 1").fetchone()[0]
            ).result()
        assert result == 1
    finally:
        connection.close()
