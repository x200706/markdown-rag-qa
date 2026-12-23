class AppError(Exception):
    """Safe, user-facing message; never wrap a raw provider exception."""
