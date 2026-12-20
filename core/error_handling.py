"""Standardized Error Handling for Travel Website Modular Architecture.

This module provides a consistent error type and exception hierarchy
that all modules must use. This eliminates the "inconsistent error
handling" risk identified in the architecture review.

Key Principles:
1. All errors must be AppError instances or subclasses
2. Error codes are standardized and documented
3. Error propagation follows a strict pattern
4. Frontend can reliably parse error responses
"""

from __future__ import annotations

from core.shared_types import AppError
from typing import Optional


class ErrorCodes:
    """Standardized error codes used across all modules."""
    
    # General errors
    INTERNAL_ERROR = "ERR_INTERNAL"
    VALIDATION_ERROR = "ERR_VALIDATION"
    NOT_FOUND = "ERR_NOT_FOUND"
    UNAUTHORIZED = "ERR_UNAUTHORIZED"
    FORBIDDEN = "ERR_FORBIDDEN"
    
    # Media module errors
    UPLOAD_FAILED = "ERR_MEDIA_UPLOAD"
    PROCESSING_FAILED = "ERR_MEDIA_PROCESSING"
    STORAGE_FAILED = "ERR_MEDIA_STORAGE"
    GEOTAGGING_FAILED = "ERR_MEDIA_GEOTAGGING"
    INVALID_FORMAT = "ERR_MEDIA_INVALID_FORMAT"
    
    # Route module errors
    PARSING_FAILED = "ERR_ROUTE_PARSING"
    VALIDATION_FAILED = "ERR_ROUTE_VALIDATION"
    FORMAT_UNSUPPORTED = "ERR_ROUTE_UNSUPPORTED"
    EMPTY_ROUTE = "ERR_ROUTE_EMPTY"
    
    # Map module errors
    MAP_FAILED = "ERR_MAP_FAILED"
    GEOCODING_FAILED = "ERR_MAP_GEOCODING"
    TILES_FAILED = "ERR_MAP_TILES"
    
    # User/auth errors
    DUPLICATE_RESOURCE = "ERR_DUPLICATE"
    RATE_LIMITED = "ERR_RATE_LIMITED"
    CONFLICT = "ERR_CONFLICT"


class TravelError(Exception):
    """Base exception class for all travel website errors.
    
    All modules must raise TravelError (or its subclasses) instead of
    raw exceptions. This ensures consistent error propagation.
    """
    
    def __init__(
        self,
        code: str,
        message: str,
        status: int = 500,
        metadata: Optional[dict] = None,
    ):
        self.code = code
        self.message = message
        self.status = status
        self.metadata = metadata or {}
        super().__init__(message)
    
    def to_dict(self) -> AppError:
        """Convert exception to standardized AppError dict."""
        return {
            "code": self.code,
            "message": self.message,
            "status": self.status,
            "metadata": self.metadata,
        }


# Specific error subclasses for common scenarios


class ValidationError(TravelError):
    """Raised when input validation fails."""
    
    def __init__(self, message: str, field: Optional[str] = None, metadata: Optional[dict] = None):
        code = ErrorCodes.VALIDATION_ERROR
        extra_metadata = metadata or {}
        if field:
            extra_metadata["field"] = field
        super().__init__(code=code, message=message, status=400, metadata=extra_metadata)


class NotFoundError(TravelError):
    """Raised when a requested resource is not found."""
    
    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            code=ErrorCodes.NOT_FOUND,
            message=f"{resource} with id '{resource_id}' not found",
            status=404,
            metadata={"resource": resource, "resource_id": resource_id},
        )


class UnauthorizedError(TravelError):
    """Raised when user is not authenticated."""
    
    def __init__(self, message: str = "Authentication required"):
        super().__init__(
            code=ErrorCodes.UNAUTHORIZED,
            message=message,
            status=401,
        )


class ForbiddenError(TravelError):
    """Raised when user lacks permission."""
    
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(
            code=ErrorCodes.FORBIDDEN,
            message=message,
            status=403,
        )


class MediaError(TravelError):
    """Base class for media module errors."""
    
    def __init__(self, code: str, message: str, metadata: Optional[dict] = None):
        super().__init__(
            code=code,
            message=message,
            status=400,
            metadata=metadata,
        )


class UploadError(MediaError):
    """Raised when file upload fails."""
    
    def __init__(self, detail: str = "Upload failed", metadata: Optional[dict] = None):
        super().__init__(
            code=ErrorCodes.UPLOAD_FAILED,
            message=detail,
            metadata=metadata,
        )


class ProcessingError(MediaError):
    """Raised when media processing fails."""
    
    def __init__(self, detail: str = "Processing failed", metadata: Optional[dict] = None):
        super().__init__(
            code=ErrorCodes.PROCESSING_FAILED,
            message=detail,
            metadata=metadata,
        )


class RouteError(TravelError):
    """Base class for route module errors."""
    
    def __init__(self, code: str, message: str, metadata: Optional[dict] = None):
        super().__init__(
            code=code,
            message=message,
            status=400,
            metadata=metadata,
        )


class ParsingError(RouteError):
    """Raised when route file parsing fails."""
    
    def __init__(self, format: str, detail: str, metadata: Optional[dict] = None):
        super().__init__(
            code=ErrorCodes.PARSING_FAILED,
            message=f"Failed to parse {format}: {detail}",
            metadata={**metadata, "format": format} if metadata else {"format": format},
        )


class RouteValidationError(RouteError):
    """Raised when route data fails validation."""
    pass


# Error handler utility for API layer


def error_to_response(error: TravelError) -> dict:
    """Convert any TravelError to a standardized API response dict.
    
    Used in API layer to ensure consistent error JSON responses.
    """
    return {
        "error": error.to_dict(),
        "success": False,
    }


# Helper to raise errors from module code


def raise_error(code: str, message: str, status: int = 500, metadata: Optional[dict] = None) -> None:
    """Utility function to raise TravelError with standardized code."""
    raise TravelError(code=code, message=message, status=status, metadata=metadata)