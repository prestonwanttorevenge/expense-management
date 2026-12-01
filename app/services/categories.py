import sqlite3
from typing import Any

from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.categories import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryReplace, CategoryUpdate


class CategoryService:
    """Business logic for managing income/expense categories."""

    def __init__(self, repo: CategoryRepository) -> None:
        self.repo = repo

    def list_categories(self) -> list[dict[str, Any]]:
        return self.repo.list_all()

    def get_category(self, category_id: int) -> dict[str, Any]:
        category = self.repo.get_by_id(category_id)
        if category is None:
            raise NotFoundError("Không tìm thấy danh mục.", code="CATEGORY_NOT_FOUND")
        return category

    def create_category(self, payload: CategoryCreate) -> dict[str, Any]:
        if self.repo.exists_by_name(payload.name):
            raise ConflictError(
                "Tên danh mục đã tồn tại.", code="CATEGORY_ALREADY_EXISTS"
            )
        try:
            return self.repo.create(name=payload.name, description=payload.description)
        except sqlite3.IntegrityError as exc:
            self.repo.db.rollback()
            raise ConflictError(
                "Tên danh mục đã tồn tại.", code="CATEGORY_ALREADY_EXISTS"
            ) from exc

    def replace_category(
        self, category_id: int, payload: CategoryReplace
    ) -> dict[str, Any]:
        if not self.repo.exists(category_id):
            raise NotFoundError("Không tìm thấy danh mục.", code="CATEGORY_NOT_FOUND")
        if self.repo.exists_by_name(payload.name, exclude_id=category_id):
            raise ConflictError(
                "Tên danh mục đã tồn tại.", code="CATEGORY_ALREADY_EXISTS"
            )
        try:
            updated = self.repo.update(
                category_id,
                {"name": payload.name, "description": payload.description},
            )
        except sqlite3.IntegrityError as exc:
            self.repo.db.rollback()
            raise ConflictError(
                "Tên danh mục đã tồn tại.", code="CATEGORY_ALREADY_EXISTS"
            ) from exc
        if updated is None:
            raise NotFoundError("Không tìm thấy danh mục.", code="CATEGORY_NOT_FOUND")
        return updated

    def update_category(
        self, category_id: int, payload: CategoryUpdate
    ) -> dict[str, Any]:
        if not self.repo.exists(category_id):
            raise NotFoundError("Không tìm thấy danh mục.", code="CATEGORY_NOT_FOUND")
        values = payload.model_dump(exclude_unset=True)
        if "name" in values and self.repo.exists_by_name(
            values["name"], exclude_id=category_id
        ):
            raise ConflictError(
                "Tên danh mục đã tồn tại.", code="CATEGORY_ALREADY_EXISTS"
            )
        try:
            updated = self.repo.update(category_id, values)
        except sqlite3.IntegrityError as exc:
            self.repo.db.rollback()
            raise ConflictError(
                "Tên danh mục đã tồn tại.", code="CATEGORY_ALREADY_EXISTS"
            ) from exc
        if updated is None:
            raise NotFoundError("Không tìm thấy danh mục.", code="CATEGORY_NOT_FOUND")
        return updated

    def delete_category(self, category_id: int) -> None:
        try:
            deleted = self.repo.delete(category_id)
        except sqlite3.IntegrityError as exc:
            self.repo.db.rollback()
            raise ConflictError(
                "Không thể xóa danh mục đang được sử dụng bởi giao dịch.",
                code="CATEGORY_IN_USE",
            ) from exc
        if not deleted:
            raise NotFoundError("Không tìm thấy danh mục.", code="CATEGORY_NOT_FOUND")
