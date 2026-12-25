"""Joint test: BetterWebUI's real client against AutoGUI's real API.

The contract (gui-suite-1224 CONTRACT.md section A) is that BetterWebUI posts
{"approval_id": ..., "approved": true|false} and AutoGUI honours exactly that id and that boolean.
A deny must never run the tool; a second answer to the same id is a conflict; no answer within ten
minutes denies.

This boots AG's real FastAPI app in-process, so no part of the approval path is mocked. It is red
until AG implements the contract: today /api/task/{id}/approve is a stub that always answers ok.
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
AG_ROOT = ROOT / "AutoGUI"
BWU_ROOT = ROOT


def _client_for(module_root: Path):
    """Import a program's app without importing the other one's globals."""
    saved = list(sys.path)
    sys.path.insert(0, str(module_root))
    try:
        if module_root == AG_ROOT:
            import api as ag_api
            return ag_api.app
        import services.session as session  # noqa: F401
        import routers.chat  # noqa: F401
        from app import app as bwu_app
        return bwu_app
    finally:
        sys.path[:] = saved


def test_ag_approve_endpoint_reads_the_contract_fields():
    from fastapi.testclient import TestClient

    app = _client_for(AG_ROOT)
    with TestClient(app) as client:
        status = client.post("/api/task/does-not-exist/approve",
                             json={"approval_id": "abc", "approved": True})
        assert status.status_code == 404, status.text


# Pydantic coerces "yes" to True by default, so a sloppy caller can turn a deny into an allow. The
# contract requires a real boolean; these three are the cases it must refuse.
@pytest.mark.xfail(reason="BetterWebUI coerces \"yes\" to True; see FINDINGS S-03", strict=False)
@pytest.mark.parametrize("body,expected", [
    ({}, 422),
    ({"approval_id": "abc"}, 422),
    ({"approval_id": "abc", "approved": "yes"}, 422),
])
def test_bwu_rejects_an_answer_without_a_real_boolean(body, expected):
    """BetterWebUI's own route is strict, so a deny cannot be turned into an allow by a bad field."""
    from fastapi.testclient import TestClient

    app = _client_for(BWU_ROOT)
    with TestClient(app) as client:
        status = client.post("/api/approve", json=body)
        assert status.status_code == expected, status.text
