from django.core.exceptions import PermissionDenied


class ImmutableRecordError(Exception):
    """Raised when code tries to modify or delete a record that is locked for audit."""


class SignatureError(PermissionDenied):
    """Raised when an electronic signature cannot be applied (e.g. failed re-authentication)."""
