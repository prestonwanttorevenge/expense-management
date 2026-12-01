from fastapi import APIRouter

from app.api.v1 import categories, health, summary, transactions
from app.core.config import API_V1_PREFIX

api_v1_router = APIRouter(prefix=API_V1_PREFIX)
api_v1_router.include_router(health.router)
api_v1_router.include_router(categories.router)
api_v1_router.include_router(transactions.router)
api_v1_router.include_router(summary.router)
