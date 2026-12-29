import json
import logging
from collections.abc import AsyncIterator

import httpx
from fastapi import HTTPException

from .registry import ServiceEndpoint, get_services
from .service_key import KEY_HEADER, ServiceKeyError, load_service_key

logger = logging.getLogger("betterwebui.services.clients")


def service_headers() -> dict[str, str]:
    """The one place the service key is attached to an outbound call.

    A client that forgot it would be refused by the sibling's gate, and a second
    copy of the header would drift.
    """
    return {KEY_HEADER: load_service_key()}


class ServiceClient:
    #: Which siblings accept this server's own service key. AutoGUI and
    #: OSScreenObserver implement the gate; CognitiveLoopKernel does not, so its
    #: requests must go out with no credential at all rather than leak ours to it.
    SENDS_SERVICE_KEY = False

    def __init__(self, endpoint: ServiceEndpoint):
        self._ep = endpoint

    def _headers(self) -> dict[str, str]:
        if not self.SENDS_SERVICE_KEY:
            return {}
        try:
            return service_headers()
        except ServiceKeyError:
            # No key on disk. The call still goes out so the sibling answers 401
            # and the caller's error handling sees a normal failure; raising
            # here would hide which service was being called.
            logger.warning("No service key; calling %s without %s", self._ep.base_url, KEY_HEADER)
            return {}

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._ep.base_url, timeout=self._ep.timeout, headers=self._headers()
        )

    def _stream_client(self, timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._ep.base_url,
            timeout=httpx.Timeout(timeout, connect=10.0),
            headers=self._headers(),
        )

    async def health(self) -> dict:
        async with self._client() as c:
            r = await c.get(self._ep.health_path)
            return r.json()


class CLKClient(ServiceClient):
    async def list_workflows(self) -> dict:
        async with self._client() as c:
            r = await c.get("/api/workflows")
            return r.json()

    async def start_research(self, command: str, args: list, workspace_id: str | None = None, workflow: str | None = None) -> dict:
        body = {"command": command, "args": args, "workspace_id": workspace_id, "workflow": workflow}
        async with self._client() as c:
            r = await c.post("/api/research", json=body)
            return r.json()

    async def get_task(self, task_id: str) -> dict:
        async with self._client() as c:
            r = await c.get(f"/api/research/{task_id}")
            return r.json()

    async def stream_task(self, task_id: str) -> AsyncIterator[str]:
        """Async generator yielding raw SSE lines from CLK."""
        async with self._stream_client(self._ep.timeout) as c:
            async with c.stream("GET", f"/api/research/{task_id}/stream") as r:
                async for line in r.aiter_lines():
                    if line.startswith("data: "):
                        yield line[6:]

    async def list_artifacts(self, task_id: str) -> dict:
        async with self._client() as c:
            r = await c.get(f"/api/research/{task_id}/artifacts")
            return r.json()

    async def cancel_task(self, task_id: str) -> dict:
        async with self._client() as c:
            r = await c.post(f"/api/research/{task_id}/cancel")
            return r.json()


def _gui_json(response: httpx.Response) -> dict:
    if not 200 <= response.status_code < 300:
        status = 400 if response.status_code == 400 else 502
        raise HTTPException(status, f"GUI service returned HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError:
        raise HTTPException(502, "Invalid GUI service response") from None
    if not isinstance(payload, dict):
        raise HTTPException(502, "Invalid GUI service response")
    return payload


class AutoGUIClient(ServiceClient):
    SENDS_SERVICE_KEY = True

    async def list_tools(self) -> dict:
        async with self._client() as c:
            r = await c.get("/api/tools")
            return _gui_json(r)

    async def start_task(self, task: str, model: str | None = None, allow: dict | None = None, dry_run: bool = False) -> dict:
        body: dict = {"task": task, "dry_run": dry_run}
        if model:
            body["model"] = model
        if allow is not None:
            body["allow"] = allow
        async with self._client() as c:
            r = await c.post("/api/task", json=body)
            return _gui_json(r)

    async def get_task(self, task_id: str) -> dict:
        async with self._client() as c:
            r = await c.get(f"/api/task/{task_id}")
            return _gui_json(r)

    async def stream_task(self, task_id: str) -> AsyncIterator[str]:
        async with self._stream_client(self._ep.timeout) as c:
            async with c.stream("GET", f"/api/task/{task_id}/stream") as r:
                async for line in r.aiter_lines():
                    if line.startswith("data: "):
                        yield line[6:]

    async def await_task(self, task_id: str, timeout: float = 600.0) -> dict:
        """Stream task events until completion; return a result summary."""
        events: list[dict] = []
        try:
            async with self._stream_client(timeout) as c:
                async with c.stream("GET", f"/api/task/{task_id}/stream") as r:
                    async for line in r.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        try:
                            data = json.loads(line[6:])
                        except Exception:
                            continue
                        events.append(data)
                        if data.get("finished") or data.get("kind") == "done":
                            break
        except Exception as e:
            return {"ok": False, "task_id": task_id, "status": "error", "error": str(e)}

        text_outputs = [e["content"] for e in events if e.get("kind") == "text"]
        errors = [e["content"] for e in events if e.get("kind") == "error"]
        done_events = [e for e in events if e.get("kind") == "done"]
        finish_reason = (done_events[-1].get("data") or {}).get("finish_reason", "done") if done_events else "unknown"
        status = "error" if errors else finish_reason

        return {
            "ok": True,
            "task_id": task_id,
            "status": status,
            "summary": "\n".join(text_outputs) if text_outputs else "Task completed.",
            "errors": errors if errors else None,
        }

    async def cancel_task(self, task_id: str) -> dict:
        async with self._client() as c:
            r = await c.post(f"/api/task/{task_id}/cancel")
            return _gui_json(r)

    # Live-view controls (contract V). The browser calls BetterWebUI; these are
    # the server side of that proxy.
    async def _control(self, path: str, **body: object) -> dict:
        """POST one control call and keep the answer's status.

        AutoGUI answers its own envelope on a refusal but its pause, resume and
        stop success bodies do not repeat an ``ok`` key at all, so only an
        explicit ``ok: false`` or a non-2xx may be read as a refusal.
        """
        async with self._client() as c:
            r = await c.post(path, json=body or None)
        try:
            payload = r.json()
        except ValueError:
            payload = {"error": r.text[:300]}
        if not isinstance(payload, dict):
            payload = {"result": payload}
        return {"status_code": r.status_code, "result": payload}

    async def pause_task(self, task_id: str) -> dict:
        return await self._control(f"/api/task/{task_id}/pause")

    async def resume_task(self, task_id: str) -> dict:
        return await self._control(f"/api/task/{task_id}/resume")

    async def stop_task(self, task_id: str) -> dict:
        return await self._control(f"/api/task/{task_id}/stop")

    async def redirect_task(self, task_id: str, text: str) -> dict:
        return await self._control(f"/api/task/{task_id}/redirect", text=text)

    async def approve_step(self, task_id: str, approval_id: str, approved: bool) -> dict:
        return await self._control(
            f"/api/task/{task_id}/approve",
            approval_id=approval_id,
            approved=approved,
        )

    async def screen_shot(self, window_index: int | None = None) -> dict:
        """The current picture from OSScreenObserver, for the live panel.

        OSSO's ``GET /api/screenshot`` sends the bytes in ``data``; the older
        ``image_b64`` and ``data_b64`` names are read too, so either answer works.
        When OSO answers with its own ``error``, that text reaches the operator
        rather than a generic message.
        """
        try:
            shot = await get_osso_client().screenshot(window_index=window_index)
        except Exception as exc:
            return {"ok": False, "error": f"OSScreenObserver is not reachable. ({exc})"}
        if not isinstance(shot, dict):
            return {"ok": False, "error": "OSScreenObserver returned no image."}
        if shot.get("error"):
            return {"ok": False, "error": str(shot["error"])}
        for field in ("data", "image_b64", "data_b64"):
            if shot.get(field):
                return {"ok": True, "image_b64": shot[field], "format": shot.get("format", "png")}
        return {"ok": False, "error": "OSScreenObserver returned no image."}


class OSSOClient(ServiceClient):
    SENDS_SERVICE_KEY = True

    async def windows(self) -> dict:
        async with self._client() as c:
            r = await c.get("/api/windows")
            return _gui_json(r)

    async def description(self, window_index: int | None = None, mode: str = "accessibility") -> dict:
        params: dict[str, str | int] = {"mode": mode}
        if window_index is not None:
            params["window_index"] = window_index
        async with self._client() as c:
            r = await c.get("/api/description", params=params)
            return _gui_json(r)

    async def structure(self, window_index: int | None = None) -> dict:
        params = {}
        if window_index is not None:
            params["window_index"] = window_index
        async with self._client() as c:
            r = await c.get("/api/structure", params=params)
            return _gui_json(r)

    async def screenshot(self, window_index: int | None = None) -> dict:
        params = {}
        if window_index is not None:
            params["window_index"] = window_index
        async with self._client() as c:
            r = await c.get("/api/screenshot", params=params)
            return _gui_json(r)

    async def action(self, action_data: dict) -> dict:
        async with self._client() as c:
            r = await c.post("/api/action", json=action_data)
            return _gui_json(r)

    async def capabilities(self) -> dict:
        async with self._client() as c:
            r = await c.get("/api/capabilities")
            return _gui_json(r)


def get_clk_client() -> CLKClient:
    return CLKClient(get_services()["clk"])


def get_autogui_client() -> AutoGUIClient:
    return AutoGUIClient(get_services()["autogui"])


def get_osso_client() -> OSSOClient:
    return OSSOClient(get_services()["osso"])
