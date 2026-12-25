"""The service key gate and the browser checks that run before it (contract K).

Every route needs ``X-Service-Key`` except ``/api/healthz`` and the static
files. A missing or wrong key is 401 with the contract's envelope.

Browser checks come first, so a page cannot use a valid key from another site:

* Host must be loopback or in ``BETTERWEBUI_ALLOWED_HOSTS`` (DNS rebinding).
* Origin, when sent, must be this server's own origin or allow-listed.
* ``Sec-Fetch-Site: cross-site`` is refused.

A CORS ``*`` never lifts the key: the header is required either way.
"""
from __future__ import annotations

import logging
import time
from typing import Callable, Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from . import service_key

logger = logging.getLogger("betterwebui.auth")

#: Paths that never need the key.
PUBLIC_PATHS = frozenset({
    "/api/healthz",
    "/api/session/code",
    "/api/session/redeem",
})
_PREFIXES = ("/static/", "/uploads/")
#: The shell's own page is the one thing a browser loads before it holds a cookie.
ROOT_PATHS = frozenset({"/", "/index.html"})

#: A browser proves it is this server's own page by holding a short-lived
#: session cookie (contract K): the key itself never reaches the page.
SESSION_COOKIE = "bwui_service"
SESSION_TTL_SECONDS = 12 * 60 * 60

#: One-time codes handed out by the inspector page, exchanged once for a cookie.
_pending_codes: dict[str, float] = {}
_code_ttl = 5 * 60


def new_session_code() -> str:
    import secrets

    code = secrets.token_urlsafe(24)
    _prune_codes()
    _pending_codes[code] = time.monotonic()
    return code


def _prune_codes() -> None:
    now = time.monotonic()
    for code in [c for c, at in _pending_codes.items() if now - at > _code_ttl]:
        _pending_codes.pop(code, None)


def redeem_session_code(code: str) -> bool:
    """Exchange a one-time code for a session cookie. One use, five minutes."""
    if not code:
        return False
    _prune_codes()
    at = _pending_codes.pop(code, None)
    return at is not None and time.monotonic() - at <= _code_ttl


def set_session_cookie(response: Response) -> None:
    """Hand the browser its session cookie (HttpOnly, SameSite=Strict, 12 h)."""
    import secrets

    response.set_cookie(
        SESSION_COOKIE,
        secrets.token_urlsafe(24),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="strict",
        path="/",
    )


def unauthorized() -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"ok": False, "error": {"code": "Unauthorized"}},
    )


def forbidden(reason: str) -> JSONResponse:
    logger.info("Refusing a browser request: %s", reason)
    return JSONResponse(status_code=403, content={"ok": False, "error": {"code": "Forbidden", "detail": reason}})


def _own_origin(request: Request) -> Optional[str]:
    host = request.headers.get("host")
    if not host:
        return None
    scheme = request.headers.get("x-forwarded-proto") or ("https" if request.url.scheme == "https" else "http")
    return f"{scheme}://{host}"


def _request_host(request: Request) -> str:
    """The Host header's name. ``testclient`` is FastAPI's TestClient default."""
    return request.headers.get("host", "").split(":")[0]


class ServiceKeyMiddleware(BaseHTTPMiddleware):
    """Reject a request that lacks a valid key or comes from another origin."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        if path in PUBLIC_PATHS or path in ROOT_PATHS or path.startswith(_PREFIXES):
            return await call_next(request)

        host = _request_host(request)
        if not service_key.host_allowed(host):
            return forbidden("host is not a loopback name or an allowed host")

        if request.headers.get("sec-fetch-site") == "cross-site":
            return forbidden("cross-site request")

        if not service_key.origin_allowed(request.headers.get("origin"), _own_origin(request)):
            return forbidden("origin is not this server's own origin")

        # A same-origin browser holds a session cookie instead of the key. It is
        # accepted only when the Origin or Referer is this server's own page, so
        # another site cannot replay it from a form or an image.
        cookie_ok = _cookie_accepted(request)

        try:
            expected = service_key.load_service_key()
        except service_key.ServiceKeyError as exc:
            # No key on disk: nothing but /api/healthz answers. The reason goes
            # to the log, never into the response body.
            logger.warning("Request without a usable key: %s", exc)
            return unauthorized()

        header_ok = service_key.is_valid_key(service_key.request_key(request), expected)
        if not (header_ok or cookie_ok):
            return unauthorized()
        return await call_next(request)


def _own_page(request: Request) -> bool:
    """True when the request carries this server's own Origin or Referer.

    With neither header (a same-tab fetch, or a test client) the cookie is still
    accepted: it is HttpOnly and SameSite=Strict, so another site cannot send it.
    """
    own = (_own_origin(request) or "").lower()
    seen = False
    for header in ("origin", "referer"):
        value = request.headers.get(header)
        if not value:
            continue
        seen = True
        base = value.rsplit("/", 1)[0] if header == "referer" else value
        if own and base.lower() == own:
            return True
    return not seen


def _cookie_accepted(request: Request) -> bool:
    if not _own_page(request):
        return False
    value = request.cookies.get(SESSION_COOKIE)
    return bool(value)
