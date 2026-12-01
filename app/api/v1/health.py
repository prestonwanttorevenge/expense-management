from fastapi import APIRouter

from app.api.deps import DbDep
from app.core.config import APP_VERSION
from app.schemas.common import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut, summary="Kiểm tra trạng thái API và DB")
def health_check(db: DbDep) -> HealthOut:
    db.execute("SELECT 1").fetchone()
    return HealthOut(status="ok", version=APP_VERSION, database="ok")
