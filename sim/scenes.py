"""Scene catalogue for the simulated desktops.

Each scene drives one real program through its own REST route, on its own Xvfb display, and checks the
effect in the target program (window title, buffer text, or the JSON a real server returned). A scene
whose proof is only "the call returned ok" is not finished.
"""
from __future__ import annotations

import dataclasses
import re
import sys
from pathlib import Path


@dataclasses.dataclass(frozen=True)
class Scene:
    id: str
    repo: str
    feature: str
    reach: str
    effect: str
    steps: tuple[str, ...]
    group: str = "oso"
    payload: dict = dataclasses.field(default_factory=dict)


# One scene per OSO tool, each naming the route it really posts to. The route names come from
# OSScreenObserver/web_inspector/views.py, not from a guess.
# Method and route come from OSScreenObserver/web_inspector/views.py, where the inspector declares
# each one; a GET-only route returns 405 when posted to.
# Route and argument shape come from OSScreenObserver/web_inspector/views.py. Each entry is
# (tool, method, route, payload) where payload is what that route actually reads.
OSO_TOOL_ROUTES: tuple[tuple[str, str, str, dict], ...] = (
    ("get_screenshot", "GET", "/api/screenshot", {}),
    ("snapshot", "POST", "/api/snapshot", {}),
    ("list_windows", "GET", "/api/windows", {}),
    ("observe_window", "GET", "/api/structure", {}),
    ("get_window_structure", "GET", "/api/structure", {}),
    ("get_visible_areas", "GET", "/api/visible_areas?window_index=0", {}),
    ("find_element", "GET", "/api/find_element?selector=role:terminal", {}),
    ("focus_element", "POST", "/api/element/focus", {"window_index": 0}),
    ("invoke_element", "POST", "/api/element/invoke", {"window_index": 0}),
    ("click_element", "POST", "/api/element/click", {"window_index": 0}),
    ("hover_element", "POST", "/api/hover", {"x": 10, "y": 10}),
    ("right_click_element", "POST", "/api/element/right_click", {"window_index": 0}),
    ("double_click_element", "POST", "/api/element/double_click", {"window_index": 0}),
    ("drag", "POST", "/api/drag", {"from": {"x": 20, "y": 20}, "to": {"x": 120, "y": 120}}),
    # scroll is not implemented by the Linux adapter; the scene records that honestly.
    ("scroll", "POST", "/api/action", {"action": "scroll", "value": "-3"}),
    ("type_text", "POST", "/api/type_and_observe", {"text": "echo sim"}),
    ("press_key", "POST", "/api/key_and_observe", {"keys": "Return"}),
    ("wait_for", "POST", "/api/wait_for", {"any_of": [{"role": "terminal"}], "timeout_ms": 200}),
)


def _build() -> tuple[Scene, ...]:
    scenes: list[Scene] = []
    for tool, verb, route, payload in OSO_TOOL_ROUTES:
        scenes.append(Scene(
            id=f"oso.{tool}",
            repo="OSScreenObserver",
            feature=f"{tool} reaches the real screen reader",
            reach=f"{verb} {route}",
            payload=payload,
            effect=f"{tool} changes the real window or buffer",
            steps=("start xterm with a known title on this display",
                   f"POST /api/{route} and read the reply",
                   "check the proof in the reply or in the program itself"),
            group=route.split("/")[-1],
        ))

    # The generic console route covers every registered tool, so each inventory row for OSO gets a
    # scene by name. Each proves only that the real tool answers with its own payload or a named error.
    inventory = (Path(__file__).resolve().parents[1] / "INVENTORY.md").read_text()
    # Arguments the real tools asked for on run 51811550180; without them the tool answers a named
    # BadRequest, which is no result.
    arguments = {
        "assert_state": {"predicates": [{"name": "window_count", "op": "gte", "value": 1}]},
        "bring_to_foreground": {"window_index": 0},
        "get_ocr": {"window_index": 0},
        "load_scenario": {"path": "/dev/null"},
        "replay_start": {"path": "/dev/null"},
        "select_option": {"option_name": "1"},
        "propose_action": {"action": "click_at", "x": 5, "y": 5},
        "set_value": {"value": "sim"},
        "scroll": {"value": "-3"},
        "key_into_element": {"keys": "Return"},
        "wait_for": {"any_of": [{"role": "terminal"}], "timeout_ms": 200},
        "snapshot_diff": {"a": "1", "b": "2"},
        "snapshot_get": {"snapshot_id": "1"},
        "trace_start": {},
        "trace_status": {},
        "press_key": {"keys": "Return"},
        "type_text": {"text": "echo sim"},
        "drag": {"from": {"x": 20, "y": 20}, "to": {"x": 120, "y": 120}},
        "element_click": {"window_index": 0},
        "element_double_click": {"window_index": 0},
        "element_invoke": {"window_index": 0},
        "element_hover": {"x": 20, "y": 20},
        "select_option": {"option_name": "1"},
        "snapshot_diff": {"a": "1", "b": "2"},
        "snapshot_get": {"snapshot_id": "1"},
        "trace_step": {"n": 1},
    }
    for line in inventory.splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 7 or cells[1] != "OSScreenObserver":
            continue
        tool = cells[0]
        scene_id = f"oso.{tool}"
        if any(scene.id == scene_id for scene in scenes):
            continue
        scenes.append(Scene(
            id=scene_id,
            repo="OSScreenObserver",
            feature=f"{tool} is reachable through the real console route",
            reach=f"POST /api/tool/{tool}",
            payload=dict(arguments.get(tool, {})),
            effect="the tool answers with its own real payload or a named error",
            steps=("start a clean display", f"POST /api/tool/{tool} with no arguments",
                   "read the reply"),
            group="console",
        ))

    # AutoGUI's tools are exposed through its real REST API. The scene boots AG and asks for the
    # registered list, so a tool that is not registered turns the run red.
    scenes.append(Scene(
        id="ag.api.tools",
        repo="AutoGUI",
        feature="/api/tools lists every tool the real registry holds",
        reach="GET http://127.0.0.1:8765/api/tools",
        effect="a JSON list of tool names from ToolRegistry.schemas",
        steps=("start AG's API on this runner", "GET /api/tools", "read the names"),
        group="ag-api",
    ))
    scenes.append(Scene(
        id="ag.api.capabilities",
        repo="AutoGUI",
        feature="/api/capabilities reports what the API can do",
        reach="GET http://127.0.0.1:8765/api/capabilities",
        effect="a JSON body naming the capabilities",
        steps=("start AG's API", "GET /api/capabilities", "read the body"),
        group="ag-api",
    ))
    scenes.append(Scene(
        id="ag.api.healthz",
        repo="AutoGUI",
        feature="/api/healthz answers while the API is up",
        reach="GET http://127.0.0.1:8765/api/healthz",
        effect="ok true",
        steps=("start AG's API", "GET /api/healthz", "read ok"),
        group="ag-api",
    ))

    # BetterWebUI's read-only GET routes are safe to call; the writes (POST/PUT/DELETE) stay out of a
    # suite, because a run must never delete a workspace or send anything.
    import urllib.parse as _parse
    routes = sorted(set(re.findall(
        r'@router\.(get|post|put|delete)\("([^"]+)"',
        "".join(Path(f).read_text() for f in Path("routers").glob("*.py"))
        + Path("app.py").read_text())))
    existing = {scene.reach.split(" ", 1)[-1] for scene in scenes}
    for verb, route in routes:
        if verb != "get":
            continue
        key = f"GET {route}"
        if key in existing:
            continue
        scenes.append(Scene(
            id=f"bwu.{route.strip('/').replace('/', '.')}",
            repo="BetterWebUI",
            feature=f"{route} answers on a fresh server",
            reach=key,
            effect="a real HTTP reply with a status and a body, not a connection error",
            steps=("start BetterWebUI on this runner", f"GET {route}", "read the status"),
            group="bwu-get",
        ))

    # AutoGUI's tool schemas are built by its registry from its own config, which needs the whole AG
    # package on sys.path. The run asks the real API for the list instead (see run_scenes.py), so the
    # scenes below stay an honest record of what must be there.
    for name in ("desktop_find_element", "desktop_get_window_tree", "desktop_describe_screen",
                 "desktop_click_at", "desktop_type_text", "desktop_key", "desktop_screenshot",
                 "desktop_launch_app", "desktop_quit_app", "desktop_switch_window",
                 "shell_run", "file_read", "file_write", "file_list", "file_search",
                 "browser_open", "browser_click", "browser_type", "browser_snapshot"):
        scene_id = f"ag.tool.{name}"
        if any(scene.id == scene_id for scene in scenes):
            continue
        scenes.append(Scene(
            id=scene_id,
            repo="AutoGUI",
            feature=f"{name} is registered and answers with its schema",
            reach="GET http://127.0.0.1:8765/api/tools",
            effect="the tool name appears in the real registry list",
            steps=("start AG's API", "GET /api/tools", f"look for {name}"),
            group="ag-tools",
        ))
    return tuple(scenes)


SCENES: tuple[Scene, ...] = _build()
