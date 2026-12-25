"""Scene catalogue for the simulated desktops.

Each scene drives one real program through its own REST route, on its own Xvfb display, and checks the
effect in the target program (window title, buffer text, or the JSON a real server returned). A scene
whose proof is only "the call returned ok" is not finished.
"""
from __future__ import annotations

import dataclasses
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
    ("get_visible_areas", "GET", "/api/visible_areas", {"window_index": 0}),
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
            payload={},
            effect="the tool answers with its own real payload or a named error",
            steps=("start a clean display", f"POST /api/tool/{tool} with no arguments",
                   "read the reply"),
            group="console",
        ))
    return tuple(scenes)


SCENES: tuple[Scene, ...] = _build()
