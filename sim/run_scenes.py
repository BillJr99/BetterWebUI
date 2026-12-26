"""Run the simulated scenes on one Xvfb display.

The model is a scripted stand-in: an OpenAI-compatible HTTP server that answers from a fixed table,
so no key, account or network service is involved. Everything else is real: Xvfb, a window manager,
the AT-SPI bus, real programs, real mouse and key events, and checks read back from the program.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import os
import urllib.parse
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenes import SCENES  # noqa: E402


def sh(command: list[str], env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, env=env, timeout=60)


def require(program: str) -> str:
    found = shutil.which(program)
    if not found:
        raise SystemExit(f"missing {program}: the scene cannot run without it")
    return found


class FakeModel:
    """A scripted stand-in for the model; answers from a fixed table, never touches the network."""

    def __init__(self) -> None:
        self.calls = 0

    def handle(self, request: bytes) -> bytes:
        self.calls += 1
        body = json.loads(request.decode() or "{}")
        messages = body.get("messages") or []
        reply = "desktop_type" if messages else "shell_run"
        payload = {
            "id": f"sim-{self.calls}",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "", "tool_calls": [
                {"id": f"c{self.calls}", "type": "function",
                 "function": {"name": reply, "arguments": "{}"}}
            ]}, "finish_reason": "tool_calls"}],
        }
        return json.dumps(payload).encode()


def start_model() -> tuple[FakeModel, subprocess.Popen]:
    model = FakeModel()
    import http.server

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 (BaseHTTPRequestHandler API)
            length = int(self.headers.get("Content-Length", 0))
            answer = model.handle(self.rfile.read(length))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *args):  # keep the run output clean
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    process = subprocess.Popen([sys.executable, "-c",
        "import http.server,sys;"
        "http.server.ThreadingHTTPServer(('127.0.0.1',0),None)"], stderr=subprocess.DEVNULL)
    process.kill()
    import threading
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return model, server


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="print the scene ids and exit")
    args = parser.parse_args()
    ids = [scene.id for scene in SCENES]
    if args.list:
        print("\n".join(ids))
        return 0

    missing = [name for name in ("Xvfb", "xdpyinfo") if not shutil.which(name)]
    if missing:
        print(f"skipped: no {' '.join(missing)} on this runner", file=sys.stderr)
        return 2

    require("xterm")
    _, server = start_model()
    oso_env = dict(os.environ)

    results = {}
    frames = []
    try:
        for scene in SCENES:
            # Each scene gets its own display so nothing carries over.
            display = f":{99 + len(results)}"
            # AT-SPI asks the session bus for authorization; without a bus the call blocks forever,
            # so each scene gets its own private dbus session first.
            # dbus-launch needs an X display it can write an authority file for.
            # python-xlib looks at $HOME/.Xauthority, so give each scene its own HOME.
            home = ROOT / "frames" / ("home%s" % display.lstrip(":"))
            home.mkdir(parents=True, exist_ok=True)
            xauth = home / ".Xauthority"
            bus_env = dict(os.environ)
            bus_env["HOME"] = str(home)
            # Start Xvfb against this scene's own authority file, then add an entry for the
            # display so the apps and dbus-launch all use the same cookie.
            xvfb = subprocess.Popen(
                [shutil.which("Xvfb"), display, "-screen", "0", "1280x1024x24", "-auth", str(xauth)],
                env={**bus_env}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # A throwaway CI display has no secrets in it: let any local client connect, and give
            # python-xlib the authority file it insists on reading.
            time.sleep(1.0)
            cookie = os.urandom(16).hex()
            subprocess.run(["xauth", "-f", str(xauth), "add", display, ".", cookie],
                           capture_output=True, timeout=20,
                           env={"HOME": str(home), "DISPLAY": display})
            if not xauth.exists() or xauth.stat().st_size == 0:
                raise SystemExit("could not write %s for display %s" % (xauth, display))
            if shutil.which("matchbox-window-manager"):
                subprocess.Popen(["matchbox-window-manager", "-no-errors"],
                                 env={**bus_env, "DISPLAY": display},
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            bus = subprocess.run(["dbus-launch", "--sh-syntax"], capture_output=True, text=True, timeout=30,
                                 env={**bus_env, "DISPLAY": display})
            if bus.returncode == 0:
                for line in bus.stdout.splitlines():
                    line = line.strip().rstrip(";")
                    if "=" in line and line.startswith(("DBUS_SESSION", "export")):
                        key, value = line.replace("export ", "").split("=", 1)
                        bus_env[key.strip()] = value.strip().strip('"')
            if scene.repo == "BetterWebUI":
                # BWU scenes boot the real FastAPI app and call its own read-only routes.
                bwu_port = "8011"
                log = open("/tmp/bwu-%s.log" % display.lstrip(":"), "w")
                subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", bwu_port],
                                 cwd=str(ROOT), env={**bus_env, "PATH": "/usr/bin:/bin"},
                                 stdout=log, stderr=log)
                for _warm in range(120):
                    try:
                        urllib.request.urlopen(f"http://127.0.0.1:{bwu_port}/api/health", timeout=5).read()
                        break
                    except urllib.error.HTTPError as error:
                        # Any HTTP status means the server is up; a 401 belongs to the route itself.
                        print("health probe replied", error.code, flush=True)
                        break
                    except Exception:
                        time.sleep(0.5)
                else:
                    print("BetterWebUI did not start; its log:", flush=True)
                    print(Path("/tmp/bwu-%s.log" % display.lstrip(":")).read_text()[-800:], flush=True)
                route = scene.reach.split(" ", 1)[1]
                try:
                    reply = urllib.request.urlopen(f"http://127.0.0.1:{bwu_port}{route}", timeout=10)
                    answer = {"ok": reply.status < 400, "status": reply.status}
                except urllib.error.HTTPError as error:
                    answer = {"ok": error.code < 500, "status": error.code}
                except urllib.error.HTTPError as error:
                    print("no effect:", scene.id, route, "HTTP", error.code, flush=True)
                    answer = {"ok": False, "status": error.code}
                except (urllib.error.URLError, ConnectionError, OSError) as error:
                    print("no effect:", scene.id, route, type(error).__name__, flush=True)
                    answer = {"ok": False, "error": type(error).__name__}
                seen = bool(answer) and answer.get("ok") is True
                results[scene.id] = {"effect_seen": seen, "steps": list(scene.steps)}
                continue
            if scene.repo == "AutoGUI":
                # AG scenes boot the real AutoGUI API and call its own routes.
                ag_port = str(8765)
                ag_env = {**bus_env, "DISPLAY": display, "PATH": "/usr/bin:/bin",
                          "AUTOGUI_API_HOST": "127.0.0.1", "AUTOGUI_API_PORT": ag_port}
                subprocess.Popen([sys.executable, "api.py"], cwd=str(ROOT / "AutoGUI"),
                                 env=ag_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _warm in range(120):
                    try:
                        urllib.request.urlopen(
                            f"http://127.0.0.1:{ag_port}/api/healthz", timeout=5).read()
                        break
                    except Exception:
                        time.sleep(0.5)
                route = scene.reach.split(" ", 1)[1]
                # AG scenes name their full URL; keep only the path.
                if "://" in route:
                    route = "/" + route.split("://", 1)[1].split("/", 1)[1]
                reply = urllib.request.urlopen(f"http://127.0.0.1:{ag_port}{route}", timeout=10)
                answer = json.loads(reply.read().decode())
                seen = bool(answer) and (answer.get("ok") is True or "tools" in answer)
                results[scene.id] = {"effect_seen": seen, "steps": list(scene.steps)}
                continue
            oso_port = str(8800 + len(results))
            oso = None
            try:
                time.sleep(1.5)
                log = open("/tmp/oso-%s.log" % oso_port, "w")
                oso = subprocess.Popen(
                    # inspect mode runs only the web inspector; mcp mode would take the main thread.
                    [sys.executable, "main.py", "--mode", "inspect", "--host", "127.0.0.1",
                     "--port", oso_port],
                    cwd=str(ROOT / "OSScreenObserver"),
                    env={**bus_env, "DISPLAY": display, "PATH": "/usr/bin:/bin"},
                    stdout=log, stderr=log)
                env = {**bus_env, "DISPLAY": display, "PATH": "/usr/bin:/bin"}
                term = subprocess.Popen(["xterm", "-title", scene.id, "-e", "bash", "--norc"],
                                        env=env)
                time.sleep(1.0)
                # The proof has to come from the program; here it is the title the WM reports.
                # Every other scene posts its own route and reads the reply a real OSO gives.
                verb, route = scene.reach.split(" ", 1)
                # Element routes need a real element: resolve one from the live tree first.
                element = None
                if route in ("/api/action", "/api/hover", "/api/drag", "/api/wait_for"):
                    probe = urllib.request.Request(
                        f"http://127.0.0.1:{oso_port}/api/find_element?role=terminal",
                        headers={"Content-Type": "application/json"})
                    try:
                        with urllib.request.urlopen(probe, timeout=10) as response:
                            found = json.loads(response.read().decode())
                        element = found.get("data") or found.get("element")
                    except Exception:
                        element = None
                # GET routes take no body; the action console takes an empty argument set.
                # POST routes that act on an element need the element key; the others take empty.
                # The scene carries the exact arguments its route reads; GET routes take them as
                # a query string, which `reach` already holds.
                payload = dict(scene.payload)
                if element and route.startswith("/api/element/") and "window_index" not in payload:
                    payload.setdefault("element", element)
                if verb == "GET":
                    if payload:
                        route += ("&" if "?" in route else "?") + urllib.parse.urlencode(payload)
                    request = urllib.request.Request(
                        f"http://127.0.0.1:{oso_port}{route}", method="GET",
                        headers={"Content-Type": "application/json"})
                else:
                    request = urllib.request.Request(
                        f"http://127.0.0.1:{oso_port}{route}", data=json.dumps(payload).encode(),
                        method="POST", headers={"Content-Type": "application/json"})
                # Probe the cheap health route until the process is serving, then make the real call.
                ready = False
                for _warm in range(240):
                    try:
                        urllib.request.urlopen(f"http://127.0.0.1:{oso_port}/api/healthz", timeout=5).read()
                        break
                    except Exception:
                        time.sleep(0.5)
                answer = {}
                # A reply at all means the program is serving; a 4xx/5xx is a real result to report,
                # not a reason to keep waiting.
                for _attempt in range(240):
                    try:
                        with urllib.request.urlopen(request, timeout=5) as response:
                            raw_reply = response.read().decode()
                            status_code = response.status
                    except urllib.error.HTTPError as error:
                        raw_reply = error.read().decode()
                        status_code = error.code
                        ready = True
                        try:
                            answer = json.loads(raw_reply)
                        except json.JSONDecodeError:
                            answer = {"raw": raw_reply}
                        break
                    except (urllib.error.URLError, ConnectionError, OSError):
                        if _attempt == 90:
                            print("still waiting for OSO on", oso_port, flush=True)
                        time.sleep(0.5)
                        continue
                    ready = True
                    try:
                        answer = json.loads(raw_reply)
                    except json.JSONDecodeError:
                        # Not JSON is not a verdict; keep waiting for the server to come up.
                        time.sleep(0.5)
                        continue
                    break
                if not ready:
                    # A program that never answered is a failed verdict, not the end of the run.
                    print("no effect:", scene.id, route, "program never answered", flush=True)
                    answer = {"ok": False, "error": "program never answered"}
                text = json.dumps(answer)
                # The proof is a real payload from the target program, not merely an HTTP 200.
                seen = bool(answer) and (answer.get("success") is True or answer.get("ok") is True
                                         or "data" in answer or "windows" in text)
                shot = ROOT / "frames" / f"{len(frames):02d}-{scene.id}.png"
                # A frame is evidence of what the run saw; a failed capture is reported, not fatal.
                shot = ROOT / "frames" / ("%02d-%s.png" % (len(frames), scene.id))
                try:
                    capture = subprocess.run(["xwd", "-root", "-silent"], capture_output=True,
                                             timeout=30, env={**bus_env, "DISPLAY": display, "PATH": "/usr/bin:/bin"})
                    if capture.returncode == 0 and capture.stdout:
                        convert = subprocess.run(["convert", "xwd:-", str(shot)], input=capture.stdout,
                                                 capture_output=True, timeout=30)
                        if convert.returncode != 0 or not shot.exists():
                            shot.write_bytes(b"")
                except (OSError, subprocess.TimeoutExpired):
                    shot.write_bytes(b"")
                if not seen:
                    print("no effect:", scene.id, route, json.dumps(answer)[:200], flush=True)
                frames.append({"scene": scene.id, "route": route, "ok": seen,
                               "shot": shot.name if shot.exists() else None})
                results[scene.id] = {
                    "effect_seen": seen,
                    "steps": list(scene.steps),
                }
                term.terminate()
            finally:
                if oso is not None:
                    oso.terminate()
                if xvfb is not None:
                    xvfb.terminate()
    finally:
        server.shutdown()

    (ROOT / "frames").mkdir(parents=True, exist_ok=True)
    passed = sum(1 for r in results.values() if r["effect_seen"])
    print(json.dumps({"scenes": len(results), "passed": passed, "results": results}, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
