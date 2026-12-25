"""Scene catalogue for the simulated desktops.

Each scene drives one real program through its own REST route, on its own Xvfb display, and checks the
effect in the target program (window title, buffer text, or the JSON a real server returned). A scene
whose proof is only "the call returned ok" is not finished.
"""
from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class Scene:
    id: str
    repo: str
    feature: str
    reach: str
    effect: str
    steps: tuple[str, ...]
    group: str = "oso"


# One scene per OSO tool, each naming the route it really posts to. The route names come from
# OSScreenObserver/web_inspector/views.py, not from a guess.
# Method and route come from OSScreenObserver/web_inspector/views.py, where the inspector declares
# each one; a GET-only route returns 405 when posted to.
OSO_TOOL_ROUTES: tuple[tuple[str, str, str, str], ...] = (
    ("get_screenshot", "GET", "/api/screenshot", "a PNG of the display"),
    ("snapshot", "POST", "/api/snapshot", "the element tree JSON"),
    ("list_windows", "GET", "/api/windows", "a window list that includes xterm"),
    ("observe_window", "GET", "/api/structure", "the structure of the focused window"),
    ("get_window_structure", "GET", "/api/structure", "the same structure again"),
    ("get_visible_areas", "GET", "/api/visible_areas", "the visible region of the display"),
    ("find_element", "GET", "/api/find_element", "a role, name and bounds for the window"),
    ("focus_element", "GET", "/api/bring_to_foreground", "xterm comes to the front"),
    ("invoke_element", "POST", "/api/action", "the menu item takes effect"),
    ("click_element", "POST", "/api/action", "a click lands inside the window"),
    ("hover_element", "POST", "/api/hover", "the pointer rests on the window"),
    ("right_click_element", "POST", "/api/action", "a right click lands"),
    ("double_click_element", "POST", "/api/action", "a double click lands"),
    ("drag", "POST", "/api/drag", "the drag changes a window position"),
    ("scroll", "POST", "/api/action", "the scroll reaches the window"),
    ("type_text", "POST", "/api/type_and_observe", "typed characters reach the buffer"),
    ("press_key", "POST", "/api/key_and_observe", "the key reaches the buffer"),
    ("wait_for", "POST", "/api/wait_for", "the wait resolves to the window state"),
)


def _build() -> tuple[Scene, ...]:
    scenes: list[Scene] = []
    for tool, verb, route, proof in OSO_TOOL_ROUTES:
        scenes.append(Scene(
            id=f"oso.{tool}",
            repo="OSScreenObserver",
            feature=f"{tool} reaches the real screen reader",
            reach=f"REST {verb} {route}",
            effect=proof,
            steps=("start xterm with a known title on this display",
                   f"POST /api/{route} and read the reply",
                   "check the proof in the reply or in the program itself"),
            group=route.split("/")[-1],
        ))
    return tuple(scenes)


SCENES: tuple[Scene, ...] = _build()
