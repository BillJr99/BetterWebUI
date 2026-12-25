"""Live panel routes for a running AutoGUI task (contract V).

The browser never talks to AutoGUI or OSScreenObserver directly: every call is
proxied here and carries the service key, so the key stays on the server. The
panel reads these endpoints on a timer, at most one picture a second.

Every route takes ``_require_local_caller`` first, like ``/api/approve``: the
panel can pause, stop and answer a risky step, so a remote client must not.
"""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from services import session
from services.clients import get_autogui_client
from services.service_key import host_allowed

router = APIRouter()

#: One picture a second at most; the panel polls on this cadence.
MIN_PICTURE_SECONDS = 1.0
_picture_at: dict[str, float] = {}


def _require_panel_caller(request: Request) -> None:
    """Local caller, and a loopback Host: the panel is the operator's browser."""
    session._require_local_caller(request)
    host = request.headers.get("host", "").split(":")[0]
    if not host_allowed(host):
        raise HTTPException(403, "This endpoint is limited to local callers.")


@router.get("/api/services/autogui/task/{task_id}/live")
async def live_state(task_id: str, request: Request) -> dict:
    """What the panel shows: status, current step, waiting approval, controls."""
    _require_panel_caller(request)
    state = session.live_tasks.get(task_id)
    return {
        "ok": True,
        "task_id": task_id,
        "status": state.get("status", "unknown"),
        "step": state.get("step"),
        "approval": state.get("approval"),
        "paused": state.get("paused", False),
        "finished": state.get("finished", False),
    }


@router.get("/api/services/autogui/task/{task_id}/live/picture")
async def live_picture(task_id: str, request: Request, window_index: int | None = None) -> dict:
    """The latest screen picture from OSScreenObserver, at most one a second."""
    _require_panel_caller(request)
    now = time.monotonic()
    last = _picture_at.get(task_id, 0.0)
    if now - last < MIN_PICTURE_SECONDS:
        return {"ok": True, "image_b64": None, "skipped": True}
    _picture_at[task_id] = now
    result = await get_autogui_client().screen_shot(window_index=window_index)
    return result


async def _proxy(name: str, **kwargs: object) -> dict:
    """Call one AutoGUI client method by name; the routes all look the same."""
    return await getattr(get_autogui_client(), name)(**kwargs)  # type: ignore[attr-defined]


@router.post("/api/services/autogui/task/{task_id}/pause")
async def pause_task(task_id: str, request: Request) -> dict:
    _require_panel_caller(request)
    try:
        result = await _proxy("pause_task", task_id=task_id)
    except Exception as exc:
        raise HTTPException(503, f"AutoGUI is enabled but could not be reached. ({exc})") from exc
    session.live_tasks.set(task_id, paused=True, status="paused")
    return {"ok": True, "result": result}


@router.post("/api/services/autogui/task/{task_id}/resume")
async def resume_task(task_id: str, request: Request) -> dict:
    _require_panel_caller(request)
    try:
        result = await _proxy("resume_task", task_id=task_id)
    except Exception as exc:
        raise HTTPException(503, f"AutoGUI is enabled but could not be reached. ({exc})") from exc
    session.live_tasks.set(task_id, paused=False, status="running")
    return {"ok": True, "result": result}


@router.post("/api/services/autogui/task/{task_id}/stop")
async def stop_task(task_id: str, request: Request) -> dict:
    _require_panel_caller(request)
    try:
        result = await _proxy("stop_task", task_id=task_id)
    except Exception as exc:
        raise HTTPException(503, f"AutoGUI is enabled but could not be reached. ({exc})") from exc
    session.live_tasks.set(task_id, finished=True, status="stopped", approval=None)
    return {"ok": True, "result": result}


@router.post("/api/services/autogui/task/{task_id}/redirect")
async def redirect_task(task_id: str, body: dict, request: Request) -> dict:
    text = (body or {}).get("text", "")
    if not isinstance(text, str) or not text.strip():
        raise HTTPException(422, "redirect needs non-empty 'text'.")
    _require_panel_caller(request)
    try:
        result = await _proxy("redirect_task", task_id=task_id, text=text)
    except Exception as exc:
        raise HTTPException(503, f"AutoGUI is enabled but could not be reached. ({exc})") from exc
    return {"ok": True, "result": result}


class ApproveStepIn(BaseModel):
    approval_id: str
    approved: bool


@router.post("/api/services/autogui/task/{task_id}/approve-step")
async def approve_step(task_id: str, a: ApproveStepIn, request: Request) -> dict:
    """Answer exactly one waiting approval step, once (contract A and V)."""
    _require_panel_caller(request)
    try:
        result = await _proxy(
            "approve_step",
            task_id=task_id,
            approval_id=a.approval_id,
            approved=a.approved,
        )
    except Exception as exc:
        raise HTTPException(503, f"AutoGUI is enabled but could not be reached. ({exc})") from exc
    if isinstance(result, dict) and result.get("error"):
        raise HTTPException(409, result["error"])
    session.live_tasks.set(task_id, approval=None, status="running", paused=False)
    return {"ok": True, "result": result}

