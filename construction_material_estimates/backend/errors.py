"""Custom exceptions. Every error the app raises on purpose has a clear message."""


class AppError(Exception):
    """Base class for all expected errors."""

    def __init__(self, message: str = "Something went wrong."):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """Bad input from the user."""


class AuthError(AppError):
    """Login / permission problem."""


class NotFoundError(AppError):
    """Item (material, supplier, project, line...) does not exist."""


class DuplicateError(AppError):
    """Item already exists."""


class StockError(AppError):
    """Not enough stock at the supplier(s)."""


class StorageError(AppError):
    """File could not be read or written."""
