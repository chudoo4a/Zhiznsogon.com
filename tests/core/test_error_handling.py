"""Тесты обработки ошибок."""

import pytest
from core.error_handling import (
    AppError, ErrorCodes, TravelError, ValidationError,
    NotFoundError, UnauthorizedError, ForbiddenError,
    MediaError, RouteError, ParsingError, RouteValidationError
)


def test_app_error_defaults():
    """Тест AppError с значениями по умолчанию."""
    error = AppError(code="ERR_TEST", message="Test message", status=500, metadata=None)
    assert error["code"] == "ERR_TEST"
    assert error["message"] == "Test message"
    assert error["status"] == 500
    assert error["metadata"] is None


def test_app_error_with_metadata():
    """Тест AppError с метаданными."""
    error = AppError(
        code="ERR_CUSTOM",
        message="Custom error",
        status=422,
        metadata={"field": "name", "value": ""}
    )
    assert error["status"] == 422
    assert error["metadata"] == {"field": "name", "value": ""}


def test_error_codes():
    """Тест кодов ошибок."""
    assert ErrorCodes.INTERNAL_ERROR == "ERR_INTERNAL"
    assert ErrorCodes.VALIDATION_ERROR == "ERR_VALIDATION"
    assert ErrorCodes.NOT_FOUND == "ERR_NOT_FOUND"
    assert ErrorCodes.UNAUTHORIZED == "ERR_UNAUTHORIZED"
    assert ErrorCodes.FORBIDDEN == "ERR_FORBIDDEN"


def test_validation_error():
    """Тест ValidationError."""
    error = ValidationError(message="Field is required", field="name")
    assert error.status == 400
    assert error.code == ErrorCodes.VALIDATION_ERROR
    assert error.metadata["field"] == "name"


def test_not_found_error():
    """Тест NotFoundError."""
    error = NotFoundError("User", "user-123")
    assert error.status == 404
    assert "user-123" in error.message
    assert error.metadata["resource"] == "User"


def test_unauthorized_error():
    """Тест UnauthorizedError."""
    error = UnauthorizedError()
    assert error.status == 401
    assert error.code == ErrorCodes.UNAUTHORIZED


def test_forbidden_error():
    """Тест ForbiddenError."""
    error = ForbiddenError()
    assert error.status == 403
    assert error.code == ErrorCodes.FORBIDDEN


def test_media_error():
    """Тест MediaError."""
    error = MediaError(code="ERR_UPLOAD", message="Upload failed")
    assert error.status == 400
    assert error.code == "ERR_UPLOAD"


def test_route_error():
    """Тест RouteError."""
    error = RouteError(code="ERR_PARSING", message="Route parsing failed")
    assert error.status == 400
    assert error.code == "ERR_PARSING"


def test_parsing_error():
    """Тест ParsingError."""
    error = ParsingError(format="gpx", detail="Missing trk element")
    assert error.status == 400
    assert error.code == ErrorCodes.PARSING_FAILED
    assert error.metadata["format"] == "gpx"


def test_route_validation_error():
    """Тест RouteValidationError."""
    error = RouteValidationError(code="ERR_ROUTE_VALIDATION", message="Invalid coordinates")
    assert isinstance(error, TravelError)
    assert error.status == 400