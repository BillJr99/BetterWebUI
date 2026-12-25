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
OSO_TOOL_ROUTES: tuple[tuple[str, str, str], ...] = (
    ("get_screenshot", "screenshot", "a PNG of the display"),
    ("snapshot", "snapshot", "the element tree JSON"),
    ("list_windows", "windows", "a window list that includes xterm"),
    ("observe_window", "structure", "the structure of the focused window"),
    ("get_window_structure", "structure", "the same structure again"),
    ("get_visible_areas", "visible_areas", "the visible region of the display"),
    ("find_element", "find_element", "a role, name and bounds for the window"),
    ("focus_element", "bring_to_foreground", "xterm comes to the front"),
    ("invoke_element", "action/element_invoke", "the menu item takes effect"),
    ("click_element", "action/element_click", "a click lands inside the window"),
    ("hover_element", "hover", "the pointer rests on the window"),
    ("right_click_element", "action/right_click_at", "a right click lands"),
    ("double_click_element", "action/click_at", "a double click lands"),
    ("drag", "drag", "the drag changes a window position"),
    ("scroll", "action/scroll", "the scroll reaches the window"),
    ("type_text", "action/type", "typed characters reach the buffer"),
    ("press_key", "action/key", "the key reaches the buffer"),
    ("wait_for", "wait_for", "the wait resolves to the window state"),
)


def _build() -> tuple[Scene, ...]:
    scenes: list[Scene] = []
    for tool, route, proof in OSO_TOOL_ROUTES:
        scenes.append(Scene(
            id=f"oso.{tool}",
            repo="OSScreenObserver",
            feature=f"{tool} reaches the real screen reader",
            reach=f"REST POST /api/{route} {{}}",
            effect=proof,
            steps=("start xterm with a known title on this display",
                   f"POST /api/{route} and read the reply",
                   "check the proof in the reply or in the program itself"),
            group=route.split("/")[-1],
        ))
    return tuple(scenes)


SCENES: tuple[Scene, ...] = _build()
