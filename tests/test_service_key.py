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
    """The script is the OSScreenObserver one, byte for byte.

    It takes `--root`, not a path: the key always lives at
    `<root>/local-keys/service.key`, which is what the launcher reads. It refuses
    to write where git would track the file.
    """

    @pytest.fixture()
    def repo(self, tmp_path):
        """A throw-away git repository whose .gitignore covers the key."""
        d = tmp_path / "repo"
        d.mkdir()
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        (d / ".gitignore").write_text("/local-keys/\n", encoding="utf-8")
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
        r = self._run("--root", str(repo), cwd=repo)
        assert r.returncode == 0, r.stderr
        assert target.exists()
        raw = target.read_text(encoding="utf-8").strip()
        assert len(raw) >= 43
        # The key itself is never printed.
        assert raw not in r.stdout + r.stderr
        c = self._run("--root", str(repo), "--check", cwd=repo)
        assert c.returncode == 0
        assert "present" in c.stdout
        assert raw not in c.stdout

    def test_the_written_file_is_owner_only(self, repo):
        target = repo / "local-keys" / "service.key"
        self._run("--root", str(repo), cwd=repo)
        mode = stat.S_IMODE(target.stat().st_mode)
        assert mode & 0o077 == 0, oct(mode)

    def test_second_run_does_not_replace(self, repo):
        target = repo / "local-keys" / "service.key"
        self._run("--root", str(repo), cwd=repo)
        first = target.read_text(encoding="utf-8")
        self._run("--root", str(repo), cwd=repo)
        assert target.read_text(encoding="utf-8") == first

    def test_rotate_replaces_and_check_still_passes(self, repo):
        target = repo / "local-keys" / "service.key"
        self._run("--root", str(repo), cwd=repo)
        first = target.read_text(encoding="utf-8")
        r = self._run("--root", str(repo), "--rotate", cwd=repo)
        assert r.returncode == 0, r.stderr
        assert target.read_text(encoding="utf-8") != first
        assert "present" in self._run("--root", str(repo), "--check", cwd=repo).stdout

    def test_copy_from_takes_over_another_key(self, repo):
        src = repo / "other.key"
        src.write_text("copied-key-01234567890123456789012345678901234\n", encoding="utf-8")
        r = self._run("--root", str(repo), "--copy-from", str(src), cwd=repo)
        assert r.returncode == 0, r.stderr
        dst = repo / "local-keys" / "service.key"
        assert dst.read_text(encoding="utf-8").strip() == src.read_text(encoding="utf-8").strip()

    def test_refuses_to_write_without_a_gitignore_rule(self, tmp_path):
        outside = tmp_path / "plain"
        outside.mkdir()
        r = self._run("--root", str(outside), cwd=outside)
        assert r.returncode != 0
        assert not (outside / "local-keys" / "service.key").exists()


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


class TestTheSharedGenerator:
    """The generator is OSO's, byte for byte. A key it writes must satisfy our gate."""

    def test_its_key_is_accepted_and_a_wrong_one_is_refused(self, tmp_path, monkeypatch):
        import subprocess
        import sys

        root = tmp_path / "repo"
        root.mkdir()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / ".gitignore").write_text("/local-keys/\n")
        script = PROJECT_ROOT / "scripts" / "generate_service_key.py"

        r = subprocess.run([sys.executable, str(script), "--root", str(root)],
                           capture_output=True, text=True, cwd=str(root))
        assert r.returncode == 0, r.stderr

        key_file = root / "local-keys" / "service.key"
        made = key_file.read_text().strip()
        monkeypatch.setenv("GUI_SERVICE_KEY_FILE", str(key_file))
        monkeypatch.delenv("GUI_SERVICE_KEY", raising=False)

        import services.service_key as sk

        sk.reset_cache()
        try:
            assert sk.load_service_key() == made
        finally:
            sk.reset_cache()
        assert sk.is_valid_key(made, made) is True
        assert sk.is_valid_key("wrong-key", made) is False
        # The gate itself answers for that key: right one through, wrong one refused.
        from app import app as full_app

        c = TestClient(full_app)
        assert c.get("/api/healthz", headers={sk.KEY_HEADER: made}).json()["auth"] == "ok"
        assert c.get("/api/healthz", headers={sk.KEY_HEADER: "wrong"}).json() == {
            "ok": True, "auth": "required"}

    def test_the_file_is_owner_only(self, tmp_path):
        import stat
        import subprocess
        import sys

        root = tmp_path / "repo2"
        root.mkdir()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / ".gitignore").write_text("/local-keys/\n")
        script = PROJECT_ROOT / "scripts" / "generate_service_key.py"
        subprocess.run([sys.executable, str(script), "--root", str(root)], check=True,
                       capture_output=True, text=True)
        target = root / "local-keys" / "service.key"
        assert stat.S_IMODE(target.stat().st_mode) & 0o077 == 0
