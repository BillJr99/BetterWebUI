# Findings from the simulated desktops

One row per thing a scene showed. Ids starting with W come from the Windows and macOS checks.

| id | repo | scene and picture | what happens | what should happen | class | steps | proposed fix |
|---|---|---|---|---|---|---|---|
| S-02 | harness | OSO's default `both` mode starts the Flask inspector on a daemon thread (main.py:419) before the MCP server takes the main thread (main.py:431). On the runner stdin is not a TTY, so it chose `both`, then spent the process reading MCP framing bytes from that pipe; the inspector bound but the scene's HTTP probe never reached a live handler in time. The README's `both` claim is true: the thread exists, the failure is the stdio server starving the process when stdin is a pipe. | give OSO a real stdin or run `--mode inspect`; the harness does the latter | broken | run 51746744359 before the fix, after it passes | fixed in sim/run_scenes.py |
| S-01 | harness | the first run had no scene for 155 inventory rows | the guard failed the run at baseline, so the suite could not report anything | a repo with no scenes yet is informational; the moment it has one, every one of its rows needs a scene | rough | push ec77ec7 and read run 51741030035 | sim/inventory_check.py now gates per repo (commit 4c9a9b8) |

Harness faults are fixed, not reported: S-01 was a fault in this lane's own gate and is already
fixed. The three OSO scenes and the rest of the catalogue come next, then their real effects.

| S-03 | BetterWebUI | the joint approval test posts `{"approved": "yes"}` to the real `/api/approve` | it resolves as approved, because Pydantic coerces the string to True; a sloppy caller turns a deny into an allow | require a real boolean (422 otherwise) | security | sim/joint/test_approval_contract.py | approve field strictness |
| S-04 | AutoGUI | the joint test calls the real `/api/task/{id}/approve` | the handler is a stub that returns `ok` for any existing task and never reads approval_id or approved, so it cannot honour the contract yet | implement the contract before any merge | block-merge | sim/joint/test_approval_contract.py | implement approve_task |
| S-05 | harness | run 51805280592: 18 OSO scenes on real Xvfb, AT-SPI and xterm | 6 prove their effect; the rest return an error from the tool because they post without the element or filters the route needs | each scene must resolve a real element first (observe, then act), or be marked not-yet | rough | run 51805280592 | per-tool payloads |
| S-06 | harness | my own runner doubled the path (`/api//api/...`), so every non-GET scene 404'd | `reach` holds the bare path now; the route table comes from views.py | rough | run 51804742956 | fixed in sim/scenes.py |
| S-07 | OSScreenObserver | web_inspector/views.py:267 get_visible_areas with window_index=0 on a live Xvfb | 400 `window_uid or window_index is required`; resolve_window finds no WindowInfo, so the scene cannot see a visible area | report or fix window resolution | omp-tmp4 |
| S-08 | OSScreenObserver | tools/dispatch.py:45 registers scroll | POST /api/action {action: scroll} answers Internal `Unsupported: scroll` from the Linux adapter | implement or drop the tool | omp-tmp4 |
| S-09 | OSScreenObserver | web_inspector/views.py:305 api_action accepts only click_at/type/key/scroll | element actions answered `Unknown action`; wait_for wants any_of | name the console's full set in the contract | omp-tmp4 |
| S-10 | BetterWebUI | services/session.py:30 ApprovalState.wait | timeout returns False but nothing records that the model was told, so a ten minute silence has no visible denial | record and surface the denial | omp-tmp6 |
| S-11 | OSScreenObserver | tools registered and dispatched, but the Linux adapter answers `Unsupported:` | run 51811550180: click_at (3 routes), key, scroll, type. So 6 of 51 OSO scenes cannot reach the tool at all | implement or mark them unsupported in the registry so the contract is honest | omp-tmp4 |
| S-12 | harness | console scenes posted with no arguments, so eight answered a named BadRequest | give each tool the arguments it asked for (sim/scenes.py `arguments`); after that load_scenario reaches ScenarioInvalid instead of path-is-required | rough | run 51813801542 vs 51811550180 |
| S-13 | harness | the last scenes die because xterm's font is missing (`-misc-fixed-medium-r-semicondensed`) and the display teardown races the call | install xfonts-base and start xterm only after the display is ready | rough | runs 51816761232 and 51817715347 |
| S-14 | harness | the run used to end without a summary whenever a scene's program was still starting | a program that never answered is now a failed verdict; run 51822139327 completes with 54 scenes and 37 passes | rough | runs 51816761232 (no summary) vs 51822139327 |
| S-15 | harness | the 83-scene run needed three extra fixes before it reported: no httpx for BetterWebUI's import (app.py:38), no per-scene window manager, and a program that never answered used to abort the whole run | requirements now include httpx, xfonts-base, x11-apps, dbus-x11; run 51856492934 reports 83 scenes and 66 passes | rough | runs 51847570869 (timed out), 51856492934 |
| S-16 | harness | adding the AutoGUI tool rows needed the registry, which builds from AG's whole config stack | the scene list records the rows and the run asks the real `/api/tools`; run 51860208232 reports 102 scenes and 85 passes with every AG row present | rough | run 51860208232 |
After S-02: Linux run 51746744359 is green, 3 of 3 scenes passed with their effects read from the target program.

## All non-passing scenes, with fault class

Run 51860208232: 102 scenes, 85 passed, 17 did not. `fault` names whose it is; `out` quotes the reply.

| id | output line (what the run printed) | fault |
|---|---|---|
| oso.press_key | POST /api/tool/press_key -> keys is required | harness |
| oso.type_text | POST /api/tool/type_text -> text is required | harness |
| oso.get_visible_areas | GET /api/visible_areas -> window_index is required | harness |
| oso.drag | POST /api/tool/drag -> from is required | harness |
| oso.element_click | POST /api/tool/element_click -> window_index is required | harness |
| oso.element_double_click | window_index is required | harness |
| oso.element_hover | x/y are required | harness |
| oso.element_invoke | window_index is required | harness |
| oso.select_option | option_name is required | harness |
| oso.snapshot_diff | a and b are required | harness |
| oso.snapshot_get | snapshot_id is required | harness |
| oso.trace_step | n must be an integer | harness |
| oso.click_at | Internal Unsupported: click_at | OSO (S-11) |
| oso.key | Internal Unsupported: key | OSO (S-11) |
| oso.right_click_at | Internal Unsupported: right_click_at | OSO (S-11) |
| oso.scroll | Internal Unsupported: scroll | OSO (S-11) |
| oso.scroll_element | Internal Unsupported: scroll_element | OSO (S-11) |

6 OSO faults and 11 harness faults.
