"""
NeuroCity — Common Pydantic Schemas
=====================================
Shared response wrappers used across all routes.
Every API response follows the same envelope structure.
"""

from typing import Any, Optional, Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class SuccessResponse(BaseModel, Generic[T]):
    """
    Standard success response wrapper.

    All successful API responses use this envelope:
    {
        "success": true,
        "message": "Operation completed",
        "data": { ... }
    }
    """
    success: bool = True
    message: str = "OK"
    data: Optional[T] = None


class ErrorResponse(BaseModel):
    """
    Standard error response wrapper.

    All error responses use this envelope:
    {
        "success": false,
        "error": "Error type",
        "detail": "Detailed error message"
    }
    """
    success: bool = False
    error: str
    detail: Optional[str] = None


class PaginatedResponse(BaseModel, Generic[T]):
    """
    Paginated list response wrapper.

    Used by list endpoints that return many records:
    {
        "success": true,
        "total": 100,
        "page": 1,
        "page_size": 20,
        "items": [...]
    }
    """
    success: bool = True
    total: int
    page: int = 1
    page_size: int = 20
    items: list


class HealthStatus(BaseModel):
    """Response schema for the /health endpoint."""
    status: str
    app: str
    version: str
    environment: str
    services: dict