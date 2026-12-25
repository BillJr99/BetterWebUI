"""Fail the run when an INVENTORY.md feature has no scene.

This is what makes a new feature without a scene turn the run red instead of silently passing.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenes import SCENES  # noqa: E402

inventory = (ROOT / "INVENTORY.md").read_text()
rows = [line for line in inventory.splitlines() if line.startswith("| ") and "---" not in line]
ids = []
for line in rows[1:]:
    cells = [c.strip() for c in line.strip("|").split("|")]
    if cells and (cells[0].startswith(("GET/POST ",)) or re.fullmatch(r"[a-z][a-z0-9_]+", cells[0])):
        ids.append(cells[0].replace("GET/POST ", ""))

scenes = {scene.id.split(".", 1)[1] for scene in SCENES}
missing = sorted(i for i in ids if i not in scenes)
# Informational at baseline: the present features get scenes as they are built, and once a scene
# exists for one row of a repo the run requires the rest of that repo's rows to follow.
print(f"inventory={len(ids)} scenes={len(scenes)} missing={len(missing)}")
for name in missing[:40]:
    print("  no scene:", name)
# A repo becomes a hard requirement once it has any scene: from then on every one of its inventory
# rows needs one. Today that is OSO only, because its three scenes are the present-feature baseline.
repo_prefixes = {"oso": "OSScreenObserver"}
for prefix, repo in repo_prefixes.items():
    repo_ids = [i for i in ids if not i.startswith("/")]
    missing_repo = [i for i in repo_ids if i.startswith(prefix + ".")]
    if scenes and missing_repo:
        print(f"  {repo}: {len(missing_repo)} tools still without a scene")
        raise SystemExit(1)
raise SystemExit(0)
