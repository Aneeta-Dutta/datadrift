class DataDriftError(Exception):
    """Base class for all datadrift operational errors."""


class BaselineNotFoundError(DataDriftError):
    """Raised when a baseline file is missing or unreadable."""


class BaselineExistsError(DataDriftError):
    """Raised when writing a baseline would overwrite an existing one without --force."""


class EmptyDataError(DataDriftError):
    """Raised when the input has no columns at all."""
