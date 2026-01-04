"""Exceptions for the Firewalla integration."""


class FirewallaError(Exception):
    """Base exception for Firewalla integration."""


class FirewallaAPIError(FirewallaError):
    """Base exception for Firewalla API errors."""


class FirewallaAuthError(FirewallaAPIError):
    """Authentication failed."""


class FirewallaRateLimitError(FirewallaAPIError):
    """Rate limit exceeded."""


class FirewallaConnectionError(FirewallaAPIError):
    """Connection to Firewalla API failed."""


class FirewallaValidationError(FirewallaError):
    """Data validation error."""
