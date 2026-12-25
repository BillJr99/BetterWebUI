"""The service-to-service key (contract K).

BetterWebUI is a local server on the operator's machine, and it calls three
local sibling services (CLK, AutoGUI, OSScreenObserver). Those services expose
the desktop, the shell and the screen, so every call between them carries a
shared secret in the ``X-Service-Key`` header.

The key never leaves the machine's disk unless someone puts it there: it lives
in ``local-keys/service.key`` at this repository's root (gitignored), is read
from the environment first, and is compared with ``hmac.compare_digest``.

A program running as the same user can read the key file. That is stated here
and in the README; the key stops other users on the host and anything that only
has the HTTP port.
"""
from __future__ import annotations

import hmac
import ipaddress
import logging
import os
import secrets
import socket
import stat
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:  # pragma: no cover - import cycle at runtime
    from fastapi import Request

logger = logging.getLogger("betterwebui.service_key")

KEY_DIR_NAME = "local-keys"
KEY_FILE_NAME = "service.key"
KEY_HEADER = "X-Service-Key"
#: Sibling repositories whose own key file may be reused, nearest first.
PEER_KEY_DIRS = ("OSScreenObserver", "AutoGUI")
#: Only the loopback names are accepted without an explicit allow list.
#: ``testclient`` and ``testserver`` are FastAPI's TestClient defaults, not a
#: real deployment; the client fixture sends them so the gate can be tested.
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient", "testserver"})

_env_key: Optional[str] = None
_file_key: Optional[str] = None


def reset_cache() -> None:
    """Forget the remembered key (tests and a key rotation)."""
    global _env_key, _file_key
    _env_key = None
    _file_key = None


class ServiceKeyError(RuntimeError):
    """No usable service key."""


def repo_root() -> Path:
    """The repository root: the nearest ``.git`` at or above this file.

    This is what makes the sibling key directories (``../OSScreenObserver``,
    ``../AutoGUI``) resolve in a checkout; a deployment that copies the code
    without ``.git`` falls back to this module's directory.
    """
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        if (candidate / ".git").exists():
            return candidate
    return here


def key_dir() -> Path:
    """This repository's ``local-keys/`` directory."""
    from . import storage

    return storage.ROOT / KEY_DIR_NAME


def key_path() -> Path:
    return key_dir() / KEY_FILE_NAME


def candidate_paths() -> list[Path]:
    """Every file this process may read a key from, nearest first.

    The environment decides which one wins; this list is what the lookup walks
    when no environment variable is set. The peers are sibling checkouts of
    this repository (``../OSScreenObserver``, ``../AutoGUI``).
    """
    paths = [key_path()]
    # The peers are sibling checkouts of this repository, so they hang off the
    # repository root. ``key_dir().parent`` is storage's data directory, which
    # names a folder that never exists.
    root = repo_root()
    for peer in PEER_KEY_DIRS:
        paths.append(root.parent / peer / KEY_DIR_NAME / KEY_FILE_NAME)
    seen: set[str] = set()
    out: list[Path] = []
    for p in paths:
        text = str(p)
        if text not in seen:
            seen.add(text)
            out.append(p)
    return out


def _read_file(path: Path) -> Optional[str]:
    try:
        raw = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return raw or None


def load_service_key() -> str:
    """The key this server sends to the sibling services.

    Order: ``GUI_SERVICE_KEY``, the file named by ``GUI_SERVICE_KEY_FILE``, then
    this repository's own ``local-keys/service.key``, then each sibling's. The
    first source that yields a non-empty value wins and is remembered.
    """
    global _env_key, _file_key
    if _env_key:
        return _env_key
    env = os.environ.get("GUI_SERVICE_KEY", "").strip()
    if env:
        _env_key = env
        return _env_key

    named = os.environ.get("GUI_SERVICE_KEY_FILE", "").strip()
    paths = [Path(named)] if named else candidate_paths()
    if _file_key:
        for p in paths:
            if _read_file(p) == _file_key:
                return _file_key
    for p in paths:
        value = _read_file(p)
        if value:
            _file_key = value
            return _file_key
    raise ServiceKeyError(
        "No service key. Run scripts/generate_service_key.py, or set GUI_SERVICE_KEY."
    )


def key_status() -> dict[str, object]:
    """What ``--check`` and the startup log print: presence and permissions.

    Never the key itself.
    """
    path = key_path()
    present = _read_file(path) is not None
    entry: dict[str, object] = {"path": str(path), "present": present}
    if present:
        try:
            mode = stat.S_IMODE(path.stat().st_mode)
        except OSError:
            mode = None
        entry["mode"] = f"{mode:04o}" if mode is not None else "unknown"
        entry["owner_only"] = bool(mode is not None and mode & 0o077 == 0)
    return entry


def new_key() -> str:
    """A fresh url-safe key, 32 random bytes (contract K)."""
    return secrets.token_urlsafe(32)


def _write_owner_only(path: Path, text: str) -> None:
    """Create ``path`` with mode 0600 from the first byte.

    ``O_EXCL`` means a second process cannot win the same file, and the mode is
    set by the OS rather than by a chmod that runs after the key is on disk.
    An existing file (the ``.new`` temp file) is written in place instead.
    """
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def ensure_key_file(path: Optional[Path] = None) -> tuple[Path, bool]:
    """Create ``path`` (default this repository's key file) when absent.

    Returns ``(path, created)``. An existing file is left alone; callers that
    want a new key use :func:`rotate_key_file`.
    """
    target = path or key_path()
    existing = _read_file(target)
    if existing:
        _chmod_owner_only(target)
        return target, False
    target.parent.mkdir(parents=True, exist_ok=True)
    _write_owner_only(target, new_key() + "\n")
    return target, True


def rotate_key_file(path: Optional[Path] = None) -> Path:
    """Replace the key at ``path`` with a fresh one."""
    target = path or key_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".new")
    _write_owner_only(tmp, new_key() + "\n")
    _chmod_owner_only(tmp)
    tmp.replace(target)
    return target


def _chmod_owner_only(path: Path) -> None:
    """Best effort ``0600``. Windows has no chmod bits; the README says so."""
    try:
        path.chmod(0o600)
    except OSError as exc:  # pragma: no cover - platform dependent
        logger.warning("Could not tighten permissions on %s: %s", path, exc)


def key_is_ignored(path: Optional[Path] = None) -> bool:
    """True when git would ignore the key file (checked with git check-ignore)."""
    import subprocess

    target = path or key_path()
    try:
        proc = subprocess.run(
            ["git", "check-ignore", "-q", str(target)],
            capture_output=True,
        )
    except OSError:
        return False
    return proc.returncode == 0


def split_host(host: str) -> str:
    """A Host header's name, without its port, in every spelling.

    A bracketed IPv6 literal (``[::1]:8765``) is the one form where a plain
    ``split(":")`` is wrong: it would return ``"["``. One helper, used by the
    middleware, the redeem route and the panel routes, so the three cannot
    drift. ``testclient``/``testserver`` are FastAPI's TestClient defaults and
    are in the loopback allow list.
    """
    name = (host or "").strip().lower()
    if name.startswith("["):
        end = name.find("]")
        return name[1:end] if end != -1 else name
    return name.rsplit(":", 1)[0]


def request_host(request: "Request") -> str:
    """The Host header's name, without its port."""
    return split_host(request.headers.get("host", ""))


def healthz_body(request: "Request") -> dict[str, object]:
    """``/api/healthz``: only ``{"ok":true,"auth":"required"}`` without the key.

    The contract's wording. A caller holding the key gets the same shape with
    ``auth`` set to ``ok``, so a healthcheck needs no key and nothing else leaks
    through this route.
    """
    try:
        expected = load_service_key()
    except ServiceKeyError:
        return {"ok": True, "auth": "required"}
    if not is_valid_key(request_key(request), expected):
        return {"ok": True, "auth": "required"}
    return {"ok": True, "auth": "ok"}


def request_key(request: "Request") -> Optional[str]:
    """The key a caller sent, or None."""
    return request.headers.get(KEY_HEADER)


def is_valid_key(sent: Optional[str], expected: Optional[str]) -> bool:
    """Constant-time compare of two keys, both possibly absent."""
    if not sent or not expected:
        return False
    return hmac.compare_digest(sent.encode("utf-8"), expected.encode("utf-8"))


def host_allowed(host: str) -> bool:
    """Loopback always; anything else needs ``BETTERWEBUI_ALLOWED_HOSTS``.

    A name that resolves to loopback counts as loopback, so ``localhost`` and a
    docker port mapping (``localhost:8080`` behind the proxy) both work without
    opening the gate to any other host.
    """
    if not host:
        return False
    if host in LOOPBACK_HOSTS or host.endswith(".localhost"):
        return True
    allowed = {
        h.strip().lower()
        for h in os.environ.get("BETTERWEBUI_ALLOWED_HOSTS", "").split(",")
        if h.strip()
    }
    if host.lower() in allowed:
        return True
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    return all(
        ipaddress.ip_address(info[4][0]).is_loopback
        for info in infos
    )


def origin_allowed(origin: Optional[str], own_origin: Optional[str]) -> bool:
    """An Origin header must match this server's own origin or be allow-listed."""
    if origin is None:
        return True
    allowed = {
        o.strip().lower()
        for o in os.environ.get("BETTERWEBUI_ALLOWED_ORIGINS", "").split(",")
        if o.strip()
    }
    return origin.lower() in allowed or (own_origin is not None and origin.lower() == own_origin.lower())
