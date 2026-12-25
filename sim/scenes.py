"""Scene catalogue for the simulated desktops.

Every entry is one INVENTORY.md row plus the scene that proves it. The workflow asserts that each
inventory id has an entry here, so a feature added without a scene turns the run red.
"""
from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class Scene:
    """One scene: what to drive and what effect proves it.

    `effect` names where the proof is read from. Only effects in the target program count; a scene
    whose proof is only "the call returned ok" is not finished.
    """

    id: str
    repo: str
    feature: str
    reach: str
    effect: str
    steps: tuple[str, ...]
    group: str = "oso"


SCENES: tuple[Scene, ...] = (
    Scene(
        id="oso.get_capabilities",
        repo="OSScreenObserver",
        feature="get_capabilities reports the adapter and its limits",
        reach="REST POST /api/tool/get_capabilities",
        effect="the adapter name appears in the capabilities body of a real running OSO",
        steps=("start OSO on this display with the scripted model",
               "POST /api/tool/get_capabilities",
               "check the returned adapter string is one the real LinuxAdapter reports"),
    ),
    Scene(
        id="oso.observe_window",
        repo="OSScreenObserver",
        feature="observe_window returns the window tree of a real program",
        reach="REST POST /api/tool/observe_window",
        effect="the tree contains the program's real window title and a role",
        steps=("open xterm with a known title", "POST observe_window for that window", "check the title appears"),
    ),
    Scene(
        id="oso.press_key",
        repo="OSScreenObserver",
        feature="press_key sends a real key into the focused window",
        reach="REST POST /api/tool/press_key {key}",
        effect="text typed by the key appears in the xterm buffer",
        steps=("focus xterm", "POST press_key Return", "check the shell prompt moved to a new line"),
    ),
)
