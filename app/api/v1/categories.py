from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from app.api.deps import CategoryServiceDep
from app.core.config import API_V1_PREFIX
from app.schemas.category import (
    CategoryCreate,
    CategoryOut,
    CategoryReplace,
    CategoryUpdate,
)

router = APIRouter(prefix="/categories", tags=["categories"])

CategoryIdPath = Annotated[int, Path(ge=1, description="ID danh mục (số nguyên dương)")]


@router.get("", response_model=list[CategoryOut], summary="Danh sách danh mục")
def list_categories(service: CategoryServiceDep):
    return service.list_categories()


@router.post(
    "",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo danh mục mới",
)
def create_category(
    payload: CategoryCreate,
    response: Response,
    service: CategoryServiceDep,
):
    created = service.create_category(payload)
    response.headers["Location"] = f"{API_V1_PREFIX}/categories/{created['id']}"
    return created


@router.get("/{category_id}", response_model=CategoryOut, summary="Chi tiết danh mục")
def get_category(category_id: CategoryIdPath, service: CategoryServiceDep):
    return service.get_category(category_id)


@router.put("/{category_id}", response_model=CategoryOut, summary="Thay thế toàn phần danh mục")
def replace_category(
    category_id: CategoryIdPath,
    payload: CategoryReplace,
    service: CategoryServiceDep,
):
    return service.replace_category(category_id, payload)


@router.patch("/{category_id}", response_model=CategoryOut, summary="Cập nhật một phần danh mục")
def update_category(
    category_id: CategoryIdPath,
    payload: CategoryUpdate,
    service: CategoryServiceDep,
):
    return service.update_category(category_id, payload)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa danh mục",
)
def delete_category(category_id: CategoryIdPath, service: CategoryServiceDep):
    service.delete_category(category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
