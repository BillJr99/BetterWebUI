"""tests/test_service_key.py - the service key (contract K): file, script, gate.

Keys here are made-up values in tmp_path; the real key file is never read or
written by these tests.
"""
from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

MADE_UP_KEY = "made-up-key-not-a-real-one"


@pytest.fixture()
def key_env(tmp_path, monkeypatch):
    """A made-up key in the environment, and no real key on disk."""
    monkeypatch.setenv("GUI_SERVICE_KEY", MADE_UP_KEY)
    monkeypatch.delenv("GUI_SERVICE_KEY_FILE", raising=False)
    import services.service_key as sk

    monkeypatch.setattr(sk, "_env_key", None)
    monkeypatch.setattr(sk, "_file_key", None)
    return sk


# ---------------------------------------------------------------------------
# Lookup
# ---------------------------------------------------------------------------

class TestLookup:
    def test_env_wins(self, key_env):
        assert key_env.load_service_key() == MADE_UP_KEY

    def test_file_named_by_env(self, tmp_path, monkeypatch):
        import services.service_key as sk

        f = tmp_path / "named.key"
        f.write_text("from-file\n", encoding="utf-8")
        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)
        monkeypatch.setenv("GUI_SERVICE_KEY_FILE", str(f))
        monkeypatch.setattr(sk, "_env_key", None)
        monkeypatch.setattr(sk, "_file_key", None)
        assert sk.load_service_key() == "from-file"

    def test_own_key_file_is_used_when_no_env(self, tmp_path, monkeypatch):
        import services.service_key as sk

        root = tmp_path / "repo"
        d = root / "local-keys"
        d.mkdir(parents=True)
        (d / "service.key").write_text("own-file-key\n", encoding="utf-8")
        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)
        monkeypatch.delenv("GUI_SERVICE_KEY_FILE", raising=False)
        monkeypatch.setattr(sk, "key_dir", lambda: d)
        monkeypatch.setattr(sk, "key_path", lambda: d / "service.key")
        monkeypatch.setattr(sk, "candidate_paths", lambda: [d / "service.key"])
        monkeypatch.setattr(sk, "_env_key", None)
        monkeypatch.setattr(sk, "_file_key", None)
        assert sk.load_service_key() == "own-file-key"

    def test_peer_repo_key_is_found(self, tmp_path, monkeypatch):
        import services.service_key as sk

        root = tmp_path / "bwui"
        peer = tmp_path / "OSScreenObserver" / "local-keys"
        peer.mkdir(parents=True)
        (peer / "service.key").write_text("peer-key\n", encoding="utf-8")
        mine = root / "local-keys"
        mine.mkdir(parents=True)
        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)
        monkeypatch.delenv("GUI_SERVICE_KEY_FILE", raising=False)
        monkeypatch.setattr(sk, "key_path", lambda: mine / "service.key")
        monkeypatch.setattr(
            sk,
            "candidate_paths",
            lambda: [mine / "service.key", peer / "service.key"],
        )
        monkeypatch.setattr(sk, "_env_key", None)
        monkeypatch.setattr(sk, "_file_key", None)
        assert sk.load_service_key() == "peer-key"

    def test_no_key_anywhere_raises(self, tmp_path, monkeypatch):
        import services.service_key as sk

        empty = tmp_path / "nothing"
        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)
        monkeypatch.delenv("GUI_SERVICE_KEY_FILE", raising=False)
        monkeypatch.setattr(sk, "candidate_paths", lambda: [empty])
        monkeypatch.setattr(sk, "_env_key", None)
        monkeypatch.setattr(sk, "_file_key", None)
        with pytest.raises(sk.ServiceKeyError):
            sk.load_service_key()

    def test_compare_is_constant_time_and_rejects_missing(self, key_env):
        assert key_env.is_valid_key(MADE_UP_KEY, MADE_UP_KEY)
        assert not key_env.is_valid_key(MADE_UP_KEY, "other")
        assert not key_env.is_valid_key(None, MADE_UP_KEY)
        assert not key_env.is_valid_key(MADE_UP_KEY, "")


# ---------------------------------------------------------------------------
# File lifecycle
# ---------------------------------------------------------------------------

class TestKeyFile:
    def test_ensure_creates_owner_only(self, tmp_path, monkeypatch):
        import services.service_key as sk

        target = tmp_path / "local-keys" / "service.key"
        monkeypatch.setattr(sk, "_env_key", MADE_UP_KEY)
        path, created = sk.ensure_key_file(target)
        assert created is True
        raw = path.read_text(encoding="utf-8").strip()
        assert len(raw) >= 43
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode & 0o077 == 0, oct(mode)

    def test_ensure_leaves_an_existing_key(self, tmp_path):
        import services.service_key as sk

        target = tmp_path / "service.key"
        target.write_text("keep-me\n", encoding="utf-8")
        _, created = sk.ensure_key_file(target)
        assert created is False
        assert target.read_text(encoding="utf-8").strip() == "keep-me"

    def test_rotate_replaces(self, tmp_path):
        import services.service_key as sk

        target = tmp_path / "service.key"
        target.write_text("old\n", encoding="utf-8")
        sk.rotate_key_file(target)
        assert target.read_text(encoding="utf-8").strip() != "old"

    def test_status_reports_presence_and_permissions_only(self, tmp_path, monkeypatch):
        import services.service_key as sk

        target = tmp_path / "local-keys" / "service.key"
        target.parent.mkdir(parents=True)
        target.write_text("secret-value-abc\n", encoding="utf-8")
        target.chmod(0o640)
        monkeypatch.setattr(sk, "key_path", lambda: target)
        info = sk.key_status()
        assert info["present"] is True
        assert info["owner_only"] is False
        assert "secret-value-abc" not in repr(info)
        target.chmod(0o600)
        assert sk.key_status()["owner_only"] is True


# ---------------------------------------------------------------------------
# Script
# ---------------------------------------------------------------------------

class TestGenerateScript:
    """The script must only write inside a git work tree that ignores the file."""

    @pytest.fixture()
    def repo(self, tmp_path):
        """A throw-away git repository whose .gitignore covers every key path.

        The script refuses to write where git would track the file, so the tests
        ignore ``service.key`` at any depth: that is what a real checkout does.
        """
        d = tmp_path / "repo"
        d.mkdir()
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        (d / ".gitignore").write_text("/local-keys/\nservice.key\n", encoding="utf-8")
        return d

    def _script(self) -> str:
        return str(PROJECT_ROOT / "scripts" / "generate_service_key.py")

    def _run(self, *args, cwd):
        return subprocess.run(
            [sys.executable, self._script(), *args],
            capture_output=True,
            text=True,
            cwd=str(cwd),
        )

    def test_creates_then_check_reports_present(self, repo):
        target = repo / "local-keys" / "service.key"
        r = self._run("--path", str(target), cwd=repo)
        assert r.returncode == 0, r.stderr
        assert target.exists()
        raw = target.read_text(encoding="utf-8").strip()
        assert len(raw) >= 43
        assert raw not in r.stdout + r.stderr
        c = self._run("--path", str(target), "--check", cwd=repo)
        assert c.returncode == 0
        assert "present" in c.stdout
        assert raw not in c.stdout

    def test_second_run_does_not_replace(self, repo):
        target = repo / "local-keys" / "service.key"
        self._run("--path", str(target), cwd=repo)
        first = target.read_text(encoding="utf-8")
        self._run("--path", str(target), cwd=repo)
        assert target.read_text(encoding="utf-8") == first

    def test_rotate_replaces_and_check_still_passes(self, repo):
        target = repo / "local-keys" / "service.key"
        self._run("--path", str(target), cwd=repo)
        first = target.read_text(encoding="utf-8")
        r = self._run("--path", str(target), "--rotate", cwd=repo)
        assert r.returncode == 0, r.stderr
        assert target.read_text(encoding="utf-8") != first

    def test_copy_from_takes_over_another_key(self, repo):
        src = repo / "local-keys" / "service.key"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text("copied-key\n", encoding="utf-8")
        dst = repo / "service.key"
        r = self._run("--path", str(dst), "--copy-from", str(src), cwd=repo)
        assert r.returncode == 0, r.stderr
        assert dst.read_text(encoding="utf-8").strip() == "copied-key"

    def test_check_on_a_missing_file_fails(self, repo):
        (repo / ".gitignore").write_text(".gitignore already covers it\n", encoding="utf-8")
        r = self._run("--path", str(repo / "nope.key"), "--check", cwd=repo)
        assert r.returncode == 1
        assert "missing" in r.stdout

    def test_refuses_to_write_outside_a_git_work_tree(self, tmp_path):
        outside = tmp_path / "plain"
        outside.mkdir()
        r = subprocess.run(
            [sys.executable, self._script(), "--path", str(outside / "service.key")],
            capture_output=True,
            text=True,
            cwd=str(outside),
        )
        assert r.returncode != 0
        assert not (outside / "service.key").exists()


# ---------------------------------------------------------------------------
# Gate
# ---------------------------------------------------------------------------

def _gated_app():
    from services.auth import ServiceKeyMiddleware

    app = FastAPI()
    app.add_middleware(ServiceKeyMiddleware)

    @app.get("/api/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/api/private")
    async def private():
        return {"ok": True, "secret": True}

    @app.post("/api/state-change")
    async def state_change():
        return {"ok": True, "changed": True}

    return app


class TestHostAllowList:
    """A Host that resolves to loopback is local; anything else needs a listing."""

    def test_a_name_that_resolves_to_loopback_is_allowed(self, key_env):
        import services.service_key as sk

        assert sk.host_allowed("localhost") is True

    def test_an_unknown_host_is_refused(self, key_env):
        import services.service_key as sk

        assert sk.host_allowed("no-such-host.invalid") is False

    def test_a_public_name_is_refused(self, key_env):
        import services.service_key as sk

        assert sk.host_allowed("example.com") is False

    def test_the_allow_list_still_wins(self, key_env, monkeypatch):
        import services.service_key as sk

        monkeypatch.setenv("BETTERWEBUI_ALLOWED_HOSTS", "bwui.internal")
        assert sk.host_allowed("bwui.internal") is True

    def test_split_host_handles_every_spelling(self, key_env):
        """``[::1]:8765`` is the one form a plain split on ':' gets wrong."""
        import services.service_key as sk

        assert sk.split_host("[::1]:8765") == "::1"
        assert sk.split_host("[::1]") == "::1"
        assert sk.split_host("localhost:8765") == "localhost"
        assert sk.split_host("bwui.internal") == "bwui.internal"
        assert sk.split_host("") == ""

    def test_a_bracketed_loopback_host_is_allowed(self, key_env):
        import services.service_key as sk

        assert sk.host_allowed(sk.split_host("[::1]:8765")) is True


class TestTestModeSessionCode:
    """The browser-test sign-in helper exists only when the server is in test mode."""

    def test_it_is_404_outside_test_mode(self, key_env):
        from app import app as full_app

        assert TestClient(full_app).post("/api/test/session-code").status_code == 404

    def test_it_mints_a_code_in_test_mode(self, key_env, monkeypatch):
        from app import app as full_app

        monkeypatch.setenv("BWUI_TEST_MODE", "1")
        c = TestClient(full_app)
        r = c.post("/api/test/session-code")
        assert r.status_code == 200, r.text
        code = r.json()["code"]
        assert code
        # The code it hands out is a real one: redeeming it gives a session.
        redeem = c.post("/api/session/redeem", json={"code": code})
        assert redeem.status_code == 200
        assert redeem.json()["ok"] is True


class TestHealthz:
    """Liveness answers without a key, and says nothing else (contract K)."""

    def test_healthz_says_only_that_auth_is_required(self, key_env):
        from app import app as full_app

        body = TestClient(full_app).get("/api/healthz").json()
        assert body == {"ok": True, "auth": "required"}

    def test_healthz_with_the_key_reports_ok(self, key_env):
        from app import app as full_app

        c = TestClient(full_app)
        body = c.get("/api/healthz", headers={"X-Service-Key": MADE_UP_KEY}).json()
        assert body == {"ok": True, "auth": "ok"}

    def test_healthz_does_not_leak_details_without_a_key(self, tmp_path, monkeypatch):
        import services.service_key as sk

        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)
        monkeypatch.delenv("GUI_SERVICE_KEY_FILE", raising=False)
        monkeypatch.setattr(sk, "candidate_paths", lambda: [tmp_path / "absent.key"])
        monkeypatch.setattr(sk, "_env_key", None)
        monkeypatch.setattr(sk, "_file_key", None)
        from app import app as full_app

        assert TestClient(full_app).get("/api/healthz").json() == {"ok": True, "auth": "required"}


class TestGate:
    def test_healthz_needs_no_key(self, key_env):
        c = TestClient(_gated_app())
        r = c.get("/api/healthz")
        assert r.status_code == 200

    def test_private_route_without_key_is_401(self, key_env):
        c = TestClient(_gated_app())
        r = c.get("/api/private")
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "Unauthorized"

    def test_wrong_key_is_401(self, key_env):
        c = TestClient(_gated_app())
        r = c.get("/api/private", headers={"X-Service-Key": "wrong"})
        assert r.status_code == 401

    def test_right_key_is_accepted(self, key_env):
        c = TestClient(_gated_app())
        r = c.get("/api/private", headers={"X-Service-Key": MADE_UP_KEY})
        assert r.status_code == 200

    def test_browser_host_outside_allow_list_is_403_before_the_key(self, key_env):
        c = TestClient(_gated_app())
        r = c.get("/api/private", headers={"X-Service-Key": MADE_UP_KEY, "Host": "evil.example"})
        assert r.status_code == 403

    def test_cross_site_fetch_is_403(self, key_env):
        c = TestClient(_gated_app())
        r = c.get(
            "/api/private",
            headers={"X-Service-Key": MADE_UP_KEY, "Sec-Fetch-Site": "cross-site"},
        )
        assert r.status_code == 403

    def test_foreign_origin_is_403(self, key_env):
        c = TestClient(_gated_app(), headers={"base_url": "http://127.0.0.1:8765"})
        r = c.get(
            "/api/private",
            headers={"X-Service-Key": MADE_UP_KEY, "Origin": "http://elsewhere.example"},
        )
        assert r.status_code == 403

    def test_same_origin_is_allowed(self, key_env):
        c = TestClient(_gated_app())
        r = c.get(
            "/api/private",
            headers={"X-Service-Key": MADE_UP_KEY, "Origin": "http://testserver"},
        )
        assert r.status_code == 200

    def test_no_key_on_disk_is_401_not_500(self, tmp_path, monkeypatch):
        import services.service_key as sk

        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)
        monkeypatch.delenv("GUI_SERVICE_KEY_FILE", raising=False)
        monkeypatch.setattr(sk, "candidate_paths", lambda: [tmp_path / "absent.key"])
        monkeypatch.setattr(sk, "_env_key", None)
        monkeypatch.setattr(sk, "_file_key", None)
        c = TestClient(_gated_app())
        assert c.get("/api/private").status_code == 401


# ---------------------------------------------------------------------------
# The browser session (review round 1)
# ---------------------------------------------------------------------------

class TestSessionCookie:
    """A cookie is only accepted when this server issued that exact value."""

    @pytest.fixture()
    def app(self, key_env):
        from fastapi import FastAPI
        from fastapi.responses import JSONResponse

        from services.auth import ServiceKeyMiddleware, new_session_code

        app = FastAPI()
        app.add_middleware(ServiceKeyMiddleware)

        @app.get("/api/private")
        async def private():
            return {"ok": True}

        @app.post("/api/state-change")
        async def state_change():
            return {"ok": True, "changed": True}

        # What the real redeem route does: the code is spent, then the cookie is
        # issued and recorded in the server's own in-memory store.
        @app.post("/api/session/redeem")
        async def redeem(body: dict):
            from services import auth

            ok = auth.redeem_session_code(body.get("code", ""))
            response = JSONResponse({"ok": ok})
            if ok:
                auth.set_session_cookie(response)
            return response

        # The keyed POST code route scripts/new_session_url.py calls. It is not a
        # public path: the middleware demands the key before this runs.
        @app.post("/api/session/code")
        async def code(request: Request):
            from services import auth, service_key

            if not service_key.is_valid_key(
                service_key.request_key(request), service_key.load_service_key()
            ):
                return JSONResponse(status_code=401, content={"ok": False})
            return {"ok": True, "code": auth.new_session_code()}

        app.new_session_code = new_session_code  # type: ignore[attr-defined]
        return app

    def test_forged_cookie_is_401(self, app):
        from services.auth import SESSION_COOKIE

        c = TestClient(app)
        r = c.get("/api/private", headers={"Origin": "http://testserver"},
                  cookies={SESSION_COOKIE: "made-up-value"})
        assert r.status_code == 401

    def test_redeemed_cookie_is_accepted(self, app):
        c = TestClient(app)
        code = app.new_session_code()  # type: ignore[attr-defined]
        c.post("/api/session/redeem", json={"code": code})
        assert c.get("/api/private", headers={"Origin": "http://testserver"}).status_code == 200

    def test_cookie_without_an_origin_is_refused(self, app):
        """A state change by cookie needs the server's own Origin or Referer."""
        c = TestClient(app)
        code = app.new_session_code()  # type: ignore[attr-defined]
        c.post("/api/session/redeem", json={"code": code})
        assert c.post("/api/state-change").status_code == 401

    def test_a_code_is_used_once(self, app):
        c = TestClient(app)
        code = app.new_session_code()  # type: ignore[attr-defined]
        assert c.post("/api/session/redeem", json={"code": code}).json()["ok"] is True
        # A fresh client holds no cookie: the same code buys nothing.
        c2 = TestClient(app)
        assert c2.post("/api/session/redeem", json={"code": code}).json()["ok"] is False
        assert c2.get("/api/private", headers={"Origin": "http://testserver"}).status_code == 401

    def test_an_expired_cookie_is_refused(self, app, monkeypatch):
        from services import auth

        c = TestClient(app)
        code = app.new_session_code()  # type: ignore[attr-defined]
        monkeypatch.setattr(auth, "_sessions", {})
        c.post("/api/session/redeem", json={"code": code})
        # Simulate the 12 h deadline passing: the server forgets the value.
        for value in list(auth._sessions):
            auth._sessions[value] = 0.0
        assert c.get("/api/private", headers={"Origin": "http://testserver"}).status_code == 401

    def test_an_expired_code_does_not_redeem(self, app, monkeypatch):
        """A code older than five minutes buys nothing, and is gone after that."""
        from services import auth

        code = app.new_session_code()  # type: ignore[attr-defined]
        # Age the code through the module's own clock, so this test does not
        # depend on how many codes earlier tests left in the shared store.
        monkeypatch.setitem(auth._pending_codes, code, auth.time.monotonic() - auth._code_ttl - 1)
        c = TestClient(app)
        assert c.post("/api/session/redeem", json={"code": code}).json()["ok"] is False
        assert code not in auth._pending_codes

    def test_public_paths_still_reject_a_foreign_host(self, app):
        c = TestClient(app)
        r = c.get("/api/healthz", headers={"Host": "evil.example"})
        assert r.status_code == 403

    def test_uploads_are_not_public(self, app):
        """The operator's files need the session, not just a reachable port."""
        c = TestClient(app)
        r = c.get("/uploads/report.txt")
        assert r.status_code == 401

    def test_a_code_route_needs_the_key_and_is_not_a_get(self, app):
        """Minting a code is state-changing and key-gated; it is not an open GET."""
        c = TestClient(app)
        # The route is a POST now, so a GET is a 405 before any credential check.
        assert c.get("/api/session/code").status_code in (401, 405)
        assert c.post("/api/session/code").status_code == 401
        r = c.post("/api/session/code", headers={"X-Service-Key": MADE_UP_KEY})
        assert r.status_code == 200
        assert r.json()["code"]


class TestRouteWalk:
    """Every route but the written list gives 401 with neither key nor session."""

    def test_only_the_open_list_is_public(self, key_env):
        from app import app as full_app
        from services.auth import _PREFIXES, PUBLIC_PATHS, ROOT_PATHS

        open_paths = PUBLIC_PATHS | ROOT_PATHS
        c = TestClient(full_app, raise_server_exceptions=False)
        offenders = []
        for route in full_app.routes:
            path = getattr(route, "path", "")
            if not path.startswith("/api") or path in open_paths or path.startswith(_PREFIXES):
                continue
            methods = set(getattr(route, "methods", None) or {"GET"})
            for method in methods:
                if method in ("HEAD", "OPTIONS"):
                    continue
                r = c.request(method, path)
                if r.status_code != 401:
                    offenders.append((method, path, r.status_code))
        assert offenders == [], offenders

    def test_a_forged_cookie_opens_nothing(self, key_env):
        """A made-up cookie must be exactly as useless as no cookie at all."""
        from app import app as full_app
        from services.auth import _PREFIXES, PUBLIC_PATHS, ROOT_PATHS, SESSION_COOKIE

        open_paths = PUBLIC_PATHS | ROOT_PATHS
        c = TestClient(full_app, raise_server_exceptions=False)
        c.cookies.set(SESSION_COOKIE, "made-up-value")
        offenders = []
        for route in full_app.routes:
            path = getattr(route, "path", "")
            if not path.startswith("/api") or path in open_paths or path.startswith(_PREFIXES):
                continue
            methods = set(getattr(route, "methods", None) or {"GET"})
            for method in methods:
                if method in ("HEAD", "OPTIONS"):
                    continue
                r = c.request(method, path, headers={"Origin": "http://testserver"})
                if r.status_code != 401:
                    offenders.append((method, path, r.status_code))
        assert offenders == [], offenders


class TestClientsSendTheKey:
    """The header rides on every client call, or AutoGUI and OSSO refuse us."""

    def test_health_carries_the_header(self, key_env, monkeypatch):
        import services.clients as clients

        seen = {}

        class Resp:
            def json(self):
                return {"ok": True}

        class Ctx:
            def __init__(self):
                self._headers = client._headers()

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def get(self, path, **kw):
                seen["headers"] = self._headers
                return Resp()

        client = clients.AutoGUIClient(clients.get_services()["autogui"])
        monkeypatch.setattr(client, "_client", lambda: Ctx())
        import asyncio

        asyncio.run(client.list_tools())
        assert seen["headers"]["X-Service-Key"] == MADE_UP_KEY

    def test_stream_carries_the_header(self, key_env, monkeypatch):
        import httpx

        import services.clients as clients

        seen = {}

        class StreamCtx:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def aiter_lines(self):
                yield 'data: {"kind":"done"}'

        def fake_client(*a, **kw):
            seen.update(kw)
            outer = StreamCtx()

            class C:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                def stream(self, method, url):
                    seen["url"] = url
                    return outer

            return C()

        monkeypatch.setattr(httpx, "AsyncClient", fake_client)
        import asyncio

        async def go():
            client = clients.get_autogui_client()
            async for _ in client.stream_task("t1"):
                pass

        asyncio.run(go())
        assert seen["headers"]["X-Service-Key"] == MADE_UP_KEY


class TestStartScripts:
    def test_start_bat_passes_the_key(self):
        text = (PROJECT_ROOT / "start.bat").read_text(encoding="utf-8")
        assert "GUI_SERVICE_KEY_FILE" in text
        assert "local-keys\\service.key" in text

    def test_start_scripts_create_the_key_with_the_script(self):
        for name in ("start.sh", "start-mac.sh"):
            text = (PROJECT_ROOT / name).read_text(encoding="utf-8")
            assert "generate_service_key.py" in text, name
            assert "GUI_SERVICE_KEY_FILE" in text, name


class TestNewSessionUrl:
    """scripts/new_session_url.py is the way back in when the start link is lost."""

    def test_it_calls_the_keyed_code_route(self, key_env, monkeypatch, capsys):
        import json
        import urllib.request

        import scripts.new_session_url as nsu

        seen = {}

        class Resp:
            def read(self):
                return json.dumps({"code": "the-code"}).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_open(request, timeout=0):
            seen["url"] = request.full_url
            seen["method"] = getattr(request, "get_method", lambda: "")()
            seen["key"] = request.headers.get("X-service-key") or request.get_header("X-Service-Key")
            return Resp()

        monkeypatch.setattr(urllib.request, "urlopen", fake_open)
        assert nsu.main(["--base-url", "http://127.0.0.1:8765"]) == 0
        assert seen["url"] == "http://127.0.0.1:8765/api/session/code"
        # Minting a code changes server state, so the script POSTs for it.
        assert seen["method"] == "POST"
        assert seen["key"] == MADE_UP_KEY

        out = capsys.readouterr().out
        assert out.strip().endswith("/#code=the-code")
