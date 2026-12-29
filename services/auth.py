"""The service key gate and the browser checks that run before it (contract K).

Every route needs ``X-Service-Key`` except ``/api/healthz``, the server's own
page (``/`` and ``/index.html``) and ``/static/``. A missing or wrong key is
401 with the contract's envelope.

Browser checks run first, on every path, so a page cannot use a valid key from
another site:

* Host must be loopback or in ``BETTERWEBUI_ALLOWED_HOSTS`` (DNS rebinding).
* Origin, when sent, must be this server's own origin or allow-listed.
* ``Sec-Fetch-Site: cross-site`` is refused.

A CORS ``*`` never lifts the key: the header is required either way.
"""
from __future__ import annotations

import logging
import secrets
import time
from typing import Callable, Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from . import service_key

logger = logging.getLogger("betterwebui.auth")

#: Paths that never need the key. The shell's own page is here because the
#: browser loads it before it holds a session cookie; ``/static/`` is a prefix.
#: There is deliberately no code route here: a one-time code is printed at
#: start and spent by the page, never handed out by a GET. `/api/test/session-code`
#: is the one exception, because a browser cannot read the printed line; its
#: handler returns 404 unless BWUI_TEST_MODE=1, so it mints nothing in production.
PUBLIC_PATHS = frozenset({"/api/healthz", "/api/session/redeem", "/api/test/session-code"})
ROOT_PATHS = frozenset({"/", "/index.html"})
#: Only the static assets are public without a session. ``/uploads/`` holds the
#: operator's own files, so it needs the key or the session cookie like any
#: other route.
_PREFIXES = ("/static/",)

#: A browser proves it is this server's own page by holding a session cookie
#: (contract K): the key itself never reaches the page. The server issues the
#: exact value, keeps it in memory with its expiry, and drops it afterwards.
SESSION_COOKIE = "bwui_service"
SESSION_TTL_SECONDS = 12 * 60 * 60

#: value -> monotonic deadline. Issued by the redeem route only.
_sessions: dict[str, float] = {}

#: One-time codes. The server prints the URL that carries one; no route hands a
#: code out.
_pending_codes: dict[str, float] = {}
_code_ttl = 5 * 60


def new_session_value() -> str:
    """A fresh session value. It means nothing until it is stored by the redeem route."""
    return secrets.token_urlsafe(24)


def _prune_sessions() -> None:
    now = time.monotonic()
    for value in [v for v, at in _sessions.items() if now >= at]:
        _sessions.pop(value, None)


def session_accepted(value: Optional[str]) -> bool:
    """True when ``value`` is a cookie this server handed out and has not expired."""
    if not value:
        return False
    _prune_sessions()
    return value in _sessions


def set_session_cookie(response: Response) -> None:
    """Hand the browser its session cookie (HttpOnly, SameSite=Strict, 12 h).

    The value is stored in memory with the same deadline as the cookie, so the
    server is the only thing that can make a cookie count.
    """
    value = new_session_value()
    _sessions[value] = time.monotonic() + SESSION_TTL_SECONDS
    response.set_cookie(
        SESSION_COOKIE,
        value,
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


class ServiceKeyMiddleware(BaseHTTPMiddleware):
    """Reject a request that lacks a valid key or comes from another origin."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        public = path in PUBLIC_PATHS or path in ROOT_PATHS or path.startswith(_PREFIXES)

        # The browser checks run for every path, a public one too: a page on
        # another host must not even reach a public route. Only the key is
        # skipped for a public path.
        if not service_key.host_allowed(service_key.request_host(request)):
            return forbidden("host is not a loopback name or an allowed host")

        if request.headers.get("sec-fetch-site") == "cross-site":
            return forbidden("cross-site request")

        if not service_key.origin_allowed(request.headers.get("origin"), _own_origin(request)):
            return forbidden("origin is not this server's own origin")

        if public:
            return await call_next(request)

        # A same-origin browser holds a session cookie instead of the key. The
        # cookie counts only when it is one this server issued, and only for a
        # request that carries this server's own Origin or Referer, so another
        # site cannot replay it from a form or an image.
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

    A request with neither header (a test client, or a fetch that omits it) is
    not this server's own page. The cookie is HttpOnly and SameSite=Strict, so
    a browser on another site never sends it; a state change with no Origin at
    all is refused rather than trusted.
    """
    own = (_own_origin(request) or "").lower()
    for header in ("origin", "referer"):
        value = request.headers.get(header)
        if not value:
            continue
        base = value.rsplit("/", 1)[0] if header == "referer" else value
        if own and base.lower() == own:
            return True
    return False


def _cookie_accepted(request: Request) -> bool:
    if not _own_page(request):
        return False
    return session_accepted(request.cookies.get(SESSION_COOKIE))


def new_session_code() -> str:
    """Store a one-time code and return it.

    Called only by the startup path, which prints the sign-in link once. No
    route mints a code: a GET that handed one out would let any program with
    the port take a session, which is the hole the review closed.
    """
    code = secrets.token_urlsafe(24)
    _prune_codes()
    _pending_codes[code] = time.monotonic()
    return code


def redeem_session_code(code: str) -> bool:
    """Consume a one-time code. One use, five minutes."""
    if not code:
        return False
    _prune_codes()
    at = _pending_codes.pop(code, None)
    return at is not None and time.monotonic() - at <= _code_ttl


def _prune_codes() -> None:
    now = time.monotonic()
    for code in [c for c, at in _pending_codes.items() if now - at > _code_ttl]:
        _pending_codes.pop(code, None)


def printed_signin_url(base_url: str) -> Optional[str]:
    """The one sign-in link the start-up path prints, with a fresh code.

    The code rides in the URL fragment, so it is never sent to the server and
    never lands in a Referer header or a proxy log. Returns ``None`` when no
    code could be minted, so a failure leaves no stale link behind.
    """
    try:
        code = new_session_code()
    except Exception:  # pragma: no cover - secrets only fails without entropy
        logger.warning("Could not mint a sign-in code", exc_info=True)
        return None
    return f"{base_url.rstrip('/')}/#code={code}"
