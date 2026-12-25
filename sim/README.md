# gui-sim

Simulated desktops for OSScreenObserver (OSO), AutoGUI (AG) and BetterWebUI (BWU).

A simulated pass is not a pass on a real computer. The model is always a scripted stand-in; only the
three programs, the window system, the mouse and the keyboard are real.

Each scene starts from a clean Xvfb display, brings up a real program, runs the real OSO, AG and BWU
processes, drives them with real X11 input events, and checks the effect in the target program: file
content, window title or page state. A scene that only reports `ok:true` is broken by definition.

Scenes are generated from INVENTORY.md at the repo root: a feature with no scene fails the run.
