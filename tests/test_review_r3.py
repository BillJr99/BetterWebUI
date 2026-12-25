"""Round-3 review points that need a red test.

HIGH 1: `_await_with_live_steps` read each line as `data: ...`, but
`AutoGUIClient.stream_task` already yields `json.loads(line[6:])`. Nothing ever
reached the pane, so no step, no approval and no done. This drives the REAL
`stream_task` against an in-process HTTP server that serves raw SSE lines, which
is the shape the sibling actually sends.

MEDIUM 5: only AutoGUI and OSScreenObserver implement the gate; CLK must be
called with no service key at all.
"""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from services.clients import AutoGUIClient, CLKClient, ServiceEndpoint

# ---------------------------------------------------------------------------
# HIGH 1: the real stream_task against a mock HTTP server
# ---------------------------------------------------------------------------


class _SSEHandler(BaseHTTPRequestHandler):
    """Serves one raw SSE stream, exactly as the sibling's /task/{id}/stream does."""

    FRAMES = (
        b'data: {"seq":0,"kind":"step_start","content":"open the window"}\n\n',
        b'data: {"seq":1,"kind":"tool_call","content":"click(x=12)"}\n\n',
        b'data: {"seq":2,"kind":"approval_request","content":"Waiting.","data":{"approval_id":"a-1","tool_name":"shell_run","args":{"command":"ls"}}}\n\n',
        b'data: {"seq":3,"kind":"done","content":"Agent stopped.","data":{"finish_reason":"denied"}}\n\n',
    )

    def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler API
        if not self.path.endswith("/api/task/t-1/stream"):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for frame in self.FRAMES:
            self.wfile.write(frame)
        self.wfile.flush()

    def log_message(self, *args):  # silence
        pass


@pytest.fixture()
def sse_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SSEHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


@pytest.mark.asyncio
async def test_the_real_stream_task_fills_step_and_approval(sse_server):
    """The pane is fed by the client's own generator output, whatever it looks like."""
    from services import session
    from services.routes import _await_with_live_steps

    endpoint = ServiceEndpoint(name="CognitiveLoopKernel", base_url=sse_server, health_path="/health", timeout=5)
    client = AutoGUIClient(endpoint)
    result = await _await_with_live_steps(client, "t-1")

    entry = session.live_tasks.get("t-1")
    # A step reached the pane: this failed before, when the loop skipped every line.
    assert entry["step"], entry
    assert entry["status"] == "waiting_approval"
    assert entry["approval"]["approval_id"] == "a-1"
    assert entry["approval"]["tool_name"] == "shell_run"
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_a_stale_sse_framed_line_still_records(sse_server):
    """A sibling that frames its own output is still understood."""
    from services import session
    from services.routes import _await_with_live_steps

    async def framed(task_id):
        yield 'data: {"kind":"text","content":"framed line"}'
        yield '{"kind":"done","finished":true}'

    endpoint = ServiceEndpoint(name="CognitiveLoopKernel", base_url=sse_server, health_path="/health", timeout=5)
    client = AutoGUIClient(endpoint)
    client.stream_task = framed  # type: ignore[assignment]
    await _await_with_live_steps(client, "t-2")
    assert session.live_tasks.get("t-2")["step"] == "framed line"


# ---------------------------------------------------------------------------
# MEDIUM 5: the service key reaches only the siblings that implement the gate
# ---------------------------------------------------------------------------


def _with_key(monkeypatch):
    from services import service_key as sk

    monkeypatch.setenv("GUI_SERVICE_KEY", "the-key")
    monkeypatch.setattr(sk, "_env_key", None)
    monkeypatch.setattr(sk, "_file_key", None)


def test_clk_gets_no_service_key(monkeypatch):
    """CLK has no gate of its own, so this server's key must not be sent to it."""

    _with_key(monkeypatch)
    endpoint = ServiceEndpoint(name="CognitiveLoopKernel", base_url="http://127.0.0.1:9999", health_path="/health", timeout=1)
    assert CLKClient(endpoint)._headers() == {}


def test_autogui_and_osso_get_the_service_key(monkeypatch):
    from services.clients import AutoGUIClient, OSSOClient

    _with_key(monkeypatch)
    for cls in (AutoGUIClient, OSSOClient):
        endpoint = ServiceEndpoint(name="svc", base_url="http://127.0.0.1:9999", health_path="/health", timeout=1)
        assert cls(endpoint)._headers().get("X-Service-Key") == "the-key"
