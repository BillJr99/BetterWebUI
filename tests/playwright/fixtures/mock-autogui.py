#!/usr/bin/env python3
"""A stand-in AutoGUI for the live-pane spec (contract V).

One fixed step script: a plan, a risky click waiting for a decision, a text
line, then done. It counts every call so a test can assert a control reached
AutoGUI exactly once, and it never touches a real desktop.

Port 8002, the address the live-pane spec's BetterWebUI is pointed at.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CALLS: dict[str, int] = {}
#: When true, the next control call answers AutoGUI's refusal envelope. A test
#: turns this on to prove the panel shows a refusal instead of success.
REFUSE: dict[str, bool] = {"next": False}


def _count(name: str) -> int:
    CALLS[name] = CALLS.get(name, 0) + 1
    return CALLS[name]


STEPS = [
    {"kind": "plan", "content": "Mock plan: click the window"},
    {
        "kind": "approval_request",
        "approval_id": "mock-approval-1",
        "tool_name": "click",
        "args": {"x": 12, "y": 34},
        "reason": "AutoGUI wants to click the screen.",
    },
    {"kind": "text", "content": "Automating..."},
    {"kind": "done", "finished": True},
]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the test output clean
        pass

    def _send(self, status: int, body: dict) -> None:
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if self.path == "/api/healthz":
            return self._send(200, {"ok": True, "service": "mock-autogui"})
        if self.path.startswith("/api/task/") and self.path.endswith("/stream"):
            _count("stream")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for step in STEPS:
                self.wfile.write(f"data: {json.dumps(step)}\n\n".encode("utf-8"))
                self.wfile.flush()
            return
        if self.path.startswith("/api/task/"):
            return self._send(200, {"ok": True, "task_id": "mock-task-live", "status": "done"})
        if self.path == "/api/tools":
            return self._send(200, {"tools": [{"name": "click"}]})
        if self.path == "/api/refuse-next":
            # A test arms a refusal: the next control call answers AutoGUI's
            # envelope with ok=false, so the panel must show it.
            REFUSE["next"] = True
            _count("refuse-next")
            return self._send(200, {"ok": True})
        if self.path == "/api/calls":
            return self._send(200, {"calls": dict(CALLS)})
        self._send(404, {"ok": False})

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        length = int(self.headers.get("Content-Length", 0) or 0)
        self.rfile.read(length)
        if self.path == "/api/task":
            _count("task")
            return self._send(200, {"ok": True, "task_id": "mock-task-live"})
        for action in ("pause", "resume", "stop", "redirect", "approve", "cancel"):
            if self.path.endswith(f"/{action}"):
                _count(action)
                if REFUSE["next"]:
                    REFUSE["next"] = False
                    return self._send(200, {
                        "ok": False,
                        "error": {"code": "refused", "message": f"{action} is not allowed right now"},
                    })
                return self._send(200, {"ok": True, "task_id": "mock-task-live", "status": action})
        self._send(404, {"ok": False})


if __name__ == "__main__":
    # All interfaces: in the docker stack BetterWebUI reaches this mock on
    # host.docker.internal:8002, not on the host's loopback.
    ThreadingHTTPServer(("0.0.0.0", 8002), Handler).serve_forever()
