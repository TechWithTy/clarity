from __future__ import annotations

class ClaritySDKError(Exception):
    """Base SDK error."""

class ConfigError(ClaritySDKError):
    pass

class NetworkError(ClaritySDKError):
    pass

class ParseError(ClaritySDKError):
    pass

class RateLimitError(ClaritySDKError):
    pass
