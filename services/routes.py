"""
services/routes.py — FastAPI route handlers for CLK, AutoGUI, and OSScreenObserver.

Call register_routes(app) once during app startup (or at module import time)
to mount all /api/services/* endpoints onto the existing FastAPI app.
"""
from __future__ import annotations

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

from . import session
from . import state as svc_state
from .clients import AutoGUIClient, get_autogui_client, get_clk_client, get_osso_client
from .health import check_all_services
from .sse_proxy import proxy_sse

_VALID_SERVICE_NAMES = frozenset({"clk", "autogui", "osso"})

_SERVICE_LABELS = {"clk": "CognitiveLoopKernel", "autogui": "AutoGUI", "osso": "OSScreenObserver"}


def _require_enabled(name: str) -> None:
    """Raise 503 if the named service is currently disabled."""
    if not svc_state.is_enabled(name):
        raise HTTPException(status_code=503, detail=f"Service '{name}' is disabled")


def _unreachable(name: str, exc: Exception) -> HTTPException:
    label = _SERVICE_LABELS.get(name, name)
    return HTTPException(
        status_code=503,
        detail=f"{label} is enabled but could not be reached. Check that it is running. ({exc})",
    )


_LIVE_READERS: dict[str, object] = {}


def follow_task(task_id: str) -> None:
    """Start one background reader for a task that this process started.

    A task begun in the chat path returns before its stream does; without a
    reader nothing records its steps or its waiting approval, so the panel would
    show an empty box while AutoGUI refused the step. One reader per task id,
    and a new task replaces an old reader under the same id.
    """
    import asyncio

    task_id = str(task_id)
    existing = _LIVE_READERS.get(task_id)
    if existing is not None:
        # Already following it: a second reader would race on live_tasks.
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    client = get_autogui_client()
    task = loop.create_task(_await_with_live_steps(client, task_id))
    _LIVE_READERS[task_id] = task

    def _finish(done: object) -> None:
        # Drop only if this task still owns the slot, so a replacement survives.
        if _LIVE_READERS.get(task_id) is done:
            _LIVE_READERS.pop(task_id, None)

    task.add_done_callback(_finish)


async def _await_with_live_steps(client: AutoGUIClient, task_id: str) -> dict:
    """Wait for an AutoGUI task while recording its step and waiting approval.

    ``await_task`` consumes the step stream but keeps only a summary. The live
    panel reads ``session.live_tasks``, so a task that stops at a risky step
    would show nothing there and be denied by AutoGUI's own 10 minute timeout.
    This walks the same stream and writes what the panel shows.
    """
    import json as _json

    import httpx as _httpx

    session.live_tasks.set(task_id, status="running")
    events: list[dict] = []
    try:
        async for line in client.stream_task(task_id):
            # The generator yields the parsed JSON object (its own json.loads of
            # each `data:` line). Accept that first; also accept a raw SSE line,
            # in case another sibling frames its own output.
            if isinstance(line, (bytes, bytearray)):
                line = bytes(line).decode("utf-8", "replace")
            text = line.strip() if isinstance(line, str) else ""
            payload_text = None
            if text.startswith("data:"):
                payload_text = text.split(":", 1)[1].strip()
            elif text:
                payload_text = text
            if not payload_text:
                continue
            try:
                data = _json.loads(payload_text)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            events.append(data)
            kind = data.get("kind")
            # AutoGUI serializes every AgentEvent as
            # {seq, kind, content, data} (api.py), so the payload lives under
            # ``data``. The kinds the loop actually emits are the ones in
            # agent/events.py: plan, preflight, step_start, tool_call,
            # confirm_countdown, validation, tool_result, text, error, done and
            # the failure kinds. An approval is expected to be a frame of its
            # own; pause, resume and redirect land as paused/resumed/redirected.
            payload = data.get("data") if isinstance(data.get("data"), dict) else {}
            if kind == "approval_request":
                source = payload or data
                session.live_tasks.set(
                    task_id,
                    status="waiting_approval",
                    step="Waiting for your decision.",
                    approval={
                        "approval_id": source.get("approval_id"),
                        "tool_name": source.get("tool_name"),
                        "args": source.get("args") or {},
                        "reason": source.get("reason") or "",
                    },
                )
            elif kind in ("paused", "resumed", "redirected"):
                session.live_tasks.set(
                    task_id,
                    status="paused" if kind == "paused" else "running",
                    step=str(data.get("content") or kind)[:300],
                )
            elif kind in (
                # Every kind agent/events.py declares and agent/loop.py and
                # agent/dispatch.py actually emit (checked against AutoGUI at
                # its current head). `shell_stdout` is a tool's output line.
                "recovery_probe",
                "text_delta",
                "shell_stdout",
                "step_start",
                "step_done",
                "tool_call",
                "tool_result",
                "confirm_countdown",
                "validation",
                "preflight",
                "plan",
                "plan_critique",
                "plan_revised",
                "predicate",
                "step_failure",
                "step_escalate",
                "budget_exceeded",
                "failure_recording",
                "state_diff",
                "text",
                "notice",
            ):
                content = data.get("content")
                if content:
                    session.live_tasks.set(task_id, step=str(content)[:300])
            elif kind == "done":
                # The stream's done frame means AutoGUI reached an end. When it
                # is waiting on a person, that end is a refusal: the panel must
                # still show the step, so the entry is not marked finished.
                waiting = session.live_tasks.get(task_id).get("approval")
                if waiting:
                    session.live_tasks.set(task_id, status="waiting_approval", finished=False)
                else:
                    session.live_tasks.set(task_id, status="done", finished=True, approval=None)
    except (_httpx.ConnectError, _httpx.TimeoutException, _httpx.TransportError) as exc:
        session.live_tasks.set(task_id, status="error", step=f"AutoGUI stream failed: {exc}")

    text_outputs = [str(e["content"]) for e in events if e.get("kind") == "text" and e.get("content")]
    errors = [str(e["content"]) for e in events if e.get("kind") == "error" and e.get("content")]
    done = [e for e in events if e.get("kind") == "done"]
    finish_reason = (done[-1].get("data") or {}).get("finish_reason", "done") if done else "unknown"
    return {
        "ok": True,
        "task_id": task_id,
        "status": "error" if errors else finish_reason,
        "summary": "\n".join(text_outputs) if text_outputs else "Task completed.",
        "errors": errors or None,
    }


def register_routes(app: FastAPI) -> None:  # noqa: C901
    """Register all /api/services/* routes on the given FastAPI app instance."""

    # ── Health ────────────────────────────────────────────────

    @app.get("/api/services/health")
    async def services_health() -> dict:
        results = await check_all_services()
        all_ok = all(v["ok"] for v in results.values())
        return {"ok": all_ok, "services": results}

    # ── Enable / Disable ─────────────────────────────────────

    @app.get("/api/services/status")
    async def services_status() -> dict:
        """Return the enabled/disabled state for each service."""
        enabled_map = svc_state.get_all()
        return {"services": {name: {"enabled": enabled} for name, enabled in enabled_map.items()}}

    @app.post("/api/services/{name}/enable")
    async def enable_service(name: str) -> dict:
        if name not in _VALID_SERVICE_NAMES:
            raise HTTPException(status_code=404, detail=f"Unknown service: {name}")
        svc_state.set_enabled(name, True)
        return {"ok": True, "service": name, "enabled": True}

    @app.post("/api/services/{name}/disable")
    async def disable_service(name: str) -> dict:
        if name not in _VALID_SERVICE_NAMES:
            raise HTTPException(status_code=404, detail=f"Unknown service: {name}")
        svc_state.set_enabled(name, False)
        return {"ok": True, "service": name, "enabled": False}

    # ── CognitiveLoopKernel ──────────────────────────────────────

    @app.get("/api/services/clk/workflows")
    async def clk_list_workflows() -> dict:
        _require_enabled("clk")
        client = get_clk_client()
        try:
            return await client.list_workflows()
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("clk", e) from e

    @app.post("/api/services/clk/research")
    async def clk_start_research(body: dict) -> dict:
        _require_enabled("clk")
        client = get_clk_client()
        try:
            return await client.start_research(
                command=body.get("command", "run"),
                args=body.get("args", []),
                workspace_id=body.get("workspace_id"),
                workflow=body.get("workflow"),
            )
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("clk", e) from e

    @app.get("/api/services/clk/research/{task_id}")
    async def clk_get_task(task_id: str) -> dict:
        _require_enabled("clk")
        client = get_clk_client()
        try:
            return await client.get_task(task_id)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("clk", e) from e

    @app.get("/api/services/clk/research/{task_id}/stream")
    async def clk_stream_task(task_id: str, request: Request) -> StreamingResponse:
        _require_enabled("clk")
        client = get_clk_client()
        return StreamingResponse(
            proxy_sse(client.stream_task(task_id), request_id=getattr(request.state, "request_id", None)),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/services/clk/research/{task_id}/artifacts")
    async def clk_list_artifacts(task_id: str) -> dict:
        _require_enabled("clk")
        client = get_clk_client()
        try:
            return await client.list_artifacts(task_id)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("clk", e) from e

    @app.post("/api/services/clk/research/{task_id}/cancel")
    async def clk_cancel_task(task_id: str) -> dict:
        _require_enabled("clk")
        client = get_clk_client()
        try:
            return await client.cancel_task(task_id)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("clk", e) from e

    # ── AutoGUI ───────────────────────────────────────────────

    @app.post("/api/services/autogui/task")
    async def autogui_start_task(body: dict) -> dict:
        _require_enabled("autogui")
        client = get_autogui_client()
        try:
            result = await client.start_task(
                task=body["task"],
                model=None,  # always use AutoGUI's own configured model
                allow=body.get("allow"),
                dry_run=body.get("dry_run") or False,
            )
            if not result.get("ok"):
                return result
            task_id = result["task_id"]
            session.live_tasks.set(str(task_id), status="running", step=None, approval=None)
            return await _await_with_live_steps(client, str(task_id))
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("autogui", e) from e

    @app.get("/api/services/autogui/task/{task_id}")
    async def autogui_get_task(task_id: str) -> dict:
        _require_enabled("autogui")
        client = get_autogui_client()
        try:
            return await client.get_task(task_id)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("autogui", e) from e

    @app.get("/api/services/autogui/task/{task_id}/stream")
    async def autogui_stream_task(task_id: str, request: Request) -> StreamingResponse:
        _require_enabled("autogui")
        client = get_autogui_client()
        return StreamingResponse(
            proxy_sse(client.stream_task(task_id), request_id=getattr(request.state, "request_id", None)),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/api/services/autogui/task/{task_id}/cancel")
    async def autogui_cancel_task(task_id: str) -> dict:
        _require_enabled("autogui")
        client = get_autogui_client()
        try:
            return await client.cancel_task(task_id)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("autogui", e) from e

    @app.get("/api/services/autogui/tools")
    async def autogui_list_tools() -> dict:
        _require_enabled("autogui")
        client = get_autogui_client()
        try:
            return await client.list_tools()
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("autogui", e) from e

    # ── OSScreenObserver ───────────────────────────────────────

    @app.get("/api/services/osso/windows")
    async def osso_windows() -> dict:
        _require_enabled("osso")
        client = get_osso_client()
        try:
            return await client.windows()
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("osso", e) from e

    @app.get("/api/services/osso/description")
    async def osso_description(window_index: int | None = None, mode: str = "accessibility") -> dict:
        _require_enabled("osso")
        client = get_osso_client()
        try:
            result = await client.description(window_index, mode)
            if "mode" not in result:
                result["mode"] = mode
            return result
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("osso", e) from e

    @app.get("/api/services/osso/structure")
    async def osso_structure(window_index: int | None = None) -> dict:
        _require_enabled("osso")
        client = get_osso_client()
        try:
            return await client.structure(window_index)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("osso", e) from e

    @app.get("/api/services/osso/screenshot")
    async def osso_screenshot(window_index: int | None = None) -> dict:
        _require_enabled("osso")
        client = get_osso_client()
        try:
            return await client.screenshot(window_index)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("osso", e) from e

    @app.post("/api/services/osso/action")
    async def osso_action(body: dict) -> dict:
        _require_enabled("osso")
        client = get_osso_client()
        try:
            return await client.action(body)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("osso", e) from e

    @app.get("/api/services/osso/capabilities")
    async def osso_capabilities() -> dict:
        _require_enabled("osso")
        client = get_osso_client()
        try:
            return await client.capabilities()
        except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as e:
            raise _unreachable("osso", e) from e

    # ── LLM Tool Specs ──────────────────────────────────────────────

    @app.get("/api/services/tools")
    async def services_tool_specs() -> dict:
        """Return OpenAI function-calling tool specs for all integrated services."""
        return {
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "clk_research",
                        "description": "Start a CognitiveLoopKernel research task. Use for deep research, multi-step analysis, or tasks requiring a workflow.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "command": {"type": "string", "enum": ["run"], "description": "CLK command to execute"},
                                "args": {"type": "array", "items": {"type": "string"}, "description": "Additional CLI args for CLK"},
                                "workflow": {"type": "string", "description": "Workflow name to run (e.g. 'research', 'summarize')"},
                                "workspace_id": {"type": "string", "description": "Optional CLK workspace ID"},
                            },
                            "required": ["command"],
                        },
                    },
                },
                {
                    "type": "function",
                    "function": {
                        "name": "autogui_task",
                        "description": "Instruct AutoGUI to perform a desktop GUI automation task using a ReAct loop.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "task": {"type": "string", "description": "Natural-language description of the desktop task"},
                                "dry_run": {"type": "boolean", "description": "If true, plan the task but do not execute actions"},
                            },
                            "required": ["task"],
                        },
                    },
                },
                {
                    "type": "function",
                    "function": {
                        "name": "screen_windows",
                        "description": "List all currently open windows on the screen via OSScreenObserver.",
                        "parameters": {"type": "object", "properties": {}, "required": []},
                    },
                },
                {
                    "type": "function",
                    "function": {
                        "name": "screen_description",
                        "description": "Get a natural-language description of the screen or a specific window.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "window_index": {"type": "integer", "description": "Index of the window to describe (omit for frontmost)"},
                                "mode": {"type": "string", "enum": ["accessibility", "vision"], "description": "Description mode"},
                            },
                            "required": [],
                        },
                    },
                },
                {
                    "type": "function",
                    "function": {
                        "name": "screen_screenshot",
                        "description": "Capture a screenshot of the screen or a specific window.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "window_index": {"type": "integer", "description": "Window index to capture (omit for full screen)"},
                            },
                            "required": [],
                        },
                    },
                },
                {
                    "type": "function",
                    "function": {
                        "name": "screen_action",
                        "description": "Perform a screen action (click, type, key press) via OSScreenObserver.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "action": {"type": "string", "enum": ["click", "double_click", "right_click", "type", "key", "scroll"], "description": "Action type"},
                                "x": {"type": "number", "description": "Screen X coordinate (for click/scroll)"},
                                "y": {"type": "number", "description": "Screen Y coordinate (for click/scroll)"},
                                "text": {"type": "string", "description": "Text to type or key name to press"},
                            },
                            "required": ["action"],
                        },
                    },
                },
            ]
        }
