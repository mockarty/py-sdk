# Copyright (c) 2026 Mockarty. All rights reserved.
# SPDX-License-Identifier: MIT

"""Exception hierarchy for Mockarty SDK.

The Mockarty server emits one of two JSON envelopes for an error:

    {"error": "human message", "code": "not_found", "request_id": "..."}
    {"error": {"code": "approval_requires_human", "message": "...", ...}}

The nested shape is used by approval gates (for example a mission approve
call refused to an API key). Both shapes populate ``status_code``, ``code``
and ``message``. The ``code`` field is the stable, machine-readable identifier
for the error category and should be preferred over HTTP status codes when
branching on errors. See ``internal/errors.Kind`` in the server source for the
full list.
"""

from __future__ import annotations


class MockartyError(Exception):
    """Base exception for all Mockarty SDK errors."""


class MockartyAPIError(MockartyError):
    """Raised when the Mockarty API returns an error response.

    Attributes:
        status_code: HTTP status code (e.g. 404).
        message: Sanitized human-readable message from the server, read from
            either the flat ``error`` string or the nested ``error.message``.
            Never contains SQL, stack traces, or internal paths.
        code: Stable machine-readable error identifier (e.g. ``"not_found"``
            or ``"approval_requires_human"``). Read from either the flat
            ``code`` field or the nested ``error.code``. Empty when talking to an
            older server without the code field.
        request_id: Server-side correlation ID. Include it in bug reports.
        reason: Specific operation failure identifier, when supplied.
        run_id: Already saved launch ID. Inspect it before launching again.
        operation_id: Exact comment capture handle for a validated unknown outcome.
        capture_id: Companion capture handle; neither handle proves application.
        state: ``unknown`` only for a validated comment capture error.
    """

    def __init__(
        self,
        status_code: int,
        message: str,
        request_id: str | None = None,
        code: str | None = None,
        *,
        reason: str | None = None,
        run_id: str | None = None,
        operation_id: str | None = None,
        capture_id: str | None = None,
        state: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.message = message
        self.request_id = request_id
        self.code = code
        self.reason = reason
        self.run_id = run_id
        self.operation_id = operation_id
        self.capture_id = capture_id
        self.state = state
        parts = [f"HTTP {status_code}"]
        if code:
            parts.append(code)
        super().__init__(f"{' '.join(parts)}: {message}")


class MockartyValidationError(MockartyAPIError):
    """Raised when the request fails server-side validation (HTTP 400)."""


class MockartyNotFoundError(MockartyAPIError):
    """Raised when a requested resource is not found (HTTP 404)."""


class MockartyUnauthorizedError(MockartyAPIError):
    """Raised when authentication fails (HTTP 401)."""


class MockartyForbiddenError(MockartyAPIError):
    """Raised when the user lacks permission (HTTP 403)."""


class MockartyConflictError(MockartyAPIError):
    """Raised when a resource conflict occurs (HTTP 409)."""


class MockartyRateLimitError(MockartyAPIError):
    """Raised when the rate limit is exceeded (HTTP 429)."""


class MockartyServerError(MockartyAPIError):
    """Raised when the server returns a 5xx error."""


class MockartyUnavailableError(MockartyAPIError):
    """Raised when a server dependency is unavailable (HTTP 503)."""


class MockartyExternalError(MockartyAPIError):
    """Raised when an external system called by Mockarty fails (HTTP 502)."""


class MockartyConnectionError(MockartyError):
    """Raised when the client cannot connect to the Mockarty server."""


class MockartyTimeoutError(MockartyError):
    """Raised when a request to the Mockarty server times out."""


class MockartyTaskError(MockartyError):
    """Raised by ``wait_for_result`` when an agent task ends in a non-success
    terminal state (``failed`` / ``cancelled``).

    Attributes:
        task: The final task dict as returned by the server.
        status: The terminal status string that triggered the error.
    """

    def __init__(self, message: str, task: dict | None = None, status: str = "") -> None:
        super().__init__(message)
        self.task = task or {}
        self.status = status
