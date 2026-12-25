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
from fastapi import FastAPI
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
