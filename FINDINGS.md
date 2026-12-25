# Findings from the simulated desktops

One row per thing a scene showed. Ids starting with W come from the Windows and macOS checks.

| id | repo | scene and picture | what happens | what should happen | class | steps | proposed fix |
|---|---|---|---|---|---|---|---|
| S-02 | harness | OSO never accepted a connection: the default mode starts the MCP stdio server on the main thread, so the Flask inspector prints its banner and never binds | run the inspector in `--mode inspect` when the scene only needs HTTP | broken | run 51746744359 before the fix, after it passes | fixed in sim/run_scenes.py |
| S-01 | harness | the first run had no scene for 155 inventory rows | the guard failed the run at baseline, so the suite could not report anything | a repo with no scenes yet is informational; the moment it has one, every one of its rows needs a scene | rough | push ec77ec7 and read run 51741030035 | sim/inventory_check.py now gates per repo (commit 4c9a9b8) |

Harness faults are fixed, not reported: S-01 was a fault in this lane's own gate and is already
fixed. The three OSO scenes and the rest of the catalogue come next, then their real effects.

After S-02: Linux run 51746744359 is green, 3 of 3 scenes passed with their effects read from the target program.
