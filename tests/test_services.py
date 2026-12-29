"""tests/test_services.py — Unit tests for the services/ module.

Mocks httpx calls using unittest.mock.patch so tests run fully offline.
"""
from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run(coro):
    """Run a coroutine synchronously."""
    return asyncio.run(coro)


def _mock_response(json_data: dict, status_code: int = 200):
    """Return a mock httpx.Response-like object."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    return resp


def _async_client_ctx(mock_response):
    """
    Return a context-manager mock whose async-with body gives back a client
    whose .get() / .post() return the supplied mock_response.
    """
    client_mock = AsyncMock()
    client_mock.get = AsyncMock(return_value=mock_response)
    client_mock.post = AsyncMock(return_value=mock_response)

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=client_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx, client_mock


# ===========================================================================
# Registry
# ===========================================================================

class TestRegistry:
    def test_get_services_returns_expected_keys(self):
        from services.registry import get_services
        svcs = get_services()
        assert set(svcs.keys()) == {"clk", "autogui", "osso"}

    def test_clk_endpoint_fields(self):
        from services.registry import get_services
        clk = get_services()["clk"]
        assert clk.name == "CognitiveLoopKernel"
        assert clk.health_path == "/api/healthz"
        assert clk.timeout == 300.0
        assert "localhost" in clk.base_url or "CLK_BASE_URL" in str(clk)

    def test_autogui_endpoint_fields(self):
        from services.registry import get_services
        ep = get_services()["autogui"]
        assert ep.name == "AutoGUI"
        assert ep.timeout == 300.0

    def test_osso_endpoint_fields(self):
        from services.registry import get_services
        ep = get_services()["osso"]
        assert ep.name == "OSScreenObserver"
        assert ep.timeout == 30.0

    def test_env_override_clk(self, monkeypatch):
        monkeypatch.setenv("CLK_BASE_URL", "http://my-clk:9999")
        import importlib

        import services.registry as reg
        importlib.reload(reg)
        svcs = reg.get_services()
        assert svcs["clk"].base_url == "http://my-clk:9999"

    def test_env_override_autogui(self, monkeypatch):
        monkeypatch.setenv("AUTOGUI_BASE_URL", "http://my-autogui:7777")
        import importlib

        import services.registry as reg
        importlib.reload(reg)
        assert reg.get_services()["autogui"].base_url == "http://my-autogui:7777"

    def test_env_override_osso(self, monkeypatch):
        monkeypatch.setenv("OSSO_BASE_URL", "http://my-osso:6666")
        import importlib

        import services.registry as reg
        importlib.reload(reg)
        assert reg.get_services()["osso"].base_url == "http://my-osso:6666"


# ===========================================================================
# ServiceClient (base)
# ===========================================================================

class TestServiceClientHealth:
    def test_health_returns_json(self):
        from services.clients import ServiceClient
        from services.registry import get_services

        ep = get_services()["clk"]
        client = ServiceClient(ep)

        mock_resp = _mock_response({"status": "ok"})
        ctx, _ = _async_client_ctx(mock_resp)

        with patch.object(client, "_client", return_value=ctx):
            result = run(client.health())

        assert result == {"status": "ok"}

    def test_health_calls_health_path(self):
        from services.clients import ServiceClient
        from services.registry import get_services

        ep = get_services()["clk"]
        client = ServiceClient(ep)

        mock_resp = _mock_response({"status": "ok"})
        ctx, inner = _async_client_ctx(mock_resp)

        with patch.object(client, "_client", return_value=ctx):
            run(client.health())

        inner.get.assert_awaited_once_with("/api/healthz")


# ===========================================================================
# CLKClient
# ===========================================================================

class TestCLKClient:
    def _make_client(self, mock_resp):
        from services.clients import get_clk_client
        client = get_clk_client()
        ctx, inner = _async_client_ctx(mock_resp)
        return client, ctx, inner

    def test_list_workflows_calls_correct_path(self):
        mock_resp = _mock_response({"workflows": ["research", "summarize"]})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.list_workflows())
        inner.get.assert_awaited_once_with("/api/workflows")
        assert result == {"workflows": ["research", "summarize"]}

    def test_start_research_posts_body(self):
        mock_resp = _mock_response({"task_id": "abc123"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.start_research("run", ["--query", "test"], workspace_id="ws1", workflow="research"))
        inner.post.assert_awaited_once_with("/api/research", json={
            "command": "run",
            "args": ["--query", "test"],
            "workspace_id": "ws1",
            "workflow": "research",
        })
        assert result["task_id"] == "abc123"

    def test_get_task_calls_correct_path(self):
        mock_resp = _mock_response({"status": "running"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.get_task("t-999"))
        inner.get.assert_awaited_once_with("/api/research/t-999")
        assert result == {"status": "running"}

    def test_list_artifacts_calls_correct_path(self):
        mock_resp = _mock_response({"artifacts": []})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.list_artifacts("t-999"))
        inner.get.assert_awaited_once_with("/api/research/t-999/artifacts")

    def test_cancel_task_calls_correct_path(self):
        mock_resp = _mock_response({"cancelled": True})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.cancel_task("t-999"))
        inner.post.assert_awaited_once_with("/api/research/t-999/cancel")
        assert result["cancelled"] is True


# ===========================================================================
# AutoGUIClient
# ===========================================================================

class TestAutoGUIClient:
    def _make_client(self, mock_resp):
        from services.clients import get_autogui_client
        client = get_autogui_client()
        ctx, inner = _async_client_ctx(mock_resp)
        return client, ctx, inner

    def test_list_tools_calls_correct_path(self):
        mock_resp = _mock_response({"tools": ["click", "type"]})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.list_tools())
        inner.get.assert_awaited_once_with("/api/tools")
        assert result == {"tools": ["click", "type"]}

    def test_start_task_posts_body(self):
        mock_resp = _mock_response({"task_id": "gui-1"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.start_task("Open Notepad", model="gpt-4", allow={"apps": ["notepad"]}, dry_run=False))
        inner.post.assert_awaited_once_with("/api/task", json={
            "task": "Open Notepad",
            "model": "gpt-4",
            "allow": {"apps": ["notepad"]},
            "dry_run": False,
        })
        assert result["task_id"] == "gui-1"

    def test_start_task_defaults(self):
        mock_resp = _mock_response({"task_id": "gui-2"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.start_task("Close window"))
        _, kwargs = inner.post.await_args
        body = kwargs["json"]
        assert "model" not in body
        assert "allow" not in body
        assert body["dry_run"] is False

    def test_get_task_calls_correct_path(self):
        mock_resp = _mock_response({"status": "done"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.get_task("gui-1"))
        inner.get.assert_awaited_once_with("/api/task/gui-1")
        assert result["status"] == "done"

    def test_cancel_task_calls_correct_path(self):
        mock_resp = _mock_response({"cancelled": True})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.cancel_task("gui-1"))
        inner.post.assert_awaited_once_with("/api/task/gui-1/cancel")


# ===========================================================================
# OSSOClient
# ===========================================================================

class TestOSSOClient:
    def _make_client(self, mock_resp):
        from services.clients import get_osso_client
        client = get_osso_client()
        ctx, inner = _async_client_ctx(mock_resp)
        return client, ctx, inner

    def test_windows_calls_correct_path(self):
        mock_resp = _mock_response({"windows": [{"index": 0, "title": "Desktop"}]})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.windows())
        inner.get.assert_awaited_once_with("/api/windows")
        assert result["windows"][0]["title"] == "Desktop"

    def test_description_default_params(self):
        mock_resp = _mock_response({"description": "A blank desktop"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.description())
        inner.get.assert_awaited_once_with("/api/description", params={"mode": "accessibility"})

    def test_description_with_window_index(self):
        mock_resp = _mock_response({"description": "Notepad"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.description(window_index=2, mode="vision"))
        inner.get.assert_awaited_once_with("/api/description", params={"mode": "vision", "window_index": 2})

    def test_structure_no_window(self):
        mock_resp = _mock_response({"elements": []})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.structure())
        inner.get.assert_awaited_once_with("/api/structure", params={})

    def test_structure_with_window(self):
        mock_resp = _mock_response({"elements": []})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.structure(window_index=1))
        inner.get.assert_awaited_once_with("/api/structure", params={"window_index": 1})

    def test_screenshot_no_window(self):
        mock_resp = _mock_response({"image": "base64data"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.screenshot())
        inner.get.assert_awaited_once_with("/api/screenshot", params={})
        assert result["image"] == "base64data"

    def test_screenshot_with_window(self):
        mock_resp = _mock_response({"image": "base64data"})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            run(client.screenshot(window_index=3))
        inner.get.assert_awaited_once_with("/api/screenshot", params={"window_index": 3})

    def test_action_posts_body(self):
        mock_resp = _mock_response({"ok": True})
        client, ctx, inner = self._make_client(mock_resp)
        action_data = {"action": "click", "x": 100, "y": 200}
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.action(action_data))
        inner.post.assert_awaited_once_with("/api/action", json=action_data)
        assert result["ok"] is True

    def test_capabilities_calls_correct_path(self):
        mock_resp = _mock_response({"capabilities": ["screenshot", "click"]})
        client, ctx, inner = self._make_client(mock_resp)
        with patch.object(client, "_client", return_value=ctx):
            result = run(client.capabilities())
        inner.get.assert_awaited_once_with("/api/capabilities")
        assert "screenshot" in result["capabilities"]


# ===========================================================================
# Health check logic
# ===========================================================================

class TestHealthCheck:
    def test_all_services_up(self):
        healthy_response = {"status": "ok"}

        async def fake_health(self):
            return healthy_response

        with patch("services.clients.ServiceClient.health", new=fake_health), \
             patch("services.state.is_enabled", return_value=True):
            from services.health import check_all_services
            results = run(check_all_services())

        assert results["clk"]["ok"] is True
        assert results["autogui"]["ok"] is True
        assert results["osso"]["ok"] is True
        assert results["clk"]["detail"] == healthy_response

    def test_one_service_down(self):
        call_count = {"n": 0}

        async def fake_health(self):
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise ConnectionRefusedError("connection refused")
            return {"status": "ok"}

        with patch("services.clients.ServiceClient.health", new=fake_health), \
             patch("services.state.is_enabled", return_value=True):
            import importlib

            import services.health as health_mod
            importlib.reload(health_mod)
            results = run(health_mod.check_all_services())

        statuses = [v["ok"] for v in results.values()]
        assert False in statuses

    def test_all_services_down(self):
        async def fake_health(self):
            raise ConnectionRefusedError("connection refused")

        with patch("services.clients.ServiceClient.health", new=fake_health), \
             patch("services.state.is_enabled", return_value=True):
            import importlib

            import services.health as health_mod
            importlib.reload(health_mod)
            results = run(health_mod.check_all_services())

        for name, val in results.items():
            assert val["ok"] is False, f"{name} should be down"
            assert "connection refused" in val["error"]

    def test_partial_service_down_error_message(self):
        """error field must contain the exception message when a service fails."""
        async def fake_health(self):
            raise RuntimeError("timeout talking to service")

        with patch("services.clients.ServiceClient.health", new=fake_health), \
             patch("services.state.is_enabled", return_value=True):
            import importlib

            import services.health as health_mod
            importlib.reload(health_mod)
            results = run(health_mod.check_all_services())

        for val in results.values():
            assert "timeout talking to service" in val["error"]


# ===========================================================================
# Route handlers (via FastAPI TestClient)
# ===========================================================================

class TestServicesRoutes:
    """
    Mount the services routes onto a minimal FastAPI app and exercise them
    with a synchronous TestClient, mocking out all real httpx calls.
    """

    @pytest.fixture()
    def app_client(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from services.routes import register_routes

        app = FastAPI()
        register_routes(app)
        return TestClient(app, raise_server_exceptions=True)

    @pytest.fixture()
    def agui_stream(self):
        """The AutoGUI step stream the route consumes, as raw SSE lines."""

        async def fake_stream(task_id):
            yield 'data: {"kind":"text","content":"Done."}'
            yield 'data: {"kind":"done","finished":true}'

        return fake_stream

    # -- Health route --

    def test_services_health_all_ok(self, app_client):
        healthy = {"clk": {"ok": True, "detail": {}}, "autogui": {"ok": True, "detail": {}}, "osso": {"ok": True, "detail": {}}}
        with patch("services.routes.check_all_services", new=AsyncMock(return_value=healthy)):
            r = app_client.get("/api/services/health")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert "clk" in data["services"]

    def test_services_health_one_down(self, app_client):
        mixed = {
            "clk": {"ok": False, "error": "refused"},
            "autogui": {"ok": True, "detail": {}},
            "osso": {"ok": True, "detail": {}},
        }
        with patch("services.routes.check_all_services", new=AsyncMock(return_value=mixed)):
            r = app_client.get("/api/services/health")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is False

    # -- CLK routes --

    def test_clk_list_workflows(self, app_client):
        workflows = {"workflows": ["research", "summarize"]}
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.list_workflows.return_value = workflows
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/clk/workflows")
        assert r.status_code == 200
        assert r.json() == workflows

    def test_clk_start_research(self, app_client):
        task_resp = {"task_id": "t-abc"}
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_research.return_value = task_resp
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/clk/research", json={
                "command": "run",
                "args": ["--query", "AI trends"],
                "workflow": "research",
            })
        assert r.status_code == 200
        assert r.json()["task_id"] == "t-abc"
        mock_client.start_research.assert_awaited_once_with(
            command="run",
            args=["--query", "AI trends"],
            workspace_id=None,
            workflow="research",
        )

    def test_clk_get_task(self, app_client):
        task_data = {"status": "running", "progress": 0.5}
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.get_task.return_value = task_data
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/clk/research/t-abc")
        assert r.status_code == 200
        assert r.json() == task_data

    def test_clk_list_artifacts(self, app_client):
        artifacts = {"artifacts": [{"name": "report.md"}]}
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.list_artifacts.return_value = artifacts
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/clk/research/t-abc/artifacts")
        assert r.status_code == 200
        assert r.json() == artifacts

    def test_clk_cancel_task(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.cancel_task.return_value = {"cancelled": True}
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/clk/research/t-abc/cancel")
        assert r.status_code == 200
        assert r.json()["cancelled"] is True

    # -- AutoGUI routes --

    def test_autogui_start_task(self, app_client, agui_stream):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-1"}
            mock_client.stream_task = agui_stream
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/autogui/task", json={"task": "Open Notepad"})
        assert r.status_code == 200
        assert r.json()["task_id"] == "gui-1"
        assert r.json()["status"] == "done"
        # The live pane follows the task the route started.
        from services import session
        assert session.live_tasks.get("gui-1")["finished"] is True

    def test_live_steps_record_a_waiting_approval(self, app_client):
        """The pane keeps showing a risky step instead of losing it to `done`."""
        from services import session

        async def stream(task_id):
            yield 'data: {"kind":"step_start","content":"→ (1) click the window"}'
            yield (
                'data: {"kind":"approval_request","approval_id":"a-1","tool_name":"click",'
                '"args":{"x":12},"reason":"It wants to click."}'
            )
            yield 'data: {"kind":"done","finished":true}'

        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-live"}
            mock_client.stream_task = stream
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/autogui/task", json={"task": "click"})
        assert r.status_code == 200
        entry = session.live_tasks.get("gui-live")
        assert entry["status"] == "waiting_approval", entry
        assert entry["finished"] is False
        assert entry["approval"]["approval_id"] == "a-1"
        assert entry["approval"]["tool_name"] == "click"
        assert entry["approval"]["reason"] == "It wants to click."

    def test_live_steps_keep_the_last_step_before_done(self, app_client):
        from services import session

        async def stream(task_id):
            yield 'data: {"kind":"step_start","content":"→ (1) open the window"}'
            yield 'data: {"kind":"tool_call","content":"→ click(x=12)"}'
            yield 'data: {"kind":"done","finished":true}'

        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-steps"}
            mock_client.stream_task = stream
            mock_factory.return_value = mock_client
            app_client.post("/api/services/autogui/task", json={"task": "open"})
        entry = session.live_tasks.get("gui-steps")
        assert entry["step"] == "→ click(x=12)"
        assert entry["finished"] is True

    def test_real_autogui_frames_fill_step_and_approval(self, app_client):
        """The shapes api.py actually serializes: {seq, kind, content, data}."""
        from services import session

        async def stream(task_id):
            # A confirm_countdown carries its tool name under data, not content.
            yield 'data: {"seq":0,"kind":"confirm_countdown","content":"Executing click in 5s…","data":{"tool_name":"click","call_id":"c1"}}'
            yield 'data: {"seq":1,"kind":"approval_request","content":"Waiting for approval.","data":{"approval_id":"a-9","tool_name":"shell_run","args":{"command":"rm -rf /"},"reason":"It wants a shell."}}'
            yield 'data: {"seq":2,"kind":"done","content":"Agent stopped.","data":{"finish_reason":"denied"}}'

        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-real"}
            mock_client.stream_task = stream
            mock_factory.return_value = mock_client
            app_client.post("/api/services/autogui/task", json={"task": "shell"})
        entry = session.live_tasks.get("gui-real")
        assert entry["status"] == "waiting_approval", entry
        assert entry["step"] == "Waiting for your decision."
        assert entry["approval"]["approval_id"] == "a-9"
        assert entry["approval"]["tool_name"] == "shell_run"
        assert entry["approval"]["args"]["command"] == "rm -rf /"
        assert entry["approval"]["reason"] == "It wants a shell."

    def test_pause_and_resume_frames_update_status(self, app_client):
        from services import session

        async def stream(task_id):
            yield 'data: {"seq":0,"kind":"paused","content":"Paused by the user."}'
            yield 'data: {"seq":1,"kind":"resumed","content":"Resumed."}'
            yield 'data: {"seq":2,"kind":"done","finished":true}'

        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-pause"}
            mock_client.stream_task = stream
            mock_factory.return_value = mock_client
            app_client.post("/api/services/autogui/task", json={"task": "pause"})
        # The last frame wins: resumed sets running, then done ends the task.
        entry = session.live_tasks.get("gui-pause")
        assert entry["status"] == "done"
        assert entry.get("paused", False) is False
        assert entry["finished"] is True

    def test_a_paused_frame_alone_pauses_the_panel(self, app_client):
        from services import session

        async def stream(task_id):
            yield 'data: {"seq":0,"kind":"tool_call","content":"→ click(x=12)"}'
            yield 'data: {"seq":1,"kind":"paused","content":"Paused by the user."}'

        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-paused"}
            mock_client.stream_task = stream
            mock_factory.return_value = mock_client
            app_client.post("/api/services/autogui/task", json={"task": "pause"})
        entry = session.live_tasks.get("gui-paused")
        assert entry["status"] == "paused"
        assert entry["step"] == "Paused by the user."

    def test_autogui_start_task_model_not_forwarded(self, app_client, agui_stream):
        """Regression: the route must always pass model=None to start_task.

        The caller's model value is intentionally dropped so AutoGUI uses
        its own configured model rather than BetterWebUI's chat model.
        """
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.return_value = {"ok": True, "task_id": "gui-reg"}
            mock_client.stream_task = agui_stream
            mock_factory.return_value = mock_client
            r = app_client.post(
                "/api/services/autogui/task",
                json={"task": "click OK", "model": "some-chat-model"},
            )
        assert r.status_code == 200
        _, kwargs = mock_client.start_task.await_args
        assert kwargs.get("model") is None, (
            "model must not be forwarded from the caller to AutoGUI"
        )

    def test_autogui_task_tool_spec_has_no_model_param(self, app_client):
        """Regression: autogui_task tool spec must not expose a 'model' parameter.

        The model forwarding was removed deliberately; this test catches
        accidental re-addition of 'model' to the tool's parameter schema.
        """
        r = app_client.get("/api/services/tools")
        assert r.status_code == 200
        tools = r.json()["tools"]
        autogui_specs = [t for t in tools if t["function"]["name"] == "autogui_task"]
        assert autogui_specs, "autogui_task must be present in /api/services/tools"
        params = autogui_specs[0]["function"].get("parameters", {})
        properties = params.get("properties", {})
        assert "model" not in properties, (
            "'model' must not appear in autogui_task parameters — "
            "AutoGUI uses its own configured model"
        )

    def test_autogui_get_task(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.get_task.return_value = {"status": "done"}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/autogui/task/gui-1")
        assert r.status_code == 200
        assert r.json()["status"] == "done"

    def test_autogui_cancel_task(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.cancel_task.return_value = {"cancelled": True}
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/autogui/task/gui-1/cancel")
        assert r.status_code == 200

    def test_autogui_list_tools(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.list_tools.return_value = {"tools": ["click", "type"]}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/autogui/tools")
        assert r.status_code == 200
        assert "tools" in r.json()

    # -- OSSO routes --

    @pytest.mark.parametrize("status", [400, 401, 500])
    @pytest.mark.parametrize("path", ["autogui/task", "osso/windows"])
    def test_gui_http_failure_is_sanitized(self, app_client, path, status, caplog):
        response = _mock_response({"error": "private upstream response"}, status)
        response.text = "private upstream response"
        ctx, _ = _async_client_ctx(response)
        caplog.set_level("INFO")
        with patch("services.state.is_enabled", return_value=True), patch(
            "services.clients.ServiceClient._client", return_value=ctx
        ):
            url = f"/api/services/{path}"
            if path == "autogui/task":
                result = app_client.post(url, json={"task": "private task text"})
            else:
                result = app_client.get(url)
        assert result.status_code == (400 if status == 400 else 502)
        assert result.json() == {"detail": f"GUI service returned HTTP {status}"}
        response.json.assert_not_called()
        assert "private upstream response" not in caplog.text
        assert "private task text" not in caplog.text

    @pytest.mark.parametrize("tool", [
        "autogui_task", "screen_windows", "screen_description", "screen_screenshot", "screen_action",
    ])
    def test_gui_tool_returns_safe_error(self, tool):
        from services.tools import execute_tool

        ctx, _ = _async_client_ctx(_mock_response({"error": "private"}, 401))
        with patch("services.state.is_enabled", return_value=True), patch(
            "services.clients.ServiceClient._client", return_value=ctx
        ):
            call = {"tool": tool, "args": {"task": "test", "action": "move"}}
            result = run(execute_tool(call, {}, AsyncMock(), mode="trusted"))
        assert result == {"error": "GUI service returned HTTP 401"}

    def test_non_json_gui_response(self, app_client):
        response = _mock_response({})
        response.json.side_effect = ValueError("private")
        ctx, _ = _async_client_ctx(response)
        with patch("services.state.is_enabled", return_value=True), patch(
            "services.clients.ServiceClient._client", return_value=ctx
        ):
            result = app_client.get("/api/services/osso/windows")
        assert result.status_code == 502
        assert result.json() == {"detail": "Invalid GUI service response"}

    def test_osso_windows(self, app_client):
        windows_data = {"windows": [{"index": 0, "title": "Desktop"}]}
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.windows.return_value = windows_data
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/windows")
        assert r.status_code == 200
        assert r.json() == windows_data

    def test_osso_description_default_mode(self, app_client):
        desc_data = {"description": "A desktop"}
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.description.return_value = desc_data
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/description")
        assert r.status_code == 200
        mock_client.description.assert_awaited_once_with(None, "accessibility")

    def test_osso_description_with_params(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.description.return_value = {"description": "Notepad"}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/description?window_index=1&mode=vision")
        assert r.status_code == 200
        mock_client.description.assert_awaited_once_with(1, "vision")

    def test_osso_structure(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.structure.return_value = {"elements": []}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/structure")
        assert r.status_code == 200

    def test_osso_screenshot(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.screenshot.return_value = {"image": "base64data"}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/screenshot")
        assert r.status_code == 200
        assert r.json()["image"] == "base64data"

    def test_osso_action(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.action.return_value = {"ok": True}
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/osso/action", json={"action": "click", "x": 10, "y": 20})
        assert r.status_code == 200
        assert r.json()["ok"] is True

    def test_osso_capabilities(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.capabilities.return_value = {"capabilities": ["screenshot"]}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/capabilities")
        assert r.status_code == 200

    # -- Tool specs route --

    def test_services_tools_returns_tool_specs(self, app_client):
        r = app_client.get("/api/services/tools")
        assert r.status_code == 200
        data = r.json()
        assert "tools" in data
        tool_names = [t["function"]["name"] for t in data["tools"]]
        assert "clk_research" in tool_names
        assert "autogui_task" in tool_names
        assert "screen_windows" in tool_names
        assert "screen_description" in tool_names
        assert "screen_screenshot" in tool_names
        assert "screen_action" in tool_names

    def test_services_tools_all_have_type_function(self, app_client):
        r = app_client.get("/api/services/tools")
        for tool in r.json()["tools"]:
            assert tool["type"] == "function"
            assert "function" in tool
            assert "name" in tool["function"]
            assert "description" in tool["function"]


# ===========================================================================
# Service enable / disable
# ===========================================================================

class TestServiceEnableDisable:
    """Test /api/services/{name}/enable and /api/services/{name}/disable."""

    @pytest.fixture()
    def app_client(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from services.routes import register_routes

        app = FastAPI()
        register_routes(app)
        return TestClient(app, raise_server_exceptions=True)

    def test_enable_returns_ok(self, app_client):
        with patch("services.state.set_enabled") as mock_set:
            r = app_client.post("/api/services/clk/enable")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["service"] == "clk"
        assert data["enabled"] is True
        mock_set.assert_called_once_with("clk", True)

    def test_disable_returns_ok(self, app_client):
        with patch("services.state.set_enabled") as mock_set:
            r = app_client.post("/api/services/clk/disable")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["service"] == "clk"
        assert data["enabled"] is False
        mock_set.assert_called_once_with("clk", False)

    def test_enable_unknown_service_returns_404(self, app_client):
        r = app_client.post("/api/services/nonexistent/enable")
        assert r.status_code == 404

    def test_disable_unknown_service_returns_404(self, app_client):
        r = app_client.post("/api/services/nonexistent/disable")
        assert r.status_code == 404

    def test_status_returns_all_services(self, app_client):
        fake_state = {"clk": True, "autogui": False, "osso": True}
        with patch("services.state.get_all", return_value=fake_state):
            r = app_client.get("/api/services/status")
        assert r.status_code == 200
        data = r.json()
        assert data["services"]["clk"]["enabled"] is True
        assert data["services"]["autogui"]["enabled"] is False
        assert data["services"]["osso"]["enabled"] is True

    def test_disabled_service_returns_503(self, app_client):
        with patch("services.state.is_enabled", return_value=False):
            r = app_client.get("/api/services/clk/workflows")
        assert r.status_code == 503

    def test_enabled_service_proxies_normally(self, app_client):
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.list_workflows.return_value = {"workflows": []}
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/clk/workflows")
        assert r.status_code == 200

    def test_disabled_autogui_returns_503(self, app_client):
        with patch("services.state.is_enabled", return_value=False):
            r = app_client.post("/api/services/autogui/task", json={"task": "click"})
        assert r.status_code == 503

    def test_disabled_osso_returns_503(self, app_client):
        with patch("services.state.is_enabled", return_value=False):
            r = app_client.get("/api/services/osso/windows")
        assert r.status_code == 503

    def test_all_valid_services_can_be_enabled(self, app_client):
        for name in ("clk", "autogui", "osso"):
            with patch("services.state.set_enabled"):
                r = app_client.post(f"/api/services/{name}/enable")
            assert r.status_code == 200, f"{name} enable failed"

    def test_all_valid_services_can_be_disabled(self, app_client):
        for name in ("clk", "autogui", "osso"):
            with patch("services.state.set_enabled"):
                r = app_client.post(f"/api/services/{name}/disable")
            assert r.status_code == 200, f"{name} disable failed"


# ===========================================================================
# State persistence
# ===========================================================================

class TestServiceState:
    """Test services/state.py directly using a temp file path."""

    def test_default_all_enabled(self, tmp_path, monkeypatch):
        import services.state as st
        monkeypatch.setattr(st, "_STATE_PATH", tmp_path / "services_state.json")
        assert st.is_enabled("clk") is True
        assert st.is_enabled("autogui") is True
        assert st.is_enabled("osso") is True

    def test_set_and_get_disabled(self, tmp_path, monkeypatch):
        import services.state as st
        monkeypatch.setattr(st, "_STATE_PATH", tmp_path / "services_state.json")
        st.set_enabled("clk", False)
        assert st.is_enabled("clk") is False
        assert st.is_enabled("autogui") is True

    def test_re_enable_after_disable(self, tmp_path, monkeypatch):
        import services.state as st
        monkeypatch.setattr(st, "_STATE_PATH", tmp_path / "services_state.json")
        st.set_enabled("autogui", False)
        st.set_enabled("autogui", True)
        assert st.is_enabled("autogui") is True

    def test_get_all_returns_all_keys(self, tmp_path, monkeypatch):
        import services.state as st
        monkeypatch.setattr(st, "_STATE_PATH", tmp_path / "services_state.json")
        result = st.get_all()
        assert set(result.keys()) == {"clk", "autogui", "osso"}

    def test_unknown_service_defaults_to_enabled(self, tmp_path, monkeypatch):
        import services.state as st
        monkeypatch.setattr(st, "_STATE_PATH", tmp_path / "services_state.json")
        assert st.is_enabled("unknown_service") is True

    def test_state_persists_across_calls(self, tmp_path, monkeypatch):
        import services.state as st
        monkeypatch.setattr(st, "_STATE_PATH", tmp_path / "services_state.json")
        st.set_enabled("osso", False)
        assert st.is_enabled("osso") is False

    def test_corrupted_state_file_falls_back_to_defaults(self, tmp_path, monkeypatch):
        import services.state as st
        state_path = tmp_path / "services_state.json"
        monkeypatch.setattr(st, "_STATE_PATH", state_path)
        state_path.write_text("not valid json", encoding="utf-8")
        assert st.is_enabled("clk") is True


# ===========================================================================
# Health with disabled services
# ===========================================================================

class TestHealthWithDisabledServices:
    """Health check must respect enabled/disabled state."""

    def test_disabled_service_shows_enabled_false_not_error(self):
        def fake_is_enabled(name):
            return name != "clk"

        healthy_response = {"status": "ok"}

        async def fake_health(self):
            return healthy_response

        with patch("services.state.is_enabled", side_effect=fake_is_enabled), \
             patch("services.clients.ServiceClient.health", new=fake_health):
            import importlib

            import services.health as hmod
            importlib.reload(hmod)
            results = run(hmod.check_all_services())

        assert results["clk"]["ok"] is True
        assert results["clk"]["enabled"] is False
        assert "error" not in results["clk"]
        assert results["autogui"]["enabled"] is True
        assert results["osso"]["enabled"] is True

    def test_all_disabled_health_still_ok(self):
        with patch("services.state.is_enabled", return_value=False):
            import importlib

            import services.health as hmod
            importlib.reload(hmod)
            results = run(hmod.check_all_services())

        for name, val in results.items():
            assert val["ok"] is True, f"{name} should report ok when disabled"
            assert val["enabled"] is False


class TestGracefulDegradation:
    """Enabled-but-unreachable services return 503 with a friendly message."""

    @pytest.fixture()
    def app_client(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from services.routes import register_routes

        app = FastAPI()
        register_routes(app)
        return TestClient(app, raise_server_exceptions=False)

    def test_clk_unreachable_returns_503(self, app_client):
        import httpx
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.list_workflows.side_effect = httpx.ConnectError("refused")
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/clk/workflows")
        assert r.status_code == 503
        assert "CognitiveLoopKernel" in r.json()["detail"]
        assert "could not be reached" in r.json()["detail"]

    def test_autogui_unreachable_returns_503(self, app_client):
        import httpx
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_autogui_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.start_task.side_effect = httpx.ConnectError("refused")
            mock_factory.return_value = mock_client
            r = app_client.post("/api/services/autogui/task", json={"task": "click OK"})
        assert r.status_code == 503
        assert "AutoGUI" in r.json()["detail"]
        assert "could not be reached" in r.json()["detail"]

    def test_osso_unreachable_returns_503(self, app_client):
        import httpx
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_osso_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.windows.side_effect = httpx.ConnectError("refused")
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/osso/windows")
        assert r.status_code == 503
        assert "OSScreenObserver" in r.json()["detail"]
        assert "could not be reached" in r.json()["detail"]

    def test_timeout_also_returns_503(self, app_client):
        import httpx
        with patch("services.state.is_enabled", return_value=True), \
             patch("services.routes.get_clk_client") as mock_factory:
            mock_client = AsyncMock()
            mock_client.get_task.side_effect = httpx.TimeoutException("timed out")
            mock_factory.return_value = mock_client
            r = app_client.get("/api/services/clk/research/task-123")
        assert r.status_code == 503
        assert "could not be reached" in r.json()["detail"]


# ===========================================================================
# SSE proxy — error events + keepalive
# ===========================================================================


class TestProxySSE:
    def _collect(self, gen):
        async def _run():
            return [chunk async for chunk in gen]
        return run(_run())

    def test_clean_stream_sequences_and_done_sentinel(self):
        from services.sse_proxy import proxy_sse

        async def upstream():
            yield '{"a": 1}'
            yield 'not-json'

        chunks = self._collect(proxy_sse(upstream()))
        assert json.loads(chunks[0][len("data: "):]) == {"a": 1, "_seq": 0}
        assert json.loads(chunks[1][len("data: "):]) == {"raw": "not-json", "_seq": 1}
        assert chunks[-1] == 'data: {"_done": true}\n\n'

    def test_upstream_failure_emits_error_event(self):
        from services.sse_proxy import proxy_sse

        async def upstream():
            yield '{"a": 1}'
            raise RuntimeError("kaboom")

        chunks = self._collect(proxy_sse(upstream(), request_id="rid-42"))
        # The good chunk still went through…
        assert json.loads(chunks[0][len("data: "):]) == {"a": 1, "_seq": 0}
        # …then an explicit error event, not a silent end.
        error_chunks = [c for c in chunks if c.startswith("event: error\ndata: ")]
        assert len(error_chunks) == 1
        payload = json.loads(error_chunks[0].split("\ndata: ", 1)[1])
        assert payload["error"]["code"] == "upstream_error"
        assert "kaboom" in payload["error"]["message"]
        assert payload["error"]["hint"]
        assert payload["error"]["request_id"] == "rid-42"
        # No _done sentinel after a failure.
        assert not any("_done" in c for c in chunks)

    def test_immediate_upstream_failure_emits_error_event(self):
        from services.sse_proxy import proxy_sse

        async def upstream():
            raise RuntimeError("dead on arrival")
            yield  # pragma: no cover — makes this an async generator

        chunks = self._collect(proxy_sse(upstream()))
        assert len(chunks) == 1
        assert chunks[0].startswith("event: error\ndata: ")
        payload = json.loads(chunks[0].split("\ndata: ", 1)[1])
        assert "dead on arrival" in payload["error"]["message"]

    def test_keepalive_comment_emitted_while_idle(self):
        from services.sse_proxy import proxy_sse

        async def slow_upstream():
            await asyncio.sleep(0.3)
            yield '{"x": 1}'

        chunks = self._collect(proxy_sse(slow_upstream(), keepalive_interval=0.05))
        keepalives = [c for c in chunks if c == ": keepalive\n\n"]
        assert keepalives  # at least one comment while the upstream was idle
        # Keepalives must not consume sequence numbers.
        assert json.loads(chunks[-2][len("data: "):]) == {"x": 1, "_seq": 0}
        assert chunks[-1] == 'data: {"_done": true}\n\n'


# ===========================================================================
# /api/chat SSE — structured error events
# ===========================================================================

class TestChatSSEErrors:
    def _configure(self, client):
        r = client.post("/api/config", json={
            "base_url": "http://localhost:3000",
            "api_key": "test-key",
            "default_model": "test-model",
        })
        assert r.status_code == 200

    @staticmethod
    def _parse_sse(text: str) -> list[tuple[str, dict]]:
        events = []
        for block in text.split("\n\n"):
            if not block.strip() or block.startswith(":"):
                continue
            name, data = "message", ""
            for line in block.split("\n"):
                if line.startswith("event:"):
                    name = line[len("event:"):].strip()
                elif line.startswith("data:"):
                    data += line[len("data:"):].strip()
            if data:
                events.append((name, json.loads(data)))
        return events

    def test_upstream_failure_mid_chat_emits_error_envelope(self, client):
        self._configure(client)
        with patch("app.chat_complete", AsyncMock(side_effect=RuntimeError("model exploded"))):
            r = client.post("/api/chat", json={
                "messages": [{"role": "user", "content": "hi"}],
                "mode": "trusted",
            })
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        events = self._parse_sse(r.text)
        errors = [d for (name, d) in events if name == "error"]
        assert len(errors) == 1
        err = errors[0]
        # Legacy field kept for older clients…
        assert "model exploded" in err["message"]
        # …plus the canonical envelope.
        assert err["error"]["code"] == "internal_error"
        assert "model exploded" in err["error"]["message"]
        assert err["error"]["request_id"] == r.headers["X-Request-ID"]

    def test_http_exception_mid_chat_maps_status_to_code(self, client):
        from fastapi import HTTPException
        self._configure(client)
        with patch("app.chat_complete", AsyncMock(side_effect=HTTPException(502, "upstream said no"))):
            r = client.post("/api/chat", json={
                "messages": [{"role": "user", "content": "hi"}],
                "mode": "trusted",
            })
        assert r.status_code == 200
        events = self._parse_sse(r.text)
        errors = [d for (name, d) in events if name == "error"]
        assert len(errors) == 1
        assert errors[0]["error"]["code"] == "upstream_error"
        assert errors[0]["message"] == "upstream said no"

    def test_keepalive_comments_while_chat_is_idle(self, client):
        self._configure(client)

        async def slow_complete(*args, **kwargs):
            await asyncio.sleep(0.3)
            return "ok", {}

        with patch("app._sse_keepalive_interval", 0.05), \
             patch("app.chat_complete", AsyncMock(side_effect=slow_complete)):
            r = client.post("/api/chat", json={
                "messages": [{"role": "user", "content": "hi"}],
                "mode": "trusted",
            })
        assert r.status_code == 200
        # Comment lines were emitted while the model was "thinking"…
        assert ": keepalive\n\n" in r.text
        # …and they didn't disturb the normal event flow.
        events = self._parse_sse(r.text)
        assert any(name == "done" for name, _ in events)


class TestLivePanelRoutes:
    """The panel proxy reports AutoGUI's answer, including a refusal (contract V)."""

    @pytest.fixture()
    def live_app(self):
        """The real app: live_view's router hangs off ALL_ROUTERS."""
        from fastapi.testclient import TestClient

        from app import app as full_app

        c = TestClient(full_app, raise_server_exceptions=True)
        # Sign in the way a browser does: mint with the key, then keep only the
        # cookie, which is what a tab holds.
        c.headers["X-Service-Key"] = "test-service-key-not-a-real-one"
        code = c.post("/api/session/code").json()["code"]
        c.post("/api/session/redeem", json={"code": code})
        c.headers.pop("X-Service-Key", None)
        c.headers["Origin"] = "http://testserver"
        return c

    def _patch_autogui(self, result):
        client = AsyncMock()
        for name in ("pause_task", "resume_task", "stop_task", "redirect_task", "approve_step"):
            getattr(client, name).return_value = result
        return patch("services.live_view.get_autogui_client", return_value=client)

    def test_a_success_without_an_ok_key_is_accepted(self, live_app):
        """AutoGUI's pause answer does not repeat `ok`, so its absence is success."""
        from services import session

        with self._patch_autogui({"status_code": 200, "result": {"task_id": "gui-1", "status": "paused"}}):
            r = live_app.post("/api/services/autogui/task/gui-1/pause", headers={"Origin": "http://testserver"})
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True
        assert session.live_tasks.get("gui-1")["status"] == "paused"

    def test_a_refusal_keeps_the_old_state(self, live_app):
        from services import session

        result = {"status_code": 200, "result": {"ok": False, "error": {"code": "refused", "message": "not now"}}}
        session.live_tasks.set("gui-2", status="running", paused=False)
        with self._patch_autogui(result):
            r = live_app.post("/api/services/autogui/task/gui-2/pause", headers={"Origin": "http://testserver"})
        assert r.status_code == 200
        assert r.json()["ok"] is False
        assert r.json()["error"] == "not now"
        # The panel must not claim a pause that did not happen.
        assert session.live_tasks.get("gui-2")["status"] == "running"

    def test_a_non_2xx_without_a_body_is_still_a_refusal(self, live_app):
        with self._patch_autogui({"status_code": 500, "result": {}}):
            r = live_app.post("/api/services/autogui/task/gui-3/stop", headers={"Origin": "http://testserver"})
        assert r.status_code == 200
        assert r.json()["ok"] is False
        assert "500" in r.json()["error"]


    def test_the_live_picture_reads_osso_s_own_field_name(self, live_app):
        """The picture must render from the answer OSSO really sends.

        OSO's `GET /api/screenshot` (web_inspector/views.py api_screenshot) answers
        `{"window", "format", "encoding", "data"}`, copied here field by field. The
        panel read only `image_b64`/`data_b64`, so a real screenshot came back as
        "no image" and the pane showed nothing.
        """
        from services import live_view, session

        # The route serves one picture per task per second; clear its per-task
        # memory so this test is not skipped by an earlier one.
        live_view._picture_at.clear()
        osso_answer = {
            "window": "Mock Window",
            "format": "png",
            "encoding": "base64",
            "data": "aGVsbG8=",
        }
        # Mock the OSSO client, which is where the field name is read; mocking
        # AutoGUI's screen_shot would skip the code under test.
        from services.clients import AutoGUIClient
        from services.registry import ServiceEndpoint

        osso = MagicMock()
        osso.screenshot = AsyncMock(return_value=osso_answer)
        # The route builds its own AutoGUI client, so its screen_shot (the code
        # under test) runs; only the OSSO sibling it calls is replaced.
        with patch("services.clients.get_osso_client", return_value=osso), \
             patch("services.live_view.get_autogui_client",
                   return_value=AutoGUIClient(ServiceEndpoint(name="autogui", base_url="http://127.0.0.1:9"))):
            session.live_tasks.set("gui-pic", status="running")
            r = live_app.get("/api/services/autogui/task/gui-pic/live/picture",
                             headers={"Origin": "http://testserver"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("ok") is True, f"body={body!r} text={r.text!r}"
        assert body["image_b64"] == "aGVsbG8="
        assert body.get("format") == "png"

    def test_the_live_picture_reports_osso_s_own_error_text(self, live_app):
        """When OSO answers with its own error, that text reaches the operator."""
        from services import live_view, session

        live_view._picture_at.clear()
        from services.clients import AutoGUIClient
        from services.registry import ServiceEndpoint

        osso = MagicMock()
        osso.screenshot = AsyncMock(return_value={"error": "Screenshot capture failed"})
        with patch("services.clients.get_osso_client", return_value=osso), \
             patch("services.live_view.get_autogui_client",
                   return_value=AutoGUIClient(ServiceEndpoint(name="autogui", base_url="http://127.0.0.1:9"))):
            session.live_tasks.set("gui-pic-err", status="running")
            r = live_app.get("/api/services/autogui/task/gui-pic-err/live/picture",
                             headers={"Origin": "http://testserver"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("ok") is False, body
        assert "Screenshot capture failed" in body["error"]
